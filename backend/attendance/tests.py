"""
Attendance sessions: who is recorded as taking the class.

Run: python manage.py test attendance --settings=config.test_settings
"""
from django.contrib.auth import get_user_model
from django.urls import reverse

from accounts.testing import PASSWORD, BaseAPITest
from attendance.models import AttendanceSession
from faculty.models import Faculty
from subjects.models import Subject, SubjectAllocation

User = get_user_model()


class SessionFacultyTests(BaseAPITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.fac = Faculty.objects.create(user=cls.faculty, employee_id='F1', department=cls.dept,
                                         designation='Professor')
        cls.subject = Subject.objects.create(name='Maths', code='M101', department=cls.dept,
                                             semester=cls.sem1, section=cls.sec_a)
        SubjectAllocation.objects.create(subject=cls.subject, faculty=cls.fac)

    def payload(self, **extra):
        return {'subject': self.subject.id, 'section': self.sec_a.id,
                'attendance_date': '2026-11-22', 'session_number': 1, **extra}

    def create(self, client, **extra):
        return client.post(reverse('attendance-session-list'), self.payload(**extra))

    def test_admin_without_a_faculty_profile_can_start_a_session(self):
        # The marking screen sends no faculty for an admin; this used to be a 400
        res = self.create(self.as_admin())
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['faculty'], self.fac.id)  # the subject's only allocated faculty

    def test_a_null_faculty_is_treated_as_not_given(self):
        res = self.create(self.as_admin(), faculty=None)
        self.assertEqual(res.status_code, 201, res.data)

    def test_faculty_member_defaults_to_themselves(self):
        other_user = User.objects.create_user('fac2', 'fac2@t.edu', PASSWORD, role='FACULTY')
        other = Faculty.objects.create(user=other_user, employee_id='F2', department=self.dept,
                                       designation='Lecturer')
        SubjectAllocation.objects.create(subject=self.subject, faculty=other)
        res = self.create(self.as_faculty())
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['faculty'], self.fac.id)

    def test_admin_must_choose_when_several_faculty_teach_the_subject(self):
        other_user = User.objects.create_user('fac2', 'fac2@t.edu', PASSWORD, role='FACULTY')
        other = Faculty.objects.create(user=other_user, employee_id='F2', department=self.dept,
                                       designation='Lecturer')
        SubjectAllocation.objects.create(subject=self.subject, faculty=other)
        res = self.create(self.as_admin())
        self.assertEqual(res.status_code, 400)
        self.assertIn('faculty', res.data)

    def test_admin_must_choose_when_nobody_is_allocated(self):
        SubjectAllocation.objects.all().delete()
        res = self.create(self.as_admin())
        self.assertEqual(res.status_code, 400)
        self.assertIn('faculty', res.data)

    def test_an_explicit_faculty_is_still_checked_against_the_allocation(self):
        SubjectAllocation.objects.all().delete()
        res = self.create(self.as_admin(), faculty=self.fac.id)
        self.assertEqual(res.status_code, 400)

    def test_duplicate_session_is_still_rejected(self):
        self.assertEqual(self.create(self.as_admin()).status_code, 201)
        self.assertEqual(self.create(self.as_admin()).status_code, 400)
        self.assertEqual(AttendanceSession.objects.count(), 1)
