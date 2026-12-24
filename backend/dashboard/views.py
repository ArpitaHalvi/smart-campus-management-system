from datetime import date, timedelta

from django.db.models import Count, F, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdmin
from academics.models import Department, Semester
from assignments.models import Assignment, AssignmentSubmission
from attendance.models import AttendanceRecord
from events.models import Event
from faculty.models import Faculty
from notices.models import Notice
from reports.academic import assignment_rows, event_rows
from students.models import Student
from subjects.models import Subject
from timetable.models import Timetable

ATTENDED = Q(status__in=[AttendanceRecord.Status.PRESENT, AttendanceRecord.Status.LATE])
WEEKDAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']


def _date_param(params, name):
    value = params.get(name)
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({name: 'Use an ISO date (YYYY-MM-DD).'}) from exc
    return parsed


def _pct(part, whole):
    return round(part * 100 / whole, 1) if whole else None


class AdminDashboardView(APIView):
    """
    Admin overview (M4-01 to M4-22). Department, semester and date filters apply
    wherever the data has that dimension: dates narrow the time-based charts and
    lists, department and semester narrow students, subjects, classes, attendance,
    assignments and events.
    """

    permission_classes = [IsAdmin]

    def get(self, request):
        params = request.query_params
        start = _date_param(params, 'date_from')
        end = _date_param(params, 'date_to')
        if start and end and start > end:
            raise ValidationError({'date_to': 'Must be on or after date_from.'})

        department_id = params.get('department')
        semester_id = params.get('semester')
        if department_id:
            if not department_id.isdigit() or not Department.objects.filter(pk=department_id).exists():
                raise ValidationError({'department': 'Choose an existing department.'})
        if semester_id:
            if not semester_id.isdigit() or not Semester.objects.filter(pk=semester_id).exists():
                raise ValidationError({'semester': 'Choose an existing semester.'})

        now = timezone.now()
        today = timezone.localdate()
        Event.objects.sync_statuses()

        # ------------------------------------------------------------ people
        students = Student.objects.select_related('user', 'department', 'semester')
        if department_id:
            students = students.filter(department_id=department_id)
        if semester_id:
            students = students.filter(semester_id=semester_id)
        if start:
            students = students.filter(created_at__date__gte=start)
        if end:
            students = students.filter(created_at__date__lte=end)

        active_students = students.filter(
            record_status=Student.RecordStatus.ACTIVE,
            user__status=User.Status.ACTIVE,
        )
        student_distribution = list(
            students.values('department__name').annotate(students=Count('id')).order_by('department__name')
        )
        for row in student_distribution:
            row['department'] = row.pop('department__name') or 'Unassigned'

        trend_start = start or (today.replace(day=1) - timedelta(days=150))
        trend_end = end or today
        enrollment_trends = [
            {'month': row['month'].strftime('%Y-%m'), 'students': row['count']}
            for row in (
                students.filter(created_at__date__gte=trend_start, created_at__date__lte=trend_end)
                .annotate(month=TruncMonth('created_at')).values('month')
                .annotate(count=Count('id')).order_by('month')
            )
        ]

        faculty_users = User.objects.filter(role=User.Role.FACULTY)
        if department_id:
            faculty_users = faculty_users.filter(faculty_profile__department_id=department_id)
        if start:
            faculty_users = faculty_users.filter(date_joined__date__gte=start)
        if end:
            faculty_users = faculty_users.filter(date_joined__date__lte=end)

        faculty_profiles = Faculty.objects.all()
        if department_id:
            faculty_profiles = faculty_profiles.filter(department_id=department_id)
        faculty_distribution = list(
            faculty_profiles.values('department__name').annotate(faculty=Count('id')).order_by('department__name'))
        for row in faculty_distribution:
            row['department'] = row.pop('department__name') or 'Unassigned'

        # ------------------------------------------------------------ academics
        subjects = Subject.objects.filter(is_active=True)
        classes_today = Timetable.objects.filter(day=WEEKDAYS[today.weekday()])
        if department_id:
            subjects = subjects.filter(department_id=department_id)
            classes_today = classes_today.filter(subject__department_id=department_id)
        if semester_id:
            subjects = subjects.filter(semester_id=semester_id)
            classes_today = classes_today.filter(section__semester_id=semester_id)

        records = AttendanceRecord.objects.all()
        if department_id:
            records = records.filter(student__department_id=department_id)
        if semester_id:
            records = records.filter(student__semester_id=semester_id)
        today_counts = records.filter(session__attendance_date=today).aggregate(
            total=Count('id'), attended=Count('id', filter=ATTENDED),
            present=Count('id', filter=Q(status='PRESENT')), late=Count('id', filter=Q(status='LATE')),
            absent=Count('id', filter=Q(status='ABSENT')))
        todays_attendance_detail = {**today_counts, 'percentage': _pct(today_counts['attended'], today_counts['total'])}

        chart_records = records
        chart_start = start or (today.replace(day=1) - timedelta(days=150))
        chart_records = chart_records.filter(session__attendance_date__gte=chart_start,
                                             session__attendance_date__lte=end or today)
        attendance_trends = [
            {'month': r['month'].strftime('%Y-%m'), 'total': r['total'], 'percentage': _pct(r['attended'], r['total'])}
            for r in (chart_records.annotate(month=TruncMonth('session__attendance_date')).values('month')
                      .annotate(total=Count('id'), attended=Count('id', filter=ATTENDED)).order_by('month'))]
        department_attendance = [
            {'department': r['student__department__name'] or 'Unassigned', 'total': r['total'],
             'percentage': _pct(r['attended'], r['total'])}
            for r in (chart_records.values('student__department__name')
                      .annotate(total=Count('id'), attended=Count('id', filter=ATTENDED))
                      .order_by('student__department__name'))]

        # ------------------------------------------------------------ assignments
        filter_params = {k: v for k, v in (('department', department_id), ('semester', semester_id)) if v}
        open_assignments = Assignment.objects.filter(is_published=True, is_archived=False)
        if department_id:
            open_assignments = open_assignments.filter(section__course__department_id=department_id)
        if semester_id:
            open_assignments = open_assignments.filter(semester_id=semester_id)
        awaiting = AssignmentSubmission.objects.filter(
            assignment__in=open_assignments, status__in=['submitted', 'late'])
        pending_assignments = open_assignments.filter(
            Q(deadline__gte=now) | Q(id__in=awaiting.values('assignment_id'))).count()

        chart_params = {**filter_params}
        if start:
            chart_params['date_from'] = start.isoformat()
        if end:
            chart_params['date_to'] = end.isoformat()
        rows = assignment_rows(chart_params)
        ids = [r['id'] for r in rows]
        subs = AssignmentSubmission.objects.filter(assignment_id__in=ids).aggregate(
            evaluated=Count('id', filter=Q(status='evaluated')),
            late=Count('id', filter=~Q(status='evaluated') & Q(status__in=['submitted', 'late'])
                       & Q(submitted_at__gt=F('assignment__deadline'))),
            submitted=Count('id', filter=~Q(status='evaluated') & Q(status__in=['submitted', 'late'])
                            & ~Q(submitted_at__gt=F('assignment__deadline'))))
        assignment_status = [
            {'status': 'Pending', 'count': sum(r['pending'] for r in rows)},
            {'status': 'Submitted', 'count': subs['submitted']},
            {'status': 'Late', 'count': subs['late']},
            {'status': 'Evaluated', 'count': subs['evaluated']},
        ]

        # ------------------------------------------------------------ events and notices
        upcoming = Event.objects.filter(is_published=True, status='UPCOMING', start_datetime__gt=now)
        if department_id:
            upcoming = upcoming.filter(organizing_department_id=department_id)
        active_notices = Notice.objects.filter(is_published=True, is_archived=False).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        event_params = {**filter_params}
        event_params.pop('semester', None)  # events have no semester
        if start:
            event_params['date_from'] = start.isoformat()
        if end:
            event_params['date_to'] = end.isoformat()
        event_participation = [
            {'event': r['title'], 'registered': r['registered'], 'attended': r['attended']}
            for r in event_rows(event_params) if r['is_published'] and r['status'] != 'CANCELLED'][:8]

        # ------------------------------------------------------------ recent activity
        recent = []
        for student in students.order_by('-created_at')[:5]:
            recent.append({
                'id': f'student-{student.id}', 'type': 'student',
                'title': f"New student: {student.user.get_full_name() or student.user.username}",
                'detail': f"{student.enrollment_number} · {student.department.name if student.department else 'Unassigned'}",
                'created_at': student.created_at,
                # kept for older clients that read the student fields
                'student': student.user.get_full_name() or student.user.username,
                'enrollment_number': student.enrollment_number,
                'department': student.department.name if student.department else 'Unassigned',
            })
        for notice in Notice.objects.filter(is_published=True, is_archived=False).order_by('-created_at')[:5]:
            recent.append({'id': f'notice-{notice.id}', 'type': 'notice', 'title': f'Notice: {notice.title}',
                           'detail': notice.get_category_display(), 'created_at': notice.created_at})
        for a in open_assignments.select_related('section').order_by('-created_at')[:5]:
            recent.append({'id': f'assignment-{a.id}', 'type': 'assignment', 'title': f'Assignment: {a.title}',
                           'detail': a.subject_name or a.section.name, 'created_at': a.created_at})
        for e in Event.objects.filter(is_published=True).order_by('-created_at')[:5]:
            recent.append({'id': f'event-{e.id}', 'type': 'event', 'title': f'Event: {e.title}',
                           'detail': e.venue, 'created_at': e.created_at})
        recent.sort(key=lambda item: item['created_at'], reverse=True)

        return Response({
            'stats': {
                'total_students': students.count(),
                'total_faculty': faculty_users.count(),
                'total_departments': Department.objects.count(),
                'total_subjects': subjects.count(),
                'active_students': active_students.count(),
                'active_faculty': faculty_users.filter(status=User.Status.ACTIVE).count(),
                'todays_classes': classes_today.count(),
                'todays_attendance': todays_attendance_detail['percentage'],
                'todays_attendance_detail': todays_attendance_detail,
                'pending_assignments': pending_assignments,
                'upcoming_events': upcoming.count(),
                'active_notices': active_notices.count(),
            },
            'student_distribution': student_distribution,
            'faculty_distribution': faculty_distribution,
            'attendance_trends': attendance_trends,
            'department_attendance': department_attendance,
            'assignment_status': assignment_status,
            'event_participation': event_participation,
            'enrollment_trends': enrollment_trends,
            'recent_activities': recent[:10],
            'filters': {
                'departments': list(Department.objects.order_by('name').values('id', 'name')),
                'semesters': list(
                    Semester.objects.select_related('academic_year')
                    .order_by('-academic_year__start_date', 'number')
                    .values('id', 'number', 'academic_year__name')),
            },
            'unavailable_metrics': [],
        })
