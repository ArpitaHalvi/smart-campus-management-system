from django.urls import path

from .academic import (
    AssignmentReportExportView,
    AssignmentReportView,
    AttendanceReportExportView,
    AttendanceReportView,
    EventReportExportView,
    EventReportView,
)
from .views import (
    FacultyReportExportView,
    FacultyReportView,
    StudentReportExportView,
    StudentReportView,
)

urlpatterns = [
    path('students/export/', StudentReportExportView.as_view(), name='student-report-export'),
    path('students/', StudentReportView.as_view(), name='student-report'),
    path('faculty/export/', FacultyReportExportView.as_view(), name='faculty-report-export'),
    path('faculty/', FacultyReportView.as_view(), name='faculty-report'),
    path('attendance/export/', AttendanceReportExportView.as_view(), name='attendance-report-export'),
    path('attendance/', AttendanceReportView.as_view(), name='attendance-report'),
    path('assignments/export/', AssignmentReportExportView.as_view(), name='assignment-report-export'),
    path('assignments/', AssignmentReportView.as_view(), name='assignment-report'),
    path('events/export/', EventReportExportView.as_view(), name='event-report-export'),
    path('events/', EventReportView.as_view(), name='event-report'),
]
