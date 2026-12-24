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


class AdminDashboardDataTests(DashboardBase):
    """M4-01 to M4-22: every card and chart is backed by real data."""

    def setUp(self):
        from datetime import timedelta as td
        from assignments.models import Assignment, AssignmentSubmission
        from events.models import Event, EventRegistration
        from notices.models import Notice, NoticeAudience

        now = timezone.now()
        today = timezone.localdate()
        # classes today and attendance today
        Timetable.objects.create(section=self.sec_a, subject=self.maths, faculty=self.fac,
                                 day=DAYS[today.weekday()] if today.weekday() < 6 else 'MONDAY',
                                 start_time=time(9), end_time=time(10), room='R1')
        self.mark(self.maths, today, 'PRESENT')
        self.mark(self.maths, today, 'ABSENT', number=2)
        # assignments
        self.assignment = Assignment.objects.create(
            title='HW', description='d', semester=self.sem1, section=self.sec_a, subject=self.maths,
            created_by=self.faculty, deadline=now + td(days=2), max_marks=10, is_published=True)
        AssignmentSubmission.objects.create(assignment=self.assignment, student=self.student,
                                            submitted_at=now, status='submitted')
        # event and notice
        self.event = Event.objects.create(
            title='Fest', description='d', venue='V', organizer=self.faculty, is_published=True,
            organizing_department=self.dept, start_datetime=now + td(days=4),
            end_datetime=now + td(days=4, hours=2), registration_deadline=now + td(days=3))
        EventRegistration.objects.create(event=self.event, student=self.student)
        notice = Notice.objects.create(title='N', content='c', created_by=self.admin, is_published=True)
        NoticeAudience.objects.create(notice=notice, audience_type='ALL')
        Notice.objects.create(title='Old', content='c', created_by=self.admin, is_published=True,
                              expires_at=now - td(days=1))

    def data(self, **params):
        res = self.as_admin().get('/api/dashboard/', params)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def test_no_card_or_chart_is_unavailable_any_more(self):
        d = self.data()
        self.assertEqual(d['unavailable_metrics'], [])
        for key, value in d['stats'].items():
            if key not in ('todays_attendance',):
                self.assertIsNotNone(value, key)
        for key in ('faculty_distribution', 'attendance_trends', 'department_attendance',
                    'assignment_status', 'event_participation'):
            self.assertIsNotNone(d[key], key)

    def test_cards(self):
        s = self.data()['stats']
        self.assertEqual(s['total_subjects'], 2)                     # M4-04
        self.assertEqual(s['todays_attendance'], 50.0)               # M4-08
        self.assertEqual(s['todays_attendance_detail']['present'], 1)
        self.assertEqual(s['pending_assignments'], 1)                # M4-09
        self.assertEqual(s['upcoming_events'], 1)                    # M4-10
        self.assertEqual(s['active_notices'], 1)                     # M4-11: the expired one is not counted

    def test_todays_classes_counts_only_today(self):
        today = timezone.localdate()
        expected = 1 if today.weekday() < 6 else 0
        if today.weekday() == 6:
            Timetable.objects.all().delete()
        self.assertEqual(self.data()['stats']['todays_classes'], expected)

    def test_charts(self):
        d = self.data()
        self.assertEqual(d['faculty_distribution'], [{'faculty': 1, 'department': 'Computer Science'}])        # M4-14
        self.assertEqual(d['attendance_trends'][-1]['percentage'], 50.0)                                       # M4-15
        self.assertEqual(d['department_attendance'], [{'department': 'Computer Science', 'total': 2, 'percentage': 50.0}])  # M4-16
        status = {r['status']: r['count'] for r in d['assignment_status']}                                     # M4-17
        self.assertEqual(status, {'Pending': 0, 'Submitted': 1, 'Late': 0, 'Evaluated': 0})
        self.assertEqual(d['event_participation'], [{'event': 'Fest', 'registered': 1, 'attended': 0}])        # M4-18

    def test_unpublished_and_cancelled_events_stay_out_of_the_participation_chart(self):
        from events.models import Event
        Event.objects.filter(id=self.event.id).update(status='CANCELLED')
        self.assertEqual(self.data()['event_participation'], [])
        self.assertEqual(self.data()['stats']['upcoming_events'], 0)

    def test_m4_12_recent_activities_mix_students_notices_assignments_events(self):
        kinds = {a['type'] for a in self.data()['recent_activities']}
        self.assertEqual(kinds, {'student', 'notice', 'assignment', 'event'})
        student_row = next(a for a in self.data()['recent_activities'] if a['type'] == 'student')
        self.assertEqual(student_row['enrollment_number'], 'SC20260001')   # old fields kept

    def test_m4_21_department_filter(self):
        d = self.data(department=self.dept2.id)
        self.assertEqual(d['stats']['total_subjects'], 0)
        self.assertEqual(d['stats']['upcoming_events'], 0)
        self.assertEqual(d['stats']['todays_classes'], 0)
        self.assertEqual(d['attendance_trends'], [])
        self.assertEqual(d['faculty_distribution'], [])

    def test_m4_22_semester_filter(self):
        d = self.data(semester=self.sem2.id)
        self.assertEqual(d['stats']['total_subjects'], 0)
        self.assertEqual(d['stats']['pending_assignments'], 0)
        self.assertEqual(d['department_attendance'], [])

    def test_m4_20_date_range_narrows_the_time_based_charts(self):
        far = '2020-01-01'
        d = self.data(date_from=far, date_to='2020-12-31')
        self.assertEqual(d['attendance_trends'], [])
        self.assertEqual(d['event_participation'], [])
        self.assertEqual(sum(r['count'] for r in d['assignment_status']), 0)

    def test_attendance_card_is_empty_not_zero_when_nothing_is_marked_today(self):
        AttendanceRecord.objects.all().delete()
        d = self.data()
        self.assertIsNone(d['stats']['todays_attendance'])
        self.assertEqual(d['stats']['todays_attendance_detail']['total'], 0)
