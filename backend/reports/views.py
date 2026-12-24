from datetime import date

from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdmin
from academics.models import Department, Semester
from students.models import Student

from .exporting import csv_safe as _csv_safe, tabular_response


class StudentReportSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    account_status = serializers.CharField(source='user.status', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True, default=None)
    semester_number = serializers.IntegerField(source='semester.number', read_only=True, default=None)
    academic_year = serializers.CharField(source='semester.academic_year.name', read_only=True, default=None)
    section_name = serializers.CharField(source='section.name', read_only=True, default=None)

    class Meta:
        model = Student
        fields = (
            'id', 'enrollment_number', 'first_name', 'last_name', 'email',
            'department_name', 'semester_number', 'academic_year',
            'section_name', 'account_status', 'record_status', 'admission_date',
        )


def _date_param(params, name):
    value = params.get(name, '').strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({name: 'Use an ISO date (YYYY-MM-DD).'}) from exc


def _date_range(params):
    start = _date_param(params, 'date_from')
    end = _date_param(params, 'date_to')
    if start and end and start > end:
        raise ValidationError({'date_to': 'Must be on or after date_from.'})
    return start, end


def _student_report_queryset(params):
    queryset = Student.objects.select_related(
        'user', 'department', 'semester__academic_year', 'section'
    ).order_by('enrollment_number')

    search = params.get('search', '').strip()
    if search:
        queryset = queryset.filter(
            Q(enrollment_number__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(user__email__icontains=search)
            | Q(department__name__icontains=search)
            | Q(course__name__icontains=search)
        )

    for param, model, field, label in (
        ('department', Department, 'department_id', 'department'),
        ('semester', Semester, 'semester_id', 'semester'),
    ):
        value = params.get(param)
        if value:
            if not value.isdigit() or not model.objects.filter(pk=value).exists():
                raise ValidationError({param: f'Choose an existing {label}.'})
            queryset = queryset.filter(**{field: value})

    section = params.get('section', '').strip()
    if section:
        queryset = queryset.filter(section__name__iexact=section)

    account_status = params.get('account_status', 'all').lower()
    status_filters = {
        'active': User.Status.ACTIVE,
        'inactive': User.Status.INACTIVE,
        'suspended': User.Status.SUSPENDED,
    }
    if account_status not in (*status_filters, 'all'):
        raise ValidationError({'account_status': 'Choose active, inactive, suspended, or all.'})
    if account_status != 'all':
        queryset = queryset.filter(user__status=status_filters[account_status])

    record = params.get('record', 'all').lower()
    record_filters = {
        'active': Student.RecordStatus.ACTIVE,
        'archived': Student.RecordStatus.ARCHIVED,
    }
    if record not in (*record_filters, 'all'):
        raise ValidationError({'record': 'Choose active, archived, or all.'})
    if record != 'all':
        queryset = queryset.filter(record_status=record_filters[record])

    start, end = _date_range(params)
    if start:
        queryset = queryset.filter(admission_date__gte=start)
    if end:
        queryset = queryset.filter(admission_date__lte=end)
    return queryset


class StudentReportPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100


class StudentReportView(APIView):
    """Searchable, filterable student listing for admin reports."""

    permission_classes = [IsAdmin]

    def get(self, request):
        queryset = _student_report_queryset(request.query_params)
        paginator = StudentReportPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(StudentReportSerializer(page, many=True).data)


def _csv_safe(value):
    text = '' if value is None else str(value)
    if text.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + text
    return text


class StudentReportExportView(APIView):
    """Download the currently filtered student report as CSV (default) or PDF (?export_format=pdf)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        queryset = _student_report_queryset(request.query_params)
        rows = [[
            student.enrollment_number,
            student.user.first_name,
            student.user.last_name,
            student.user.email,
            student.department.name if student.department else '',
            student.semester.number if student.semester else '',
            student.semester.academic_year.name if student.semester else '',
            student.section.name if student.section else '',
            student.user.status,
            student.record_status,
            student.admission_date,
        ] for student in queryset.iterator()]
        return tabular_response(
            request, 'student-report', 'Student report',
            ['Enrollment number', 'First name', 'Last name', 'Email', 'Department', 'Semester',
             'Academic year', 'Section', 'Account status', 'Record status', 'Admission date'], rows)


class FacultyReportSerializer(serializers.ModelSerializer):
    department_heads = serializers.SerializerMethodField()
    employee_id = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    designation = serializers.SerializerMethodField()
    subjects = serializers.SerializerMethodField()
    subject_count = serializers.SerializerMethodField()
    classes_per_week = serializers.SerializerMethodField()
    hours_per_week = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'first_name', 'last_name', 'email',
            'status', 'date_joined', 'last_login', 'department_heads',
            'employee_id', 'department_name', 'designation',
            'subjects', 'subject_count', 'classes_per_week', 'hours_per_week',
        )

    def _profile(self, user):
        return self.context['profiles'].get(user.id)

    def _workload(self, user):
        return self.context['workload'].get(user.id, {})

    def get_department_heads(self, user):
        return self.context['department_heads'].get(user.id, [])

    def get_employee_id(self, user):
        profile = self._profile(user)
        return profile.employee_id if profile else None

    def get_department_name(self, user):
        profile = self._profile(user)
        return profile.department.name if profile and profile.department else None

    def get_designation(self, user):
        profile = self._profile(user)
        return profile.designation if profile else None

    def get_subjects(self, user):
        return self._workload(user).get('subjects', [])

    def get_subject_count(self, user):
        return len(self._workload(user).get('subjects', []))

    def get_classes_per_week(self, user):
        return self._workload(user).get('periods', 0)

    def get_hours_per_week(self, user):
        return round(self._workload(user).get('minutes', 0) / 60, 1)


def _faculty_report_data(params):
    queryset = User.objects.filter(role=User.Role.FACULTY).order_by(
        'last_name', 'first_name', 'username'
    )
    search = params.get('search', '').strip()
    if search:
        queryset = queryset.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(faculty_profile__employee_id__icontains=search)
            | Q(headed_departments__name__icontains=search)
        ).distinct()

    account_status = params.get('account_status', 'all').lower()
    status_filters = {
        'active': User.Status.ACTIVE,
        'inactive': User.Status.INACTIVE,
        'suspended': User.Status.SUSPENDED,
    }
    if account_status not in (*status_filters, 'all'):
        raise ValidationError({'account_status': 'Choose active, inactive, suspended, or all.'})
    if account_status != 'all':
        queryset = queryset.filter(status=status_filters[account_status])

    department = params.get('department')
    if department:
        if not department.isdigit() or not Department.objects.filter(pk=department).exists():
            raise ValidationError({'department': 'Choose an existing department.'})
        queryset = queryset.filter(
            Q(faculty_profile__department_id=department) | Q(headed_departments__id=department)
        ).distinct()

    designation = params.get('designation', '').strip()
    if designation:
        queryset = queryset.filter(faculty_profile__designation__iexact=designation)

    start, end = _date_range(params)
    if start:
        queryset = queryset.filter(date_joined__date__gte=start)
    if end:
        queryset = queryset.filter(date_joined__date__lte=end)

    users = list(queryset)
    ids = [user.id for user in users]
    departments_by_head = {}
    for row in Department.objects.filter(head_id__in=ids).values('head_id', 'name'):
        departments_by_head.setdefault(row['head_id'], []).append(row['name'])

    from faculty.models import Faculty
    from subjects.models import SubjectAllocation
    from timetable.models import Timetable

    profiles = {f.user_id: f for f in Faculty.objects.filter(user_id__in=ids).select_related('department')}
    by_faculty_id = {f.id: f.user_id for f in profiles.values()}
    workload = {}
    for alloc in SubjectAllocation.objects.filter(faculty_id__in=by_faculty_id, subject__is_active=True).select_related('subject'):
        entry = workload.setdefault(by_faculty_id[alloc.faculty_id], {'subjects': [], 'periods': 0, 'minutes': 0})
        entry['subjects'].append(f'{alloc.subject.code} {alloc.subject.name}')
    for slot in Timetable.objects.filter(faculty_id__in=by_faculty_id):
        entry = workload.setdefault(by_faculty_id[slot.faculty_id], {'subjects': [], 'periods': 0, 'minutes': 0})
        entry['periods'] += 1
        entry['minutes'] += (slot.end_time.hour * 60 + slot.end_time.minute) - (slot.start_time.hour * 60 + slot.start_time.minute)
    return users, {'department_heads': departments_by_head, 'profiles': profiles, 'workload': workload}


class FacultyReportView(APIView):
    """Filterable faculty directory with subject allocation and workload (M4-31 to M4-35)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        users, context = _faculty_report_data(request.query_params)
        paginator = StudentReportPagination()
        page = paginator.paginate_queryset(users, request, view=self)
        serializer = FacultyReportSerializer(page, many=True, context=context)
        return paginator.get_paginated_response(serializer.data)


class FacultyReportExportView(APIView):
    """Download the currently filtered faculty report as CSV (default) or PDF (?export_format=pdf)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        users, context = _faculty_report_data(request.query_params)
        data = FacultyReportSerializer(users, many=True, context=context).data
        rows = [[
            d['username'], d['first_name'], d['last_name'], d['email'], d['status'],
            ', '.join(d['department_heads']), d['date_joined'], d['last_login'],
            d['employee_id'], d['department_name'], d['designation'], '; '.join(d['subjects']),
            d['subject_count'], d['classes_per_week'], d['hours_per_week'],
        ] for d in data]
        return tabular_response(
            request, 'faculty-report', 'Faculty report',
            ['Username', 'First name', 'Last name', 'Email', 'Account status', 'Department head of',
             'Date joined', 'Last login', 'Employee ID', 'Department', 'Designation', 'Subjects',
             'Subject count', 'Periods per week', 'Hours per week'], rows)
