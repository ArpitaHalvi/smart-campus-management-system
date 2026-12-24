"""Shared helpers for the Member 1 test suites."""
from datetime import date

from rest_framework.test import APIClient, APITestCase

from academics.models import AcademicYear, Course, Department, Section, Semester
from accounts.models import User
from students.models import Student

PASSWORD = 'Str0ng#Pass-2026'


class BaseAPITest(APITestCase):
    """Creates one admin, faculty member and student, plus a small academic structure."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin1', 'admin1@t.edu', PASSWORD,
                                             first_name='Ada', role=User.Role.ADMIN)
        cls.faculty = User.objects.create_user('fac1', 'fac1@t.edu', PASSWORD,
                                               first_name='Fay', role=User.Role.FACULTY)
        cls.student_user = User.objects.create_user('stu1', 'stu1@t.edu', PASSWORD,
                                                    first_name='Sid', last_name='Rao',
                                                    role=User.Role.STUDENT)

        cls.dept = Department.objects.create(name='Computer Science', code='CSE')
        cls.dept2 = Department.objects.create(name='Mechanical', code='ME')
        cls.year = AcademicYear.objects.create(
            name='2026-27', start_date=date(2026, 6, 1), end_date=date(2027, 5, 31), is_current=True)
        cls.sem1 = Semester.objects.create(
            academic_year=cls.year, number=1, start_date=date(2026, 6, 1), end_date=date(2026, 11, 30))
        cls.sem2 = Semester.objects.create(
            academic_year=cls.year, number=2, start_date=date(2026, 12, 1), end_date=date(2027, 5, 31))
        cls.course = Course.objects.create(name='B.Tech', code='BT', department=cls.dept, duration_years=4)
        cls.course2 = Course.objects.create(name='Diploma', code='DIP', department=cls.dept2, duration_years=3)
        cls.sec_a = Section.objects.create(course=cls.course, semester=cls.sem1, name='A', capacity=60)
        cls.sec_b = Section.objects.create(course=cls.course, semester=cls.sem1, name='B', capacity=60)
        cls.sec_dip = Section.objects.create(course=cls.course2, semester=cls.sem1, name='A')

        cls.student = Student.objects.create(
            user=cls.student_user, enrollment_number='SC20260001',
            department=cls.dept, course=cls.course, semester=cls.sem1, section=cls.sec_a,
            year_of_study=1, gender='MALE', phone='+91 90000 00001')

    # ------------------------------------------------------------------ helpers
    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def as_admin(self):
        return self.client_for(self.admin)

    def as_faculty(self):
        return self.client_for(self.faculty)

    def as_student(self):
        return self.client_for(self.student_user)

    def new_student_payload(self, n=1, **extra):
        return {
            'username': f'newstu{n}', 'email': f'newstu{n}@t.edu', 'password': PASSWORD,
            'first_name': 'New', 'last_name': f'Student{n}', 'department': self.dept.id,
            'course': self.course.id, 'semester': self.sem1.id, 'section': self.sec_a.id,
            'year_of_study': 1, **extra,
        }


class FacultyOpsBase(BaseAPITest):
    """
    BaseAPITest plus the Member 2 building blocks: two faculty members (F1 is
    the `fac1` login, F2 is `fac2`), and two subjects in section A allocated to F1.
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from faculty.models import Faculty
        from subjects.models import Subject, SubjectAllocation

        cls.faculty2 = User.objects.create_user('fac2', 'fac2@t.edu', PASSWORD,
                                                first_name='Finn', role=User.Role.FACULTY)
        cls.fac = Faculty.objects.create(user=cls.faculty, employee_id='F1', department=cls.dept,
                                         designation='Professor')
        cls.fac2 = Faculty.objects.create(user=cls.faculty2, employee_id='F2', department=cls.dept2,
                                          designation='Lecturer')
        cls.maths = Subject.objects.create(name='Maths', code='M101', department=cls.dept,
                                           semester=cls.sem1, section=cls.sec_a)
        cls.physics = Subject.objects.create(name='Physics', code='P101', department=cls.dept,
                                             semester=cls.sem1, section=cls.sec_a)
        for subject in (cls.maths, cls.physics):
            SubjectAllocation.objects.create(subject=subject, faculty=cls.fac)

    def as_faculty2(self):
        return self.client_for(self.faculty2)
