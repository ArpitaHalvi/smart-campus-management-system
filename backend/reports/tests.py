import csv

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from academics.models import Department
from students.models import Student


class StudentReportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        admin = User.objects.create_user(
            username='reports-admin', email='reports-admin@example.test',
            password='test-password', role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin)
        self.department = Department.objects.create(name='Science')
        user = User.objects.create_user(
            username='report-student', email='report-student@example.test',
            password='test-password', first_name='Riley', last_name='Student',
            role=User.Role.STUDENT,
        )
        self.student = Student.objects.create(
            user=user, enrollment_number='SC20260009', department=self.department,
        )

    def test_report_supports_search_and_department_filter(self):
        response = self.client.get('/api/reports/students/', {
            'search': 'Riley', 'department': self.department.pk,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['enrollment_number'], 'SC20260009')

    def test_csv_export_contains_filtered_student_rows(self):
        response = self.client.get('/api/reports/students/export/', {
            'department': self.department.pk,
        })

        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(response.content.decode('utf-8-sig').splitlines()))
        self.assertEqual(rows[1][0], 'SC20260009')
        self.assertEqual(rows[1][4], 'Science')

    def test_student_report_supports_admission_date_range(self):
        self.student.admission_date = '2026-09-10'
        self.student.save()

        included = self.client.get('/api/reports/students/', {'date_from': '2026-09-01'})
        excluded = self.client.get('/api/reports/students/', {'date_to': '2026-09-09'})

        self.assertEqual(included.data['count'], 1)
        self.assertEqual(excluded.data['count'], 0)


class FacultyReportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        admin = User.objects.create_user(
            username='faculty-report-admin', email='faculty-report-admin@example.test',
            password='test-password', role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin)
        self.department = Department.objects.create(name='Mathematics')
        self.faculty = User.objects.create_user(
            username='faculty-report-user', email='faculty-report@example.test',
            password='test-password', first_name='Taylor', last_name='Lecturer',
            role=User.Role.FACULTY,
        )
        self.department.head = self.faculty
        self.department.save()

    def test_faculty_report_filters_department_head_and_status(self):
        response = self.client.get('/api/reports/faculty/', {
            'department': self.department.pk, 'account_status': 'active',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['department_heads'], ['Mathematics'])

    def test_faculty_csv_export_includes_department_head_assignment(self):
        response = self.client.get('/api/reports/faculty/export/')

        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(response.content.decode('utf-8-sig').splitlines()))
        self.assertEqual(rows[1][0], 'faculty-report-user')
        self.assertEqual(rows[1][5], 'Mathematics')

    def test_faculty_report_is_admin_only(self):
        student = User.objects.create_user(
            username='report-student-user', email='report-student-user@example.test',
            password='test-password', role=User.Role.STUDENT,
        )
        self.client.force_authenticate(student)

        response = self.client.get('/api/reports/faculty/')

        self.assertEqual(response.status_code, 403)
