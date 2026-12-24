"""
Admin reports over the other modules' data: attendance (M4-37 to M4-44),
assignments (M4-45 to M4-51) and events (M4-52 to M4-57).

Every report is a JSON summary endpoint plus an /export/ twin that returns the
same filtered rows as CSV or PDF (?export_format=csv|pdf). Admin only (M4-64).
"""
from django.conf import settings
from django.db.models import Avg, Count, F, Q
from django.db.models.functions import TruncMonth
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import Department, Section, Semester
from accounts.permissions import IsAdmin
from assignments.models import Assignment, AssignmentSubmission
from attendance.models import AttendanceRecord
from events.models import Event, EventRegistration
from students.models import Student
from subjects.models import Subject

from .exporting import tabular_response
from .views import _date_range


def _pct(part, whole):
    return round(part * 100 / whole, 1) if whole else 0


def _id_param(params, name, model):
    value = params.get(name)
    if not value:
        return None
    if not value.isdigit() or not model.objects.filter(pk=value).exists():
        raise ValidationError({name: f'Choose an existing {name}.'})
    return int(value)


def _page(params, rows, default_size=25):
    try:
        size = min(max(int(params.get('page_size', default_size)), 1), 100)
        page = max(int(params.get('page', 1)), 1)
    except ValueError:
        raise ValidationError({'page': 'Page and page_size must be numbers.'})
    start = (page - 1) * size
    return {'count': len(rows), 'page': page, 'page_size': size, 'results': rows[start:start + size]}


# --------------------------------------------------------------------------- attendance
ATTENDED = Q(status__in=[AttendanceRecord.Status.PRESENT, AttendanceRecord.Status.LATE])


def _attendance_records(params):
    records = AttendanceRecord.objects.all()
    start, end = _date_range(params)
    if start:
        records = records.filter(session__attendance_date__gte=start)
    if end:
        records = records.filter(session__attendance_date__lte=end)
    department = _id_param(params, 'department', Department)
    if department:
        records = records.filter(student__department_id=department)
    semester = _id_param(params, 'semester', Semester)
    if semester:
        records = records.filter(student__semester_id=semester)
    section = _id_param(params, 'section', Section)
    if section:
        records = records.filter(student__section_id=section)
    subject = _id_param(params, 'subject', Subject)
    if subject:
        records = records.filter(session__subject_id=subject)
    search = params.get('search', '').strip()
    if search:
        records = records.filter(
            Q(student__enrollment_number__icontains=search)
            | Q(student__user__first_name__icontains=search)
            | Q(student__user__last_name__icontains=search)
            | Q(student__user__username__icontains=search))
    return records


def _threshold(params):
    try:
        value = float(params.get('threshold', settings.ATTENDANCE_THRESHOLD))
    except ValueError:
        raise ValidationError({'threshold': 'Must be a number.'})
    if not 0 <= value <= 100:
        raise ValidationError({'threshold': 'Must be between 0 and 100.'})
    return value


def _group(records, key, label_fields):
    rows = []
    for row in records.values(*key, *label_fields).annotate(
            total=Count('id'), attended=Count('id', filter=ATTENDED)).order_by(*label_fields):
        rows.append({**row, 'percentage': _pct(row['attended'], row['total'])})
    return rows


def attendance_sections(params):
    records = _attendance_records(params)
    threshold = _threshold(params)
    total = records.count()
    counts = records.aggregate(
        present=Count('id', filter=Q(status='PRESENT')), late=Count('id', filter=Q(status='LATE')),
        absent=Count('id', filter=Q(status='ABSENT')), sessions=Count('session', distinct=True),
        students=Count('student', distinct=True))
    attended = counts['present'] + counts['late']
    overall = {'total_records': total, **counts, 'attended': attended,
               'attendance_percentage': _pct(attended, total)}

    departments = [
        {'department': r['student__department__name'] or 'Unassigned', 'total': r['total'],
         'attended': r['attended'], 'percentage': r['percentage']}
        for r in _group(records, ['student__department_id'], ['student__department__name'])]
    subjects = [
        {'subject_id': r['session__subject_id'], 'code': r['session__subject__code'],
         'name': r['session__subject__name'], 'total': r['total'], 'attended': r['attended'],
         'percentage': r['percentage']}
        for r in _group(records, ['session__subject_id'], ['session__subject__code', 'session__subject__name'])]
    months = []
    for r in (records.annotate(month=TruncMonth('session__attendance_date')).values('month')
              .annotate(total=Count('id'), attended=Count('id', filter=ATTENDED)).order_by('month')):
        months.append({'month': r['month'].strftime('%Y-%m'), 'total': r['total'], 'attended': r['attended'],
                       'percentage': _pct(r['attended'], r['total'])})
    students = []
    for r in (records.values('student_id', 'student__enrollment_number', 'student__user__first_name',
                             'student__user__last_name', 'student__department__name')
              .annotate(total=Count('id'), attended=Count('id', filter=ATTENDED),
                        absent=Count('id', filter=Q(status='ABSENT')))
              .order_by('student__enrollment_number')):
        pct = _pct(r['attended'], r['total'])
        students.append({
            'student_id': r['student_id'], 'enrollment_number': r['student__enrollment_number'],
            'name': f"{r['student__user__first_name']} {r['student__user__last_name']}".strip(),
            'department': r['student__department__name'] or 'Unassigned', 'total': r['total'],
            'attended': r['attended'], 'absent': r['absent'], 'percentage': pct,
            'below_threshold': pct < threshold})
    return {'threshold': threshold, 'overall': overall, 'departments': departments, 'subjects': subjects,
            'months': months, 'students': students}


