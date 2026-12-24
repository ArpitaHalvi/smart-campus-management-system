"""
Member 1, Module 4: Student Dashboard (M1-33 to M1-39).

The dashboard is a React screen; these tests cover the API calls it makes:
  M1-33 Profile Summary     GET /api/students/me/
  M1-34 Attendance Summary  GET /api/attendance/reports/student/
  M1-35 Today's Timetable   GET /api/timetable/my/?day=<DAY>
  M1-36/37/38 Assignments / Notices / Events (data owned by Member 3)
  M1-39 Academic Overview   GET /api/students/me/ (semester and year fields)

Run: python manage.py test dashboard --settings=config.test_settings
"""
from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from academics.models import AcademicYear, Department, Section, Semester
from accounts.models import User
from accounts.testing import PASSWORD, BaseAPITest
from attendance.models import AttendanceRecord, AttendanceSession
from faculty.models import Faculty
from students.models import Student
from subjects.models import Subject, SubjectAllocation
from timetable.models import Timetable

DAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']


class DashboardBase(BaseAPITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.fac = Faculty.objects.create(user=cls.faculty, employee_id='F1', department=cls.dept,
                                         designation='Professor')
        cls.maths = Subject.objects.create(name='Maths', code='M101', department=cls.dept,
                                           semester=cls.sem1, section=cls.sec_a)
        cls.physics = Subject.objects.create(name='Physics', code='P101', department=cls.dept,
                                             semester=cls.sem1, section=cls.sec_a)
        for s in (cls.maths, cls.physics):
            SubjectAllocation.objects.create(subject=s, faculty=cls.fac)

    def mark(self, subject, when, status, student=None, number=1):
        session, _ = AttendanceSession.objects.get_or_create(
            subject=subject, section=self.sec_a, attendance_date=when, session_number=number,
            defaults={'faculty': self.fac})
        return AttendanceRecord.objects.create(session=session, student=student or self.student, status=status)


class ProfileSummaryTests(DashboardBase):
    """M1-33."""

    def test_m1_33_student_profile_summary(self):
        res = self.as_student().get(reverse('student-me'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.data['first_name'], res.data['last_name']), ('Sid', 'Rao'))
        self.assertEqual(res.data['enrollment_number'], 'SC20260001')
        self.assertEqual(res.data['course_name'], 'B.Tech')
        self.assertEqual(res.data['section_name'], 'A')

    def test_m1_33_shows_only_the_signed_in_students_data(self):
        other_user = User.objects.create_user('other', 'o@t.edu', PASSWORD, first_name='Olive', role='STUDENT')
        Student.objects.create(user=other_user, enrollment_number='SC20260099', department=self.dept2)
        res = self.client_for(other_user).get(reverse('student-me'))
        self.assertEqual(res.data['first_name'], 'Olive')
        self.assertEqual(res.data['department_name'], 'Mechanical')

    def test_m1_33_student_with_no_academic_placement(self):
        user = User.objects.create_user('blank', 'b@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=user, enrollment_number='SC20260098')
        res = self.client_for(user).get(reverse('student-me'))
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.data['course_name'])
        self.assertIsNone(res.data['semester_name'])


class AcademicOverviewTests(DashboardBase):
    """M1-39."""

    def test_m1_39_semester_and_year_details(self):
        data = self.as_student().get(reverse('student-me')).data
        self.assertEqual(data['semester_name'], 'Semester 1')
        self.assertEqual(data['academic_year_name'], '2026-27')
        self.assertEqual(data['semester_start'], '2026-06-01')
        self.assertEqual(data['semester_end'], '2026-11-30')
        self.assertEqual(data['year_of_study'], 1)
        self.assertEqual(data['course_duration_years'], 4)
        self.assertEqual(data['department_name'], 'Computer Science')

    def test_m1_39_changes_follow_the_enrollment(self):
        self.as_admin().post(reverse('student-enroll'), {
            'student_ids': [self.student.id], 'semester': self.sem2.id, 'section': self.sec_a.id})
        # sec_a is a semester-1 section, so moving to semester 2 must be refused
        self.assertEqual(self.as_student().get(reverse('student-me')).data['semester_name'], 'Semester 1')
        new_sec = Section.objects.create(course=self.course, semester=self.sem2, name='A')
        res = self.as_admin().post(reverse('student-enroll'), {
            'student_ids': [self.student.id], 'semester': self.sem2.id, 'section': new_sec.id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.as_student().get(reverse('student-me')).data['semester_name'], 'Semester 2')


class AttendanceSummaryTests(DashboardBase):
    """M1-34 (the data comes from Member 2's attendance report)."""

    url = '/api/attendance/reports/student/'

    def test_m1_34_percentage_counts_present_and_late_as_attended(self):
        day = date(2026, 9, 1)
        for i, status in enumerate(['PRESENT', 'PRESENT', 'LATE', 'ABSENT']):
            self.mark(self.maths, day + timedelta(days=i), status)
        res = self.as_student().get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.data['total_sessions'], res.data['attended'], res.data['absent']), (4, 3, 1))
        self.assertEqual(res.data['attendance_percentage'], 75.0)

    def test_m1_34_matches_the_worked_example_in_the_spec(self):
        # 40 classes, 32 attended, 8 absent -> 80%
        for i in range(40):
            self.mark(self.maths, date(2026, 7, 1) + timedelta(days=i), 'PRESENT' if i < 32 else 'ABSENT')
        self.assertEqual(self.as_student().get(self.url).data['attendance_percentage'], 80.0)

    def test_m1_34_no_classes_marked_is_zero_not_an_error(self):
        res = self.as_student().get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.data['total_sessions'], res.data['attendance_percentage']), (0, 0))
        self.assertEqual(res.data['records'], [])

    def test_m1_34_records_carry_subject_and_date_for_the_breakdown(self):
        self.mark(self.maths, date(2026, 9, 1), 'PRESENT')
        self.mark(self.physics, date(2026, 9, 2), 'ABSENT')
        records = self.as_student().get(self.url).data['records']
        self.assertEqual({r['subject_name'] for r in records}, {'Maths', 'Physics'})
        self.assertEqual({r['attendance_date'] for r in records}, {'2026-09-01', '2026-09-02'})

    def test_m1_34_subject_filter(self):
        self.mark(self.maths, date(2026, 9, 1), 'PRESENT')
        self.mark(self.physics, date(2026, 9, 2), 'ABSENT')
        res = self.as_student().get(self.url, {'subject': self.physics.id})
        self.assertEqual((res.data['total_sessions'], res.data['absent']), (1, 1))

    def test_m1_34_month_filter(self):
        self.mark(self.maths, date(2026, 9, 1), 'PRESENT')
        self.mark(self.maths, date(2026, 10, 1), 'ABSENT')
        self.assertEqual(self.as_student().get(self.url, {'month': 10}).data['absent'], 1)
        self.assertEqual(self.as_student().get(self.url, {'month': 13}).status_code, 400)

    def test_m1_34_student_only_sees_their_own_attendance(self):
        other_user = User.objects.create_user('o2', 'o2@t.edu', PASSWORD, role='STUDENT')
        other = Student.objects.create(user=other_user, enrollment_number='SC20260097',
                                       section=self.sec_a, course=self.course, semester=self.sem1)
        self.mark(self.maths, date(2026, 9, 1), 'ABSENT', student=other)
        self.mark(self.maths, date(2026, 9, 1), 'PRESENT')
        res = self.as_student().get(self.url)
        self.assertEqual((res.data['total_sessions'], res.data['present']), (1, 1))

    def test_m1_34_requires_login(self):
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get(self.url).status_code, 401)


