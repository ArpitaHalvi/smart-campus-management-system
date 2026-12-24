from django.urls import path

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
]