from datetime import date, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdmin
from academics.models import Department, Semester
from students.models import Student


def _date_param(params, name):
    value = params.get(name)
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({name: 'Use an ISO date (YYYY-MM-DD).'}) from exc
    return parsed


class AdminDashboardView(APIView):
    """Admin overview for student and account data currently available."""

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
            students.values('department__name')
            .annotate(students=Count('id'))
            .order_by('department__name')
        )
        for row in student_distribution:
            row['department'] = row.pop('department__name') or 'Unassigned'

        today = timezone.localdate()
        trend_start = start or (today.replace(day=1) - timedelta(days=150))
        trend_end = end or today
        trends = (
            students.filter(created_at__date__gte=trend_start, created_at__date__lte=trend_end)
            .annotate(month=TruncMonth('created_at'))
            .values('month')
            .annotate(count=Count('id'))
            .order_by('month')
        )
        enrollment_trends = [
            {'month': row['month'].strftime('%Y-%m'), 'students': row['count']}
            for row in trends
        ]

        faculty = User.objects.filter(role=User.Role.FACULTY)
        if start:
            faculty = faculty.filter(date_joined__date__gte=start)
        if end:
            faculty = faculty.filter(date_joined__date__lte=end)
        departments = list(Department.objects.order_by('name').values('id', 'name'))
        semesters = list(
            Semester.objects.select_related('academic_year')
            .order_by('-academic_year__start_date', 'number')
            .values('id', 'number', 'academic_year__name')
        )

        recent_students = students.order_by('-created_at')[:8]
        recent_activities = [
            {
                'id': student.id,
                'student': student.user.get_full_name() or student.user.username,
                'enrollment_number': student.enrollment_number,
                'department': student.department.name if student.department else 'Unassigned',
                'created_at': student.created_at,
            }
            for student in recent_students
        ]

        return Response({
            'stats': {
                'total_students': students.count(),
                'total_faculty': faculty.count(),
                'total_departments': Department.objects.count(),
                'total_subjects': None,
                'active_students': active_students.count(),
                'active_faculty': faculty.filter(status=User.Status.ACTIVE).count(),
                'todays_classes': None,
                'todays_attendance': None,
                'pending_assignments': None,
                'upcoming_events': None,
                'active_notices': None,
            },
            'student_distribution': student_distribution,
            'faculty_distribution': None,
            'attendance_trends': None,
            'department_attendance': None,
            'assignment_status': None,
            'event_participation': None,
            'enrollment_trends': enrollment_trends,
            'recent_activities': recent_activities,
            'filters': {'departments': departments, 'semesters': semesters},
            'unavailable_metrics': [
                'total_subjects', 'todays_classes', 'todays_attendance',
                'pending_assignments', 'upcoming_events', 'active_notices',
                'faculty_distribution', 'attendance_trends',
                'department_attendance', 'assignment_status', 'event_participation',
            ],
        })