class AttendanceReportView(APIView):
    """Institution-wide, department, subject, monthly, per-student and low-attendance statistics."""

    permission_classes = [IsAdmin]

    def get(self, request):
        data = attendance_sections(request.query_params)
        students = data['students']
        data['low_attendance_count'] = sum(1 for s in students if s['below_threshold'])
        if request.query_params.get('low') in ('1', 'true', 'True'):
            students = [s for s in students if s['below_threshold']]
        students.sort(key=lambda s: (s['percentage'], s['enrollment_number']))
        data['students'] = _page(request.query_params, students)
        return Response(data)


class AttendanceReportExportView(APIView):
    """?report=students|low|departments|subjects|months (default students)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        data = attendance_sections(request.query_params)
        which = request.query_params.get('report', 'students')
        if which in ('students', 'low'):
            rows = [s for s in data['students'] if which == 'students' or s['below_threshold']]
            rows.sort(key=lambda s: (s['percentage'], s['enrollment_number']))
            title = 'Low attendance report' if which == 'low' else 'Student attendance report'
            return tabular_response(
                request, f'attendance-{which}', f"{title} (threshold {data['threshold']}%)",
                ['Student ID', 'Name', 'Department', 'Classes held', 'Attended', 'Absent', 'Attendance %'],
                [[s['enrollment_number'], s['name'], s['department'], s['total'], s['attended'], s['absent'],
                  s['percentage']] for s in rows])
        if which == 'departments':
            return tabular_response(
                request, 'attendance-departments', 'Department-wise attendance',
                ['Department', 'Records', 'Attended', 'Attendance %'],
                [[d['department'], d['total'], d['attended'], d['percentage']] for d in data['departments']])
        if which == 'subjects':
            return tabular_response(
                request, 'attendance-subjects', 'Subject-wise attendance',
                ['Code', 'Subject', 'Records', 'Attended', 'Attendance %'],
                [[d['code'], d['name'], d['total'], d['attended'], d['percentage']] for d in data['subjects']])
        if which == 'months':
            return tabular_response(
                request, 'attendance-months', 'Monthly attendance',
                ['Month', 'Records', 'Attended', 'Attendance %'],
                [[d['month'], d['total'], d['attended'], d['percentage']] for d in data['months']])
        raise ValidationError({'report': 'Choose students, low, departments, subjects or months.'})


# --------------------------------------------------------------------------- assignments
def assignment_rows(params):
    assignments = Assignment.objects.filter(is_archived=False).select_related(
        'subject', 'section', 'section__course', 'semester', 'created_by').order_by('-deadline')
    if params.get('published', 'true').lower() != 'all':
        assignments = assignments.filter(is_published=True)
    subject = _id_param(params, 'subject', Subject)
    if subject:
        assignments = assignments.filter(subject_id=subject)
    section = _id_param(params, 'section', Section)
    if section:
        assignments = assignments.filter(section_id=section)
    semester = _id_param(params, 'semester', Semester)
    if semester:
        assignments = assignments.filter(semester_id=semester)
    department = _id_param(params, 'department', Department)
    if department:
        assignments = assignments.filter(section__course__department_id=department)
    faculty = params.get('faculty')
    if faculty:
        if not faculty.isdigit():
            raise ValidationError({'faculty': 'Choose an existing faculty user.'})
        assignments = assignments.filter(created_by_id=faculty)
    start, end = _date_range(params)
    if start:
        assignments = assignments.filter(deadline__date__gte=start)
    if end:
        assignments = assignments.filter(deadline__date__lte=end)
    search = params.get('search', '').strip()
    if search:
        assignments = assignments.filter(Q(title__icontains=search) | Q(subject_name__icontains=search))

    assignments = list(assignments)
    ids = [a.id for a in assignments]
    class_size = {r['section_id']: r['n'] for r in Student.objects.filter(
        record_status=Student.RecordStatus.ACTIVE).values('section_id').annotate(n=Count('id'))}
    done = (Q(status__in=['submitted', 'late', 'evaluated']))
    stats = {r['assignment_id']: r for r in AssignmentSubmission.objects.filter(assignment_id__in=ids).values(
        'assignment_id').annotate(
            submitted=Count('id', filter=done),
            late=Count('id', filter=done & Q(submitted_at__gt=F('assignment__deadline'))),
            evaluated=Count('id', filter=Q(status='evaluated')),
            average=Avg('marks_obtained', filter=Q(status='evaluated')))}
    rows = []
    for a in assignments:
        st = stats.get(a.id, {})
        students = class_size.get(a.section_id, 0)
        submitted = st.get('submitted', 0)
        late = st.get('late', 0)
        evaluated = st.get('evaluated', 0)
        rows.append({
            'id': a.id, 'title': a.title,
            'subject': a.subject.name if a.subject_id else a.subject_name,
            'faculty': a.created_by.get_full_name() or a.created_by.username if a.created_by else '',
            'faculty_id': a.created_by_id,
            'class': f'{a.section.course.name} - Sem {a.semester.number} - {a.section.name}',
            'deadline': a.deadline, 'max_marks': a.max_marks, 'students': students,
            'submitted': submitted, 'on_time': submitted - late, 'late': late,
            'pending': max(students - submitted, 0), 'evaluated': evaluated,
            'awaiting_evaluation': submitted - evaluated,
            'average_marks': round(float(st['average']), 2) if st.get('average') is not None else None})
    return rows


def late_submissions(params, limit=200):
    rows = assignment_rows(params)
    ids = [r['id'] for r in rows]
    late = AssignmentSubmission.objects.filter(
        assignment_id__in=ids, submitted_at__gt=F('assignment__deadline')
    ).select_related('assignment', 'student__user').order_by('-submitted_at')[:limit]
    return [{
        'assignment': s.assignment.title, 'student': s.student.user.get_full_name() or s.student.user.username,
        'enrollment_number': s.student.enrollment_number, 'submitted_at': s.submitted_at,
        'hours_late': round((s.submitted_at - s.assignment.deadline).total_seconds() / 3600, 1),
        'status': s.status} for s in late]


class AssignmentReportView(APIView):
    """Overview, per-assignment submission/evaluation counts, late submissions (subject/faculty filters)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        rows = assignment_rows(request.query_params)
        totals = {k: sum(r[k] for r in rows) for k in
                  ('students', 'submitted', 'on_time', 'late', 'pending', 'evaluated', 'awaiting_evaluation')}
        overview = {'assignments': len(rows), 'expected_submissions': totals.pop('students'), **totals}
        return Response({'overview': overview, 'assignments': _page(request.query_params, rows),
                         'late_submissions': late_submissions(request.query_params)})


