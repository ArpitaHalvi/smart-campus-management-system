from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from academics.models import AcademicYear, Department, Semester
from students.models import Student


class AdminDashboardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='dashboard-admin', email='dashboard-admin@example.test',
            password='test-password', role=User.Role.ADMIN,
        )
        self.client.force_authenticate(self.admin)
        self.department = Department.objects.create(name='Engineering')
        year = AcademicYear.objects.create(
            name='2026-27', start_date='2026-06-01', end_date='2027-05-31'
        )
        self.semester = Semester.objects.create(
            academic_year=year, number=1, start_date='2026-06-01', end_date='2026-11-30'
        )
        student_user = User.objects.create_user(
            username='dashboard-student', email='dashboard-student@example.test',
            password='test-password', role=User.Role.STUDENT,
        )
        Student.objects.create(
            user=student_user, enrollment_number='SC20260001',
            department=self.department, semester=self.semester,
        )

    def test_dashboard_summarizes_students_and_marks_missing_modules_unavailable(self):
        response = self.client.get('/api/dashboard/', {
            'department': self.department.pk, 'semester': self.semester.pk,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['stats']['total_students'], 1)
        self.assertEqual(response.data['stats']['active_students'], 1)
        self.assertIsNone(response.data['stats']['todays_attendance'])
        self.assertEqual(response.data['student_distribution'], [
            {'students': 1, 'department': 'Engineering'},
        ])

    def test_dashboard_rejects_invalid_date_range(self):
        response = self.client.get('/api/dashboard/', {
            'date_from': '2026-11-01', 'date_to': '2026-10-01',
        })

        self.assertEqual(response.status_code, 400)
