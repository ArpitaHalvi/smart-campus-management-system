import csv
from datetime import date

from django.db.models import Q
from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdmin
from academics.models import Department, Semester
from students.models import Student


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
    """Download the currently filtered student report as CSV."""

    permission_classes = [IsAdmin]

    def get(self, request):
        queryset = _student_report_queryset(request.query_params)
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="student-report.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow([
            'Enrollment number', 'First name', 'Last name', 'Email',
            'Department', 'Semester', 'Academic year', 'Section',
            'Account status', 'Record status', 'Admission date',
        ])
        for student in queryset.iterator():
            row = [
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
            ]
            writer.writerow([_csv_safe(value) for value in row])
        return response


class FacultyReportSerializer(serializers.ModelSerializer):
    department_heads = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'first_name', 'last_name', 'email',
            'status', 'date_joined', 'last_login', 'department_heads',
        )

    def get_department_heads(self, user):
        return self.context['department_heads'].get(user.id, [])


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
        queryset = queryset.filter(headed_departments__id=department)

    start, end = _date_range(params)
    if start:
        queryset = queryset.filter(date_joined__date__gte=start)
    if end:
        queryset = queryset.filter(date_joined__date__lte=end)

    users = list(queryset)
    departments_by_head = {}
    for row in Department.objects.filter(head_id__in=[user.id for user in users]).values('head_id', 'name'):
        departments_by_head.setdefault(row['head_id'], []).append(row['name'])
    return users, departments_by_head


class FacultyReportView(APIView):
    """Filterable faculty directory and account-status report."""

    permission_classes = [IsAdmin]

    def get(self, request):
        users, departments_by_head = _faculty_report_data(request.query_params)
        paginator = StudentReportPagination()
        page = paginator.paginate_queryset(users, request, view=self)
        serializer = FacultyReportSerializer(
            page,
            many=True,
            context={'department_heads': departments_by_head},
        )
        return paginator.get_paginated_response(serializer.data)


class FacultyReportExportView(APIView):
    """Download the currently filtered faculty report as CSV."""

    permission_classes = [IsAdmin]

    def get(self, request):
        users, departments_by_head = _faculty_report_data(request.query_params)
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="faculty-report.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow([
            'Username', 'First name', 'Last name', 'Email',
            'Account status', 'Department head of', 'Date joined', 'Last login',
        ])
        for user in users:
            row = [
                user.username, user.first_name, user.last_name, user.email,
                user.status, ', '.join(departments_by_head.get(user.id, [])),
                user.date_joined, user.last_login,
            ]
            writer.writerow([_csv_safe(value) for value in row])
        return response