class AssignmentReportExportView(APIView):
    """?report=assignments|late (default assignments)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        if request.query_params.get('report') == 'late':
            return tabular_response(
                request, 'late-submissions', 'Late submissions',
                ['Assignment', 'Student', 'Student ID', 'Submitted at', 'Hours late', 'Status'],
                [[r['assignment'], r['student'], r['enrollment_number'], r['submitted_at'], r['hours_late'],
                  r['status']] for r in late_submissions(request.query_params, limit=5000)])
        rows = assignment_rows(request.query_params)
        return tabular_response(
            request, 'assignment-report', 'Assignment report',
            ['Title', 'Subject', 'Faculty', 'Class', 'Deadline', 'Max marks', 'Students', 'Submitted', 'On time',
             'Late', 'Pending', 'Evaluated', 'Awaiting evaluation', 'Average marks'],
            [[r['title'], r['subject'], r['faculty'], r['class'], r['deadline'], r['max_marks'], r['students'],
              r['submitted'], r['on_time'], r['late'], r['pending'], r['evaluated'], r['awaiting_evaluation'],
              r['average_marks']] for r in rows])


# --------------------------------------------------------------------------- events
def _events(params):
    Event.objects.sync_statuses()
    events = Event.objects.select_related('organizer', 'organizing_department').order_by('-start_datetime')
    status = params.get('status', '').upper()
    if status:
        if status not in {s for s, _ in Event.STATUS_CHOICES}:
            raise ValidationError({'status': 'Choose upcoming, ongoing, completed or cancelled.'})
        events = events.filter(status=status)
    department = _id_param(params, 'department', Department)
    if department:
        events = events.filter(organizing_department_id=department)
    event = _id_param(params, 'event', Event)
    if event:
        events = events.filter(pk=event)
    start, end = _date_range(params)
    if start:
        events = events.filter(start_datetime__date__gte=start)
    if end:
        events = events.filter(start_datetime__date__lte=end)
    search = params.get('search', '').strip()
    if search:
        events = events.filter(Q(title__icontains=search) | Q(venue__icontains=search))
    return events


def event_rows(params):
    events = list(_events(params))
    stats = {r['event_id']: r for r in EventRegistration.objects.filter(event__in=events).values('event_id').annotate(
        registered=Count('id', filter=Q(status__in=['REGISTERED', 'ATTENDED'])),
        cancelled=Count('id', filter=Q(status='CANCELLED')),
        attended=Count('id', filter=Q(status='ATTENDED') | Q(is_attended=True)))}
    rows = []
    for e in events:
        st = stats.get(e.id, {})
        registered = st.get('registered', 0)
        rows.append({
            'id': e.id, 'title': e.title, 'start_datetime': e.start_datetime, 'end_datetime': e.end_datetime,
            'venue': e.venue, 'status': e.status, 'is_published': e.is_published,
            'organizer': e.organizer.get_full_name() or e.organizer.username if e.organizer else '',
            'department': e.organizing_department.name if e.organizing_department else '',
            'max_participants': e.max_participants, 'registered': registered,
            'cancelled': st.get('cancelled', 0), 'attended': st.get('attended', 0),
            'fill_percentage': _pct(registered, e.max_participants) if e.max_participants else None})
    return rows


def participant_rows(params):
    events = _events(params)
    regs = EventRegistration.objects.filter(event__in=events).select_related(
        'event', 'student__user', 'student__department').order_by('event__start_datetime', 'registered_at')
    if params.get('include_cancelled', 'false').lower() != 'true':
        regs = regs.exclude(status='CANCELLED')
    return [{
        'event_id': r.event_id, 'event': r.event.title, 'student': r.student.user.get_full_name() or r.student.user.username,
        'enrollment_number': r.student.enrollment_number,
        'department': r.student.department.name if r.student.department else '',
        'registered_at': r.registered_at, 'status': r.status} for r in regs]


class EventReportView(APIView):
    """Event overview, registration counts, per-event rows, participants (use ?event=<id>) and trend."""

    permission_classes = [IsAdmin]

    def get(self, request):
        rows = event_rows(request.query_params)
        by_status = {s: 0 for s, _ in Event.STATUS_CHOICES}
        for r in rows:
            by_status[r['status']] += 1
        overview = {'events': len(rows), 'by_status': by_status,
                    'registrations': sum(r['registered'] for r in rows),
                    'cancellations': sum(r['cancelled'] for r in rows),
                    'attended': sum(r['attended'] for r in rows)}
        trend = [{'month': r['month'].strftime('%Y-%m'), 'registrations': r['n']} for r in
                 EventRegistration.objects.filter(event_id__in=[r['id'] for r in rows]).exclude(status='CANCELLED')
                 .annotate(month=TruncMonth('event__start_datetime')).values('month')
                 .annotate(n=Count('id')).order_by('month')]
        data = {'overview': overview, 'events': _page(request.query_params, rows), 'participation_trend': trend}
        if request.query_params.get('event'):
            data['participants'] = participant_rows(request.query_params)
        return Response(data)


class EventReportExportView(APIView):
    """?report=events|participants (default events); filter participants with ?event=<id>."""

    permission_classes = [IsAdmin]

    def get(self, request):
        if request.query_params.get('report') == 'participants':
            return tabular_response(
                request, 'event-participants', 'Event participants',
                ['Event', 'Student', 'Student ID', 'Department', 'Registered at', 'Status'],
                [[r['event'], r['student'], r['enrollment_number'], r['department'], r['registered_at'],
                  r['status']] for r in participant_rows(request.query_params)])
        return tabular_response(
            request, 'event-report', 'Event report',
            ['Title', 'Start', 'End', 'Venue', 'Status', 'Organizer', 'Department', 'Capacity', 'Registered',
             'Cancelled', 'Attended'],
            [[r['title'], r['start_datetime'], r['end_datetime'], r['venue'], r['status'], r['organizer'],
              r['department'], r['max_participants'], r['registered'], r['cancelled'], r['attended']]
             for r in event_rows(request.query_params)])
