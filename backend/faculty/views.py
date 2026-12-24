from datetime import datetime, date

from django.shortcuts import get_object_or_404
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.filters import SearchFilter
from rest_framework.pagination import PageNumberPagination

from accounts.permissions import IsAdmin, IsAdminOrFaculty
from .models import Faculty
from .serializers import FacultySerializer, next_employee_id


class FacultyPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class FacultyListCreateView(ListCreateAPIView):

    # An explicit order keeps pagination stable (pages never repeat or skip rows)
    queryset = Faculty.objects.select_related('user', 'department').order_by('employee_id')
    serializer_class = FacultySerializer
    pagination_class = FacultyPagination

    filter_backends = [SearchFilter]
    search_fields = [
        'employee_id',
        'user__first_name',
        'user__last_name',
        'user__email'
    ]

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdmin()]
        return [IsAdminOrFaculty()]

    def get_queryset(self):
        queryset = super().get_queryset()

        department = self.request.query_params.get('department')
        designation = self.request.query_params.get('designation')

        if department:
            queryset = queryset.filter(department_id=department)

        if designation:
            queryset = queryset.filter(designation__icontains=designation)

        return queryset


class FacultyDetailView(RetrieveUpdateAPIView):

    queryset = Faculty.objects.select_related('user', 'department')
    serializer_class = FacultySerializer
    http_method_names = ['get', 'patch']

    def get_permissions(self):
        if self.request.method == 'PATCH':
            return [IsAdmin()]
        return [IsAdminOrFaculty()]


class NextFacultyIdView(APIView):
    """GET -> the employee ID the next record would get. A preview, not a reservation."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({'employee_id': next_employee_id()})


class FacultyWorkloadView(APIView):
    """
    GET -> a faculty member's teaching load: how many subjects and classes they
    are assigned, and how many timetable periods and hours that is a week.
    Admins can see anyone's; a faculty member can see their own.

    "Classes" here are the department/semester/section groups they teach, which
    is how a faculty member is assigned to a class: through the subject.
    """

    def get_permissions(self):
        return [IsAdminOrFaculty()]

    def get(self, request, pk):
        from subjects.models import SubjectAllocation
        from timetable.models import Timetable

        faculty = get_object_or_404(Faculty.objects.select_related('user'), pk=pk)
        if request.user.role == 'FACULTY' and faculty.user_id != request.user.id:
            return Response({'detail': 'You can only view your own workload.'}, status=403)

        allocations = SubjectAllocation.objects.filter(faculty=faculty).select_related(
            'subject', 'subject__department', 'subject__semester', 'subject__section',
            'subject__section__course',
        ).order_by('subject__code')
        subjects, classes = [], {}
        for a in allocations:
            sub = a.subject
            subjects.append({
                'id': sub.id, 'code': sub.code, 'name': sub.name, 'is_active': sub.is_active,
                'department': sub.department.name, 'semester': sub.semester.number,
                'section': sub.section.name,
            })
            if not sub.is_active:
                continue
            key = sub.section_id
            entry = classes.setdefault(key, {
                'section_id': sub.section_id, 'section': sub.section.name,
                'course': sub.section.course.name, 'semester': sub.semester.number,
                'subjects': [],
            })
            entry['subjects'].append(sub.code)

        periods = Timetable.objects.filter(faculty=faculty)
        by_day = {day: 0 for day in Timetable.Day.values}
        minutes = 0
        for t in periods:
            by_day[t.day] += 1
            minutes += (
                datetime.combine(date.min, t.end_time) - datetime.combine(date.min, t.start_time)
            ).seconds // 60

        return Response({
            'faculty': faculty.id,
            'employee_id': faculty.employee_id,
            'name': faculty.user.get_full_name() or faculty.user.username,
            'subjects': len([s for s in subjects if s['is_active']]),
            'classes': len(classes),
            'periods_per_week': periods.count(),
            'hours_per_week': round(minutes / 60, 1),
            'periods_by_day': by_day,
            'subject_list': subjects,
            'class_list': list(classes.values()),
        })