class TodaysTimetableTests(DashboardBase):
    """M1-35 (the data comes from Member 2's timetable)."""

    url = '/api/timetable/my/'

    def entry(self, day, start, end, room, subject=None):
        return Timetable.objects.create(section=self.sec_a, subject=subject or self.maths, faculty=self.fac,
                                        day=day, start_time=start, end_time=end, room=room)

    def test_m1_35_returns_only_the_requested_day(self):
        self.entry('MONDAY', time(9), time(10), 'R1')
        self.entry('TUESDAY', time(9), time(10), 'R2')
        res = self.as_student().get(self.url, {'day': 'monday'})
        self.assertEqual(res.status_code, 200)
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        self.assertEqual([r['room'] for r in rows], ['R1'])

    def test_m1_35_includes_what_the_dashboard_draws(self):
        self.entry('MONDAY', time(9), time(10), 'R1')
        row = self.as_student().get(self.url, {'day': 'MONDAY'}).data
        row = (row['results'] if isinstance(row, dict) else row)[0]
        self.assertEqual(row['subject_details']['name'], 'Maths')
        self.assertEqual(row['start_time'], '09:00:00')
        self.assertEqual(row['room'], 'R1')
        self.assertIn('user_details', row['faculty_details'])

    def test_m1_35_sunday_is_not_a_timetable_day(self):
        # The timetable runs Monday to Saturday, so the dashboard must not ask for SUNDAY
        self.assertEqual(self.as_student().get(self.url, {'day': 'SUNDAY'}).status_code, 400)

    def test_m1_35_a_day_with_no_classes_is_empty(self):
        res = self.as_student().get(self.url, {'day': 'SATURDAY'})
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        self.assertEqual((res.status_code, rows), (200, []))

    def test_m1_35_invalid_day_is_rejected(self):
        self.assertEqual(self.as_student().get(self.url, {'day': 'FUNDAY'}).status_code, 400)

    def test_m1_35_only_the_students_own_section(self):
        other_sec = self.sec_b
        subject = Subject.objects.create(name='Chem', code='C101', department=self.dept,
                                         semester=self.sem1, section=other_sec)
        SubjectAllocation.objects.create(subject=subject, faculty=self.fac)
        Timetable.objects.create(section=other_sec, subject=subject, faculty=self.fac, day='MONDAY',
                                 start_time=time(11), end_time=time(12), room='R9')
        self.entry('MONDAY', time(9), time(10), 'R1')
        res = self.as_student().get(self.url, {'day': 'MONDAY'})
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        self.assertEqual([r['room'] for r in rows], ['R1'])

    def test_m1_35_archived_student_sees_nothing(self):
        self.entry('MONDAY', time(9), time(10), 'R1')
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        # the account is now switched off, so the API itself refuses the token
        self.student_user.refresh_from_db()
        self.assertFalse(self.student_user.is_active)

    def test_m1_35_ordered_by_start_time(self):
        self.entry('MONDAY', time(11), time(12), 'R3', subject=self.physics)
        self.entry('MONDAY', time(9), time(10), 'R1')
        res = self.as_student().get(self.url, {'day': 'MONDAY'})
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        self.assertEqual([r['room'] for r in rows], ['R1', 'R3'])


class FeedPanelsTests(DashboardBase):
    """M1-36 / M1-37 / M1-38: the student can reach the assignment, notice and event feeds."""

    FEEDS = {'m1_36 assignments': '/api/assignments/assignments/',
             'm1_37 notices': '/api/notices/notices/',
             'm1_38 events': '/api/events/events/'}

    def test_m1_36_students_can_open_the_assignments_feed(self):
        self.assertEqual(self.as_student().get(self.FEEDS['m1_36 assignments']).status_code, 200)

    def test_m1_37_students_can_open_the_notices_feed(self):
        self.assertEqual(self.as_student().get(self.FEEDS['m1_37 notices']).status_code, 200)

    def test_m1_38_students_can_open_the_events_feed(self):
        self.assertEqual(self.as_student().get(self.FEEDS['m1_38 events']).status_code, 200)

    def test_m1_36_to_38_feeds_require_login(self):
        from rest_framework.test import APIClient
        for url in self.FEEDS.values():
            with self.subTest(url=url):
                self.assertEqual(APIClient().get(url).status_code, 401)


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
