"""
Member 4: attendance (M4-37..44), assignment (M4-45..51) and event (M4-52..57)
reports, plus the shared CSV/PDF export (M4-58/59) and access control (M4-64).

Run: python manage.py test reports --settings=config.test_settings
"""
import csv
from datetime import date, timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from assignments.models import Assignment, AssignmentSubmission
from attendance.models import AttendanceRecord, AttendanceSession
from events.models import Event, EventRegistration
from students.models import Student

ATT = '/api/reports/attendance/'
ASG = '/api/reports/assignments/'
EVT = '/api/reports/events/'


class ReportBase(FacultyOpsBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # a second student, in the other department, with a poor record
        cls.user2 = User.objects.create_user('weak', 'w@t.edu', PASSWORD, first_name='Wes', last_name='Poor', role='STUDENT')
        cls.student2 = Student.objects.create(
            user=cls.user2, enrollment_number='SC2', department=cls.dept2, course=cls.course2,
            semester=cls.sem1, section=cls.sec_dip, year_of_study=1)

    def mark(self, subject, when, status, student=None, number=1, section=None):
        session, _ = AttendanceSession.objects.get_or_create(
            subject=subject, section=section or self.sec_a, attendance_date=when, session_number=number,
            defaults={'faculty': self.fac})
        return AttendanceRecord.objects.create(session=session, student=student or self.student, status=status)

    def csv_rows(self, response):
        return list(csv.reader(response.content.decode('utf-8-sig').splitlines()))


class AccessControlTests(ReportBase):
    URLS = [ATT, ATT + 'export/', ASG, ASG + 'export/', EVT, EVT + 'export/']

    def test_admin_only_everywhere(self):
        for url in self.URLS:
            with self.subTest(url=url):
                self.assertEqual(self.as_admin().get(url).status_code, 200)
                self.assertEqual(self.as_faculty().get(url).status_code, 403)
                self.assertEqual(self.as_student().get(url).status_code, 403)
                self.assertEqual(APIClient().get(url).status_code, 401)

    def test_unknown_export_format_is_rejected(self):
        for url in (ATT, ASG, EVT):
            self.assertEqual(self.as_admin().get(url + 'export/', {'export_format': 'xls'}).status_code, 400, url)


class AttendanceReportTests(ReportBase):
    def setUp(self):
        # student: 3 of 4 attended (75%); student2: 1 of 4 (25%)
        for i, status in enumerate(['PRESENT', 'LATE', 'PRESENT', 'ABSENT']):
            self.mark(self.maths, date(2026, 9, 1) + timedelta(days=i), status)
        for i, status in enumerate(['PRESENT', 'ABSENT', 'ABSENT', 'ABSENT']):
            self.mark(self.physics, date(2026, 10, 1) + timedelta(days=i), status, student=self.student2, section=self.sec_dip)

    def get(self, **params):
        res = self.as_admin().get(ATT, params)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def test_m4_37_overall_numbers(self):
        o = self.get()['overall']
        self.assertEqual((o['total_records'], o['present'], o['late'], o['absent']), (8, 3, 1, 4))
        self.assertEqual((o['attended'], o['attendance_percentage']), (4, 50.0))

    def test_m4_40_department_wise(self):
        rows = {r['department']: r for r in self.get()['departments']}
        self.assertEqual(rows['Computer Science']['percentage'], 75.0)
        self.assertEqual(rows['Mechanical']['percentage'], 25.0)

    def test_m4_39_subject_wise(self):
        rows = {r['code']: r for r in self.get()['subjects']}
        self.assertEqual((rows['M101']['total'], rows['M101']['percentage']), (4, 75.0))
        self.assertEqual(rows['P101']['percentage'], 25.0)

    def test_m4_41_monthly(self):
        rows = {r['month']: r for r in self.get()['months']}
        self.assertEqual(rows['2026-09']['percentage'], 75.0)
        self.assertEqual(rows['2026-10']['percentage'], 25.0)

    def test_m4_38_per_student(self):
        rows = self.get()['students']['results']
        self.assertEqual([r['enrollment_number'] for r in rows], ['SC2', 'SC20260001'])  # weakest first
        self.assertEqual(rows[0]['absent'], 3)

    def test_m4_42_low_attendance_uses_the_threshold(self):
        data = self.get(low='true')
        self.assertEqual([r['enrollment_number'] for r in data['students']['results']], ['SC2'])
        self.assertEqual(data['low_attendance_count'], 1)
        # 75% is not below a 75% threshold, but is below 80%
        data = self.get(low='true', threshold=80)
        self.assertEqual(data['low_attendance_count'], 2)

    def test_m4_43_date_range_filter(self):
        o = self.get(date_from='2026-10-01')['overall']
        self.assertEqual(o['total_records'], 4)
        o = self.get(date_to='2026-09-30')['overall']
        self.assertEqual(o['total_records'], 4)

    def test_filters_by_department_subject_section_and_search(self):
        self.assertEqual(self.get(department=self.dept2.id)['overall']['total_records'], 4)
        self.assertEqual(self.get(subject=self.maths.id)['overall']['total_records'], 4)
        self.assertEqual(self.get(section=self.sec_dip.id)['overall']['total_records'], 4)
        self.assertEqual(self.get(search='Poor')['overall']['total_records'], 4)

    def test_bad_filters_are_400(self):
        for params in ({'department': 'x'}, {'department': 9999}, {'date_from': 'nope'}, {'threshold': 'abc'},
                       {'threshold': 150}, {'date_from': '2026-12-01', 'date_to': '2026-01-01'}):
            self.assertEqual(self.as_admin().get(ATT, params).status_code, 400, params)

    def test_empty_report_is_zeroes_not_an_error(self):
        AttendanceRecord.objects.all().delete()
        data = self.get()
        self.assertEqual(data['overall']['total_records'], 0)
        self.assertEqual(data['overall']['attendance_percentage'], 0)
        self.assertEqual(data['students']['results'], [])

    def test_students_are_paginated(self):
        data = self.get(page_size=1, page=2)
        self.assertEqual((data['students']['count'], len(data['students']['results'])), (2, 1))

    def test_m4_44_csv_and_pdf_exports(self):
        res = self.as_admin().get(ATT + 'export/', {'report': 'low'})
        rows = self.csv_rows(res)
        self.assertEqual(rows[0][0], 'Student ID')
        self.assertEqual([r[0] for r in rows[1:]], ['SC2'])
        for which in ('students', 'departments', 'subjects', 'months'):
            self.assertEqual(self.as_admin().get(ATT + 'export/', {'report': which}).status_code, 200, which)
        pdf = self.as_admin().get(ATT + 'export/', {'export_format': 'pdf'})
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF') and pdf.content.rstrip().endswith(b'%%EOF'))
        self.assertEqual(self.as_admin().get(ATT + 'export/', {'report': 'nope'}).status_code, 400)


class AssignmentReportTests(ReportBase):
    def setUp(self):
        self.a1 = Assignment.objects.create(
            title='HW1', description='d', semester=self.sem1, section=self.sec_a, subject=self.maths,
            subject_name='Maths', created_by=self.faculty, deadline=timezone.now() + timedelta(days=2),
            max_marks=10, is_published=True)
        self.a2 = Assignment.objects.create(
            title='HW2', description='d', semester=self.sem1, section=self.sec_a, subject=self.physics,
            subject_name='Physics', created_by=self.faculty2, deadline=timezone.now() + timedelta(days=2),
            max_marks=10, is_published=True)
        Assignment.objects.create(
            title='Draft', description='d', semester=self.sem1, section=self.sec_a, created_by=self.faculty,
            deadline=timezone.now() + timedelta(days=2), max_marks=10, is_published=False)

    def hand_in(self, assignment, late=False, graded=False):
        sub = AssignmentSubmission.objects.create(
            assignment=assignment, student=self.student, submitted_at=timezone.now(), status='submitted')
        if late:
            Assignment.objects.filter(id=assignment.id).update(deadline=timezone.now() - timedelta(hours=5))
        if graded:
            AssignmentSubmission.objects.filter(id=sub.id).update(status='evaluated', marks_obtained=8)
        return sub

    def get(self, **params):
        res = self.as_admin().get(ASG, params)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def test_m4_45_overview_and_published_only(self):
        data = self.get()
        self.assertEqual(data['overview']['assignments'], 2)  # the draft is left out
        self.assertEqual(data['overview']['expected_submissions'], 2)  # one student in section A x two assignments
        self.assertEqual(self.get(published='all')['overview']['assignments'], 3)

    def test_m4_46_submitted_and_pending(self):
        self.hand_in(self.a1)
        rows = {r['title']: r for r in self.get()['assignments']['results']}
        self.assertEqual((rows['HW1']['submitted'], rows['HW1']['pending']), (1, 0))
        self.assertEqual((rows['HW2']['submitted'], rows['HW2']['pending']), (0, 1))

    def test_m4_47_late_submissions_are_listed(self):
        self.hand_in(self.a1, late=True)
        data = self.get()
        self.assertEqual(data['overview']['late'], 1)
        self.assertEqual(len(data['late_submissions']), 1)
        self.assertEqual(data['late_submissions'][0]['assignment'], 'HW1')
        self.assertGreater(data['late_submissions'][0]['hours_late'], 0)

    def test_m4_48_evaluated_and_awaiting(self):
        self.hand_in(self.a1, graded=True)
        self.hand_in(self.a2)
        o = self.get()['overview']
        self.assertEqual((o['evaluated'], o['awaiting_evaluation']), (1, 1))
        row = next(r for r in self.get()['assignments']['results'] if r['title'] == 'HW1')
        self.assertEqual(row['average_marks'], 8.0)

    def test_m4_49_subject_filter(self):
        rows = self.get(subject=self.physics.id)['assignments']['results']
        self.assertEqual([r['title'] for r in rows], ['HW2'])

    def test_m4_50_faculty_filter(self):
        rows = self.get(faculty=self.faculty.id)['assignments']['results']
        self.assertEqual([r['title'] for r in rows], ['HW1'])
        self.assertEqual(self.as_admin().get(ASG, {'faculty': 'abc'}).status_code, 400)

    def test_department_semester_section_and_search_filters(self):
        self.assertEqual(self.get(department=self.dept2.id)['overview']['assignments'], 0)
        self.assertEqual(self.get(department=self.dept.id)['overview']['assignments'], 2)
        self.assertEqual(self.get(semester=self.sem2.id)['overview']['assignments'], 0)
        self.assertEqual(self.get(section=self.sec_b.id)['overview']['assignments'], 0)
        self.assertEqual(self.get(search='HW2')['overview']['assignments'], 1)

    def test_m4_51_exports(self):
        self.hand_in(self.a1, late=True)
        rows = self.csv_rows(self.as_admin().get(ASG + 'export/'))
        self.assertEqual(rows[0][0], 'Title')
        self.assertEqual({r[0] for r in rows[1:]}, {'HW1', 'HW2'})
        late = self.csv_rows(self.as_admin().get(ASG + 'export/', {'report': 'late'}))
        self.assertEqual(len(late), 2)
        pdf = self.as_admin().get(ASG + 'export/', {'export_format': 'pdf'})
        self.assertTrue(pdf.content.startswith(b'%PDF'))


class EventReportTests(ReportBase):
    def setUp(self):
        now = timezone.now()
        self.e1 = Event.objects.create(
            title='Hackathon', description='d', venue='Lab', organizer=self.faculty, is_published=True,
            organizing_department=self.dept, start_datetime=now + timedelta(days=3),
            end_datetime=now + timedelta(days=3, hours=4), registration_deadline=now + timedelta(days=2),
            max_participants=4)
        self.e2 = Event.objects.create(
            title='Old talk', description='d', venue='Hall', organizer=self.faculty2, is_published=True,
            organizing_department=self.dept2, start_datetime=now - timedelta(days=5),
            end_datetime=now - timedelta(days=5) + timedelta(hours=2), registration_deadline=now - timedelta(days=6))
        EventRegistration.objects.create(event=self.e1, student=self.student)
        EventRegistration.objects.create(event=self.e1, student=self.student2, status='CANCELLED')
        EventRegistration.objects.create(event=self.e2, student=self.student, status='ATTENDED', is_attended=True)

    def get(self, **params):
        res = self.as_admin().get(EVT, params)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def test_m4_52_overview(self):
        o = self.get()['overview']
        self.assertEqual(o['events'], 2)
        self.assertEqual(o['by_status']['UPCOMING'], 1)
        self.assertEqual(o['by_status']['COMPLETED'], 1)
        self.assertEqual((o['registrations'], o['cancellations'], o['attended']), (2, 1, 1))

    def test_m4_53_registration_counts_per_event(self):
        rows = {r['title']: r for r in self.get()['events']['results']}
        self.assertEqual((rows['Hackathon']['registered'], rows['Hackathon']['cancelled']), (1, 1))
        self.assertEqual(rows['Hackathon']['fill_percentage'], 25.0)
        self.assertIsNone(rows['Old talk']['fill_percentage'])

    def test_m4_54_55_participants_for_one_event(self):
        data = self.get(event=self.e1.id)
        self.assertEqual([p['enrollment_number'] for p in data['participants']], ['SC20260001'])  # cancelled left out
        with_cancelled = self.get(event=self.e1.id, include_cancelled='true')
        self.assertEqual(len(with_cancelled['participants']), 2)
        self.assertNotIn('participants', self.get())

    def test_m4_56_participation_trend(self):
        self.assertTrue(self.get()['participation_trend'])

    def test_filters(self):
        self.assertEqual(self.get(status='completed')['overview']['events'], 1)
        self.assertEqual(self.get(department=self.dept2.id)['overview']['events'], 1)
        self.assertEqual(self.get(search='Hack')['overview']['events'], 1)
        self.assertEqual(self.get(date_from=(date.today() - timedelta(days=1)).isoformat())['overview']['events'], 1)
        for params in ({'status': 'soon'}, {'event': 9999}, {'department': 'x'}):
            self.assertEqual(self.as_admin().get(EVT, params).status_code, 400, params)

    def test_m4_57_exports(self):
        rows = self.csv_rows(self.as_admin().get(EVT + 'export/'))
        self.assertEqual({r[0] for r in rows[1:]}, {'Hackathon', 'Old talk'})
        people = self.csv_rows(self.as_admin().get(EVT + 'export/', {'report': 'participants', 'event': self.e1.id}))
        self.assertEqual(len(people), 2)
        self.assertTrue(self.as_admin().get(EVT + 'export/', {'export_format': 'pdf'}).content.startswith(b'%PDF'))


class ExportFormatTests(ReportBase):
    def test_existing_reports_now_export_pdf_too(self):
        for url in ('/api/reports/students/export/', '/api/reports/faculty/export/'):
            res = self.as_admin().get(url, {'export_format': 'pdf'})
            self.assertEqual(res['Content-Type'], 'application/pdf', url)
            self.assertTrue(res.content.startswith(b'%PDF'), url)
            self.assertIn('csv', self.as_admin().get(url)['Content-Type'], url)

    def test_pdf_paginates_long_tables_and_survives_odd_characters(self):
        from reports.exporting import build_pdf
        rows = [[f'Name (with) \\ brackets {i}', 'Zoë – café', i] for i in range(120)]
        data = build_pdf('Long table', ['Name', 'Note', 'N'], rows)
        self.assertTrue(data.startswith(b'%PDF-1.4'))
        self.assertGreater(data.count(b'/Type /Page '), 2)  # needed more than one page
        self.assertTrue(data.rstrip().endswith(b'%%EOF'))

    def test_empty_pdf_still_valid(self):
        from reports.exporting import build_pdf
        self.assertIn(b'No records.', build_pdf('Empty', ['A', 'B'], []))

    def test_csv_blocks_formula_injection(self):
        user = User.objects.create_user('evil', 'e@t.edu', PASSWORD, first_name='=CMD()', role='FACULTY')
        rows = self.csv_rows(self.as_admin().get('/api/reports/faculty/export/', {'search': 'evil'}))
        self.assertTrue(any("'=CMD()" in cell for cell in rows[1]), user)


class FacultyReportDetailTests(ReportBase):
    def test_m4_33_34_subjects_and_workload(self):
        from timetable.models import Timetable
        from datetime import time
        Timetable.objects.create(section=self.sec_a, subject=self.maths, faculty=self.fac, day='MONDAY',
                                 start_time=time(9), end_time=time(10, 30), room='R1')
        res = self.as_admin().get('/api/reports/faculty/', {'search': 'fac1'})
        row = res.data['results'][0]
        self.assertEqual(row['employee_id'], 'F1')
        self.assertEqual(row['department_name'], 'Computer Science')
        self.assertEqual(row['designation'], 'Professor')
        self.assertEqual(row['subject_count'], 2)
        self.assertIn('M101 Maths', row['subjects'])
        self.assertEqual((row['classes_per_week'], row['hours_per_week']), (1, 1.5))

    def test_m4_32_department_filter_uses_the_faculty_members_department(self):
        ids = lambda dept: {r['username'] for r in self.as_admin().get('/api/reports/faculty/', {'department': dept}).data['results']}
        self.assertEqual(ids(self.dept.id), {'fac1'})
        self.assertEqual(ids(self.dept2.id), {'fac2'})

    def test_designation_filter(self):
        res = self.as_admin().get('/api/reports/faculty/', {'designation': 'lecturer'})
        self.assertEqual([r['username'] for r in res.data['results']], ['fac2'])
