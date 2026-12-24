"""
Member 2, Module 3: Attendance Management (M2-20 to M2-39).

(The "who takes the class" defaults for admins are in tests.py next to this file.)

Run: python manage.py test attendance --settings=config.test_settings
"""
import warnings
from datetime import date

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from attendance.models import AttendanceCorrection, AttendanceRecord, AttendanceSession
from students.models import Student

SESSIONS = '/api/attendance/sessions/'
RECORDS = '/api/attendance/records/'
BULK = '/api/attendance/records/bulk/'
CORRECTIONS = '/api/attendance/corrections/'
STUDENT_REPORT = '/api/attendance/reports/student/'
SUBJECT_REPORT = '/api/attendance/reports/subject/'
MONTHLY_REPORT = '/api/attendance/reports/monthly/'


def rows(res):
    return res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data


class AttendanceBase(FacultyOpsBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Two more students in section A (the base class already has `student`, SC20260001)
        cls.students = [cls.student]
        for n in (2, 3):
            user = User.objects.create_user(f'att{n}', f'att{n}@t.edu', PASSWORD,
                                            first_name=f'Att{n}', last_name='Student', role='STUDENT')
            cls.students.append(Student.objects.create(
                user=user, enrollment_number=f'SC2026000{n}', department=cls.dept, course=cls.course,
                semester=cls.sem1, section=cls.sec_a, year_of_study=1))

    def session(self, subject=None, when=date(2026, 9, 1), number=1, faculty=None, section=None):
        return AttendanceSession.objects.create(
            subject=subject or self.maths, section=section or self.sec_a,
            faculty=faculty or self.fac, attendance_date=when, session_number=number)

    def mark(self, session, statuses, students=None):
        """statuses is a list matching `students` (default: the three section A students)."""
        out = []
        for st, status in zip(students or self.students, statuses):
            out.append(AttendanceRecord.objects.create(session=session, student=st, status=status))
        return out

    def new_session_payload(self, **extra):
        return {'subject': self.maths.id, 'section': self.sec_a.id, 'faculty': self.fac.id,
                'attendance_date': '2026-11-20', 'session_number': 1, **extra}


class SessionTests(AttendanceBase):
    """M2-20 Create Session, M2-21 Select Class, M2-22 Select Subject, M2-38 Duplicates."""

    def post(self, client=None, **extra):
        return (client or self.as_admin()).post(SESSIONS, self.new_session_payload(**extra))

    def test_m2_20_admin_creates_a_session(self):
        res = self.post()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['subject_details']['name'], 'Maths')
        self.assertEqual(res.data['section_details']['name'], 'A')

    def test_m2_20_faculty_creates_a_session_for_themselves(self):
        self.assertEqual(self.post(client=self.as_faculty()).status_code, 201)

    def test_m2_20_faculty_cannot_create_a_session_for_a_colleague(self):
        from subjects.models import SubjectAllocation
        SubjectAllocation.objects.create(subject=self.maths, faculty=self.fac2)  # so only the permission rule applies
        self.assertEqual(self.post(client=self.as_faculty(), faculty=self.fac2.id).status_code, 403)

    def test_m2_20_students_and_anonymous_cannot_create(self):
        self.assertEqual(self.post(client=self.as_student()).status_code, 403)
        self.assertEqual(self.post(client=APIClient()).status_code, 401)

    def test_m2_20_required_fields(self):
        for missing in ('subject', 'section', 'attendance_date'):
            data = self.new_session_payload()
            del data[missing]
            self.assertEqual(self.as_admin().post(SESSIONS, data).status_code, 400, missing)

    def test_m2_20_session_number_defaults_to_1_and_must_be_positive(self):
        data = self.new_session_payload()
        del data['session_number']
        self.assertEqual(self.as_admin().post(SESSIONS, data).data['session_number'], 1)
        self.assertEqual(self.post(session_number=0, attendance_date='2026-11-21').status_code, 400)

    def test_m2_20_bad_date_is_rejected(self):
        self.assertEqual(self.post(attendance_date='31-02-2026').status_code, 400)

    def test_m2_20_subject_must_belong_to_the_section(self):
        self.assertEqual(self.post(section=self.sec_b.id).status_code, 400)

    def test_m2_20_faculty_must_be_allocated_to_the_subject(self):
        self.assertEqual(self.post(faculty=self.fac2.id).status_code, 400)

    def test_m2_20_edit_a_session(self):
        s = self.session()
        res = self.as_admin().patch(f'{SESSIONS}{s.id}/', {'session_number': 2})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['session_number'], 2)

    def test_m2_20_faculty_cannot_hand_a_session_to_someone_else(self):
        s = self.session()
        self.assertEqual(self.as_faculty().patch(f'{SESSIONS}{s.id}/', {'faculty': self.fac2.id}).status_code, 400)

    def test_m2_21_m2_22_sessions_filter_by_section_subject_and_date(self):
        a = self.session(self.maths, date(2026, 9, 1))
        self.session(self.physics, date(2026, 9, 2))
        client = self.as_admin()
        self.assertEqual([s['id'] for s in rows(client.get(SESSIONS, {'subject': self.maths.id}))], [a.id])
        self.assertEqual(len(rows(client.get(SESSIONS, {'section': self.sec_a.id}))), 2)
        self.assertEqual(len(rows(client.get(SESSIONS, {'section': self.sec_b.id}))), 0)
        self.assertEqual([s['id'] for s in rows(client.get(SESSIONS, {'date': '2026-09-01'}))], [a.id])

    def test_m2_21_the_class_picker_data_exists(self):
        # Department, semester and section come from the academics and subjects APIs
        for url in ('/api/academics/departments/', '/api/academics/semesters/', '/api/academics/sections/',
                    '/api/subjects/'):
            self.assertEqual(self.as_faculty().get(url).status_code, 200, url)

    def test_m2_22_subject_choices_can_be_narrowed_to_the_class(self):
        res = self.as_faculty().get('/api/subjects/', {'section': self.sec_a.id, 'semester': self.sem1.id})
        self.assertEqual(sorted(s['code'] for s in res.data['results']), ['M101', 'P101'])

    def test_m2_38_a_duplicate_session_is_rejected(self):
        self.assertEqual(self.post().status_code, 201)
        res = self.post()
        self.assertEqual(res.status_code, 400)
        self.assertEqual(AttendanceSession.objects.count(), 1)

    def test_m2_38_a_second_period_the_same_day_is_allowed(self):
        self.post()
        self.assertEqual(self.post(session_number=2).status_code, 201)

    def test_m2_38_another_subject_or_day_is_allowed(self):
        self.post()
        self.assertEqual(self.post(subject=self.physics.id).status_code, 201)
        self.assertEqual(self.post(attendance_date='2026-11-21').status_code, 201)

    def test_m2_38_the_database_enforces_it_too(self):
        from django.db import IntegrityError, transaction
        self.session()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.session()

    def test_faculty_see_only_their_own_sessions(self):
        self.session(faculty=self.fac)
        self.session(self.physics, date(2026, 9, 5), faculty=self.fac)
        self.assertEqual(len(rows(self.as_faculty().get(SESSIONS))), 2)
        self.assertEqual(len(rows(self.as_faculty2().get(SESSIONS))), 0)
        self.assertEqual(len(rows(self.as_admin().get(SESSIONS))), 2)

    def test_sessions_list_has_a_defined_order(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            self.assertEqual(self.as_admin().get(SESSIONS).status_code, 200)


class MarkingTests(AttendanceBase):
    """M2-23 Load Students, M2-24/25/26 Mark, M2-27 Save."""

    def setUp(self):
        self.s = self.session()

    def bulk(self, statuses=('PRESENT', 'ABSENT', 'LATE'), client=None, session=None, students=None):
        students = students or self.students
        body = {'session': (session or self.s).id,
                'records': [{'student': st.id, 'status': status} for st, status in zip(students, statuses)]}
        return (client or self.as_admin()).post(BULK, body)

    def test_m2_23_loads_the_enrolled_students_of_the_section(self):
        res = self.as_admin().get(f'{SESSIONS}{self.s.id}/students/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual([r['enrollment_number'] for r in res.data], ['SC20260001', 'SC20260002', 'SC20260003'])
        self.assertEqual(res.data[0]['name'], 'Sid Rao')
        self.assertTrue(all(r['status'] is None for r in res.data))  # nothing marked yet

    def test_m2_23_other_sections_and_archived_students_are_not_loaded(self):
        Student.objects.filter(pk=self.students[2].pk).update(record_status='ARCHIVED')
        other = User.objects.create_user('b1', 'b1@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=other, enrollment_number='SC20269001', section=self.sec_b,
                               course=self.course, semester=self.sem1)
        res = self.as_admin().get(f'{SESSIONS}{self.s.id}/students/')
        self.assertEqual([r['enrollment_number'] for r in res.data], ['SC20260001', 'SC20260002'])

    def test_m2_23_already_marked_status_is_shown(self):
        self.bulk()
        res = self.as_admin().get(f'{SESSIONS}{self.s.id}/students/')
        self.assertEqual([r['status'] for r in res.data], ['PRESENT', 'ABSENT', 'LATE'])

    def test_m2_23_a_faculty_member_cannot_load_a_colleagues_session(self):
        self.assertEqual(self.as_faculty2().get(f'{SESSIONS}{self.s.id}/students/').status_code, 404)

    def test_m2_23_students_cannot_load_the_class_list(self):
        self.assertEqual(self.as_student().get(f'{SESSIONS}{self.s.id}/students/').status_code, 403)

    def test_m2_23_unknown_session_is_404(self):
        self.assertEqual(self.as_admin().get(f'{SESSIONS}9999/students/').status_code, 404)

    def test_m2_24_m2_25_m2_26_present_absent_and_late_are_saved(self):
        res = self.bulk()
        self.assertEqual(res.status_code, 201, res.data)
        got = dict(AttendanceRecord.objects.filter(session=self.s).values_list('student__enrollment_number', 'status'))
        self.assertEqual(got, {'SC20260001': 'PRESENT', 'SC20260002': 'ABSENT', 'SC20260003': 'LATE'})

    def test_m2_24_faculty_marks_their_own_session(self):
        self.assertEqual(self.bulk(client=self.as_faculty()).status_code, 201)

    def test_m2_24_faculty_cannot_mark_a_colleagues_session(self):
        self.assertEqual(self.bulk(client=self.as_faculty2()).status_code, 404)

    def test_m2_24_students_cannot_mark(self):
        self.assertEqual(self.bulk(client=self.as_student()).status_code, 403)
        self.assertEqual(self.bulk(client=APIClient()).status_code, 401)

    def test_m2_26_an_unmarked_status_defaults_to_absent(self):
        res = self.as_admin().post(BULK, {'session': self.s.id, 'records': [{'student': self.students[0].id}]})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data[0]['status'], 'ABSENT')

    def test_m2_24_an_invalid_status_is_rejected(self):
        self.assertEqual(self.bulk(statuses=('HERE', 'ABSENT', 'LATE')).status_code, 400)

    def test_m2_27_saving_is_all_or_nothing(self):
        self.bulk(statuses=('PRESENT', 'WRONG', 'LATE'))
        self.assertEqual(AttendanceRecord.objects.filter(session=self.s).count(), 0)

    def test_m2_27_a_student_cannot_appear_twice(self):
        body = {'session': self.s.id, 'records': [{'student': self.students[0].id, 'status': 'PRESENT'},
                                                  {'student': self.students[0].id, 'status': 'ABSENT'}]}
        self.assertEqual(self.as_admin().post(BULK, body).status_code, 400)

    def test_m2_27_attendance_cannot_be_saved_twice_for_the_same_session(self):
        self.bulk()
        res = self.bulk()
        self.assertEqual(res.status_code, 400)
        self.assertEqual(AttendanceRecord.objects.filter(session=self.s).count(), 3)

    def test_m2_27_students_from_another_section_are_refused(self):
        other = User.objects.create_user('b2', 'b2@t.edu', PASSWORD, role='STUDENT')
        outsider = Student.objects.create(user=other, enrollment_number='SC20269002', section=self.sec_b,
                                          course=self.course, semester=self.sem1)
        self.assertEqual(self.bulk(statuses=('PRESENT',), students=[outsider]).status_code, 400)

    def test_m2_27_archived_students_are_refused(self):
        Student.objects.filter(pk=self.students[0].pk).update(record_status='ARCHIVED')
        fresh = Student.objects.get(pk=self.students[0].pk)
        self.assertEqual(self.bulk(statuses=('PRESENT',), students=[fresh]).status_code, 400)

    def test_m2_27_bad_requests_are_explained(self):
        client = self.as_admin()
        for body in ({}, {'session': self.s.id}, {'session': self.s.id, 'records': []},
                     {'session': self.s.id, 'records': 'x'}, {'session': self.s.id, 'records': ['x']},
                     {'session': self.s.id, 'records': [{'status': 'PRESENT'}]}):
            with self.subTest(body=body):
                self.assertEqual(client.post(BULK, body).status_code, 400)

    def test_m2_27_unknown_session_is_404(self):
        self.assertEqual(self.as_admin().post(BULK, {'session': 9999, 'records': [{'student': 1}]}).status_code, 404)

    def test_m2_27_a_single_record_can_also_be_saved(self):
        res = self.as_admin().post(RECORDS, {'session': self.s.id, 'student': self.students[0].id, 'status': 'LATE'})
        self.assertEqual(res.status_code, 201)

    def test_m2_27_the_same_student_cannot_be_recorded_twice_in_a_session(self):
        self.as_admin().post(RECORDS, {'session': self.s.id, 'student': self.students[0].id, 'status': 'LATE'})
        res = self.as_admin().post(RECORDS, {'session': self.s.id, 'student': self.students[0].id, 'status': 'PRESENT'})
        self.assertEqual(res.status_code, 400)

    def test_m2_27_faculty_cannot_record_into_a_colleagues_session(self):
        res = self.as_faculty2().post(RECORDS, {'session': self.s.id, 'student': self.students[0].id,
                                                'status': 'PRESENT'})
        self.assertEqual(res.status_code, 403)

    def test_m2_27_remarks_are_stored(self):
        res = self.as_admin().post(RECORDS, {'session': self.s.id, 'student': self.students[0].id,
                                             'status': 'LATE', 'remarks': 'Bus delay'})
        self.assertEqual(res.data['remarks'], 'Bus delay')


class CorrectionTests(AttendanceBase):
    """M2-28 Update Attendance, M2-39 Attendance Correction History."""

    def setUp(self):
        self.s = self.session()
        self.records = self.mark(self.s, ['ABSENT', 'PRESENT', 'LATE'])

    def correct(self, record, status, reason=None, client=None):
        body = {'status': status}
        if reason is not None:
            body['correction_reason'] = reason
        return (client or self.as_admin()).patch(f'{RECORDS}{record.id}/', body)

    def test_m2_28_a_status_can_be_corrected_with_a_reason(self):
        res = self.correct(self.records[0], 'PRESENT', 'Marked by mistake')
        self.assertEqual(res.status_code, 200, res.data)
        self.records[0].refresh_from_db()
        self.assertEqual(self.records[0].status, 'PRESENT')

    def test_m2_28_a_reason_is_required_for_a_change(self):
        self.assertEqual(self.correct(self.records[0], 'PRESENT').status_code, 400)
        self.assertEqual(self.correct(self.records[0], 'PRESENT', '   ').status_code, 400)
        self.records[0].refresh_from_db()
        self.assertEqual(self.records[0].status, 'ABSENT')

    def test_m2_28_saving_the_same_status_needs_no_reason_and_logs_nothing(self):
        self.assertEqual(self.correct(self.records[0], 'ABSENT').status_code, 200)
        self.assertEqual(AttendanceCorrection.objects.count(), 0)

    def test_m2_28_invalid_status_is_rejected(self):
        self.assertEqual(self.correct(self.records[0], 'GONE', 'x').status_code, 400)

    def test_m2_28_the_student_cannot_be_swapped_via_a_correction(self):
        res = self.as_admin().patch(f'{RECORDS}{self.records[0].id}/',
                                    {'student': self.students[1].id, 'status': 'PRESENT', 'correction_reason': 'x'})
        self.assertEqual(res.status_code, 400)  # that student already has a record in this session

    def test_m2_28_faculty_correct_their_own_sessions_only(self):
        self.assertEqual(self.correct(self.records[0], 'PRESENT', 'x', client=self.as_faculty()).status_code, 200)
        self.assertEqual(self.correct(self.records[1], 'ABSENT', 'x', client=self.as_faculty2()).status_code, 404)

    def test_m2_28_students_cannot_correct(self):
        self.assertEqual(self.correct(self.records[0], 'PRESENT', 'x', client=self.as_student()).status_code, 403)

    def test_m2_28_records_cannot_be_deleted(self):
        self.assertEqual(self.as_admin().delete(f'{RECORDS}{self.records[0].id}/').status_code, 405)

    def test_m2_39_every_change_is_logged(self):
        self.correct(self.records[0], 'PRESENT', 'Was in class')
        self.correct(self.records[0], 'LATE', 'Actually arrived late')
        res = self.as_admin().get(CORRECTIONS)
        self.assertEqual(res.status_code, 200)
        self.assertEqual([(c['previous_status'], c['new_status']) for c in rows(res)],
                         [('PRESENT', 'LATE'), ('ABSENT', 'PRESENT')])  # newest first

    def test_m2_39_the_log_records_who_why_and_when(self):
        self.correct(self.records[0], 'PRESENT', 'Was in class')
        entry = rows(self.as_admin().get(CORRECTIONS))[0]
        self.assertEqual(entry['reason'], 'Was in class')
        self.assertEqual(entry['updated_by'], self.admin.id)
        self.assertTrue(entry['corrected_at'])

    def test_m2_39_history_can_be_filtered_to_one_record(self):
        self.correct(self.records[0], 'PRESENT', 'a')
        self.correct(self.records[2], 'ABSENT', 'b')
        res = self.as_admin().get(CORRECTIONS, {'record': self.records[2].id})
        self.assertEqual([c['reason'] for c in rows(res)], ['b'])

    def test_m2_39_faculty_see_only_corrections_in_their_own_sessions(self):
        self.correct(self.records[0], 'PRESENT', 'a')
        self.assertEqual(len(rows(self.as_faculty().get(CORRECTIONS))), 1)
        self.assertEqual(len(rows(self.as_faculty2().get(CORRECTIONS))), 0)

    def test_m2_39_students_cannot_read_the_history(self):
        self.assertEqual(self.as_student().get(CORRECTIONS).status_code, 403)

    def test_m2_39_the_correction_is_stored_with_the_change_atomically(self):
        self.correct(self.records[0], 'PRESENT', 'a')
        c = AttendanceCorrection.objects.get()
        self.assertEqual((c.attendance_record_id, c.previous_status, c.new_status),
                         (self.records[0].id, 'ABSENT', 'PRESENT'))


class ViewSearchFilterTests(AttendanceBase):
    """M2-29 View, M2-35 Search, M2-36 Filter."""

    def setUp(self):
        self.s1 = self.session(self.maths, date(2026, 9, 1))
        self.s2 = self.session(self.physics, date(2026, 10, 1))
        self.mark(self.s1, ['PRESENT', 'ABSENT', 'LATE'])
        self.mark(self.s2, ['PRESENT', 'PRESENT', 'ABSENT'])

    def test_m2_29_records_by_session(self):
        res = self.as_admin().get(RECORDS, {'session': self.s1.id})
        self.assertEqual(len(rows(res)), 3)
        self.assertEqual(res.data['count'], 3)

    def test_m2_29_records_show_student_and_session_details(self):
        rec = rows(self.as_admin().get(RECORDS, {'session': self.s1.id}))[0]
        self.assertEqual(rec['student_details']['enrollment_number'], 'SC20260001')
        self.assertEqual(rec['subject_name'], 'Maths')
        self.assertEqual(rec['session_details']['attendance_date'], '2026-09-01')

    def test_m2_29_records_by_student_and_status(self):
        client = self.as_admin()
        self.assertEqual(len(rows(client.get(RECORDS, {'student': self.students[0].id}))), 2)
        self.assertEqual(len(rows(client.get(RECORDS, {'status': 'ABSENT'}))), 2)
        self.assertEqual(len(rows(client.get(RECORDS, {'status': 'ABSENT', 'session': self.s1.id}))), 1)

    def test_m2_29_faculty_see_only_their_own_records(self):
        self.assertEqual(self.as_faculty().get(RECORDS).data['count'], 6)
        self.assertEqual(self.as_faculty2().get(RECORDS).data['count'], 0)

    def test_m2_29_students_cannot_read_class_records(self):
        self.assertEqual(self.as_student().get(RECORDS).status_code, 403)

    def test_m2_29_record_detail(self):
        rec = AttendanceRecord.objects.first()
        self.assertEqual(self.as_admin().get(f'{RECORDS}{rec.id}/').status_code, 200)
        self.assertEqual(self.as_admin().get(f'{RECORDS}99999/').status_code, 404)

    def test_m2_29_records_list_has_a_defined_order(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            self.assertEqual(self.as_admin().get(RECORDS).status_code, 200)

    def test_m2_36_filter_sessions_by_subject_date_and_section(self):
        client = self.as_admin()
        self.assertEqual(len(rows(client.get(SESSIONS, {'subject': self.physics.id}))), 1)
        self.assertEqual(len(rows(client.get(SESSIONS, {'date': '2026-10-01'}))), 1)
        self.assertEqual(len(rows(client.get(SESSIONS, {'section': self.sec_a.id}))), 2)

    def test_m2_36_filter_sessions_by_semester(self):
        client = self.as_admin()
        self.assertEqual(len(rows(client.get(SESSIONS, {'semester': self.sem1.id}))), 2)
        self.assertEqual(len(rows(client.get(SESSIONS, {'semester': self.sem2.id}))), 0)

    def test_m2_36_filter_records_by_semester(self):
        client = self.as_admin()
        self.assertEqual(client.get(RECORDS, {'semester': self.sem1.id}).data['count'], 6)
        self.assertEqual(client.get(RECORDS, {'semester': self.sem2.id}).data['count'], 0)

    def test_m2_36_filters_combine_subject_date_semester_and_section(self):
        res = self.as_admin().get(SESSIONS, {'subject': self.maths.id, 'date': '2026-09-01',
                                              'semester': self.sem1.id, 'section': self.sec_a.id})
        self.assertEqual([s['id'] for s in rows(res)], [self.s1.id])

    def test_m2_35_search_attendance_by_enrollment_number(self):
        res = self.as_admin().get(RECORDS, {'search': 'SC20260002'})
        self.assertEqual({r['student_details']['enrollment_number'] for r in rows(res)}, {'SC20260002'})
        self.assertEqual(res.data['count'], 2)

    def test_m2_35_search_attendance_by_name(self):
        res = self.as_admin().get(RECORDS, {'search': 'Att3'})
        self.assertEqual({r['student_details']['enrollment_number'] for r in rows(res)}, {'SC20260003'})

    def test_m2_35_search_is_case_insensitive_and_partial(self):
        self.assertEqual(self.as_admin().get(RECORDS, {'search': 'sc2026000'}).data['count'], 6)

    def test_m2_35_search_with_no_match_is_empty(self):
        self.assertEqual(self.as_admin().get(RECORDS, {'search': 'nobody'}).data['count'], 0)

    def test_m2_35_search_combines_with_filters(self):
        res = self.as_admin().get(RECORDS, {'search': 'Att2', 'status': 'ABSENT'})
        self.assertEqual(res.data['count'], 1)  # Att2 was absent once, present once
        res = self.as_admin().get(RECORDS, {'search': 'Att2', 'status': 'LATE'})
        self.assertEqual(res.data['count'], 0)
        res = self.as_admin().get(RECORDS, {'search': 'SC20260002', 'session': self.s1.id})
        self.assertEqual(res.data['count'], 1)

    def test_m2_35_faculty_search_stays_inside_their_own_sessions(self):
        self.assertEqual(self.as_faculty().get(RECORDS, {'search': 'SC2026'}).data['count'], 6)
        self.assertEqual(self.as_faculty2().get(RECORDS, {'search': 'SC2026'}).data['count'], 0)


class CalculationTests(AttendanceBase):
    """M2-30 Student History, M2-31 Calculate, M2-32 Subject-wise, M2-33 Monthly, M2-37 Reports."""

    def setUp(self):
        # Maths: 4 classes in September; Physics: 2 classes in October
        self.m = [self.session(self.maths, date(2026, 9, d)) for d in (1, 2, 3, 4)]
        self.p = [self.session(self.physics, date(2026, 10, d)) for d in (1, 2)]
        # Sid: Maths P,P,L,A  Physics P,A  | Att2: Maths A,A,A,P  Physics A,A | Att3: all present
        plan = {
            0: (['PRESENT', 'PRESENT', 'LATE', 'ABSENT'], ['PRESENT', 'ABSENT']),
            1: (['ABSENT', 'ABSENT', 'ABSENT', 'PRESENT'], ['ABSENT', 'ABSENT']),
            2: (['PRESENT'] * 4, ['PRESENT'] * 2),
        }
        for i, (maths, physics) in plan.items():
            for s, status in zip(self.m, maths):
                AttendanceRecord.objects.create(session=s, student=self.students[i], status=status)
            for s, status in zip(self.p, physics):
                AttendanceRecord.objects.create(session=s, student=self.students[i], status=status)

    def report(self, client=None, **params):
        return (client or self.as_student()).get(STUDENT_REPORT, params)

    # --- M2-30 / M2-31
    def test_m2_31_percentage_is_attended_over_held(self):
        res = self.report()
        self.assertEqual(res.status_code, 200)
        # Sid: 6 classes, attended P,P,L,P = 4 -> 66.67%
        self.assertEqual((res.data['total_sessions'], res.data['attended'], res.data['absent']), (6, 4, 2))
        self.assertEqual(res.data['attendance_percentage'], 66.67)

    def test_m2_31_late_counts_as_attended(self):
        res = self.report()
        self.assertEqual((res.data['present'], res.data['late']), (3, 1))
        self.assertEqual(res.data['attended'], res.data['present'] + res.data['late'])

    def test_m2_31_the_spec_example_40_classes_32_attended_is_80_percent(self):
        AttendanceRecord.objects.all().delete()
        AttendanceSession.objects.all().delete()
        for i in range(40):
            s = self.session(self.maths, date(2026, 6, 1) + __import__('datetime').timedelta(days=i))
            AttendanceRecord.objects.create(session=s, student=self.students[0],
                                            status='PRESENT' if i < 32 else 'ABSENT')
        res = self.report()
        self.assertEqual((res.data['total_sessions'], res.data['attended'], res.data['absent']), (40, 32, 8))
        self.assertEqual(res.data['attendance_percentage'], 80.0)

    def test_m2_31_no_classes_is_zero_percent_not_an_error(self):
        AttendanceRecord.objects.all().delete()
        res = self.report()
        self.assertEqual((res.status_code, res.data['attendance_percentage'], res.data['total_sessions']), (200, 0, 0))

    def test_m2_31_percentage_is_computed_not_typed_in(self):
        self.assertFalse(any(f.name == 'percentage' for f in AttendanceRecord._meta.get_fields()))

    def test_m2_30_a_student_sees_only_their_own_history(self):
        res = self.report()
        self.assertEqual(res.data['enrollment_number'], 'SC20260001')
        self.assertTrue(all(r['student'] == self.students[0].id for r in res.data['records']))

    def test_m2_30_history_is_newest_first_with_subject_and_date(self):
        dates = [r['attendance_date'] for r in self.report().data['records']]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(self.report().data['records'][0]['subject_name'], 'Physics')

    def test_m2_30_admin_and_faculty_must_name_the_student(self):
        self.assertEqual(self.report(client=self.as_admin()).status_code, 400)
        res = self.report(client=self.as_admin(), student=self.students[1].id)
        self.assertEqual(res.data['enrollment_number'], 'SC20260002')
        self.assertEqual(self.report(client=self.as_faculty(), student=self.students[2].id).status_code, 200)

    def test_m2_30_unknown_student_is_404(self):
        self.assertEqual(self.report(client=self.as_admin(), student=99999).status_code, 404)

    def test_m2_30_faculty_only_see_history_from_their_own_sessions(self):
        res = self.report(client=self.as_faculty2(), student=self.students[0].id)
        self.assertEqual(res.data['total_sessions'], 0)

    def test_m2_30_student_without_a_record_gets_404(self):
        user = User.objects.create_user('norec', 'nr@t.edu', PASSWORD, role='STUDENT')
        self.assertEqual(self.report(client=self.client_for(user)).status_code, 404)

    def test_m2_30_anonymous_is_refused(self):
        self.assertEqual(APIClient().get(STUDENT_REPORT).status_code, 401)

    # --- M2-32 subject-wise (student report filtered, and the subject report)
    def test_m2_32_a_students_attendance_per_subject(self):
        maths = self.report(subject=self.maths.id).data
        physics = self.report(subject=self.physics.id).data
        self.assertEqual((maths['attended'], maths['total_sessions'], maths['attendance_percentage']), (3, 4, 75.0))
        self.assertEqual((physics['attended'], physics['total_sessions'], physics['attendance_percentage']), (1, 2, 50.0))

    def test_m2_32_subject_report_lists_every_student(self):
        res = self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['total_students'], 3)
        by_id = {s['enrollment_number']: s for s in res.data['student_report']}
        self.assertEqual(by_id['SC20260001']['attendance_percentage'], 75.0)
        self.assertEqual(by_id['SC20260002']['attendance_percentage'], 25.0)
        self.assertEqual(by_id['SC20260003']['attendance_percentage'], 100.0)

    def test_m2_32_subject_report_has_class_totals(self):
        res = self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id})
        # 12 marks: present 4+1+4=... Sid 3 attended, Att2 1, Att3 4 -> 8 of 12
        self.assertEqual((res.data['total_sessions'], res.data['attended']), (12, 8))
        self.assertEqual(res.data['attendance_percentage'], 66.67)

    def test_m2_32_subject_report_needs_a_subject(self):
        self.assertEqual(self.as_admin().get(SUBJECT_REPORT).status_code, 400)

    def test_m2_32_subject_report_can_be_narrowed_to_a_section(self):
        self.assertEqual(self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id,
                                                              'section': self.sec_a.id}).data['total_students'], 3)
        self.assertEqual(self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id,
                                                              'section': self.sec_b.id}).data['total_students'], 0)

    def test_m2_32_subject_report_for_faculty_covers_only_their_sessions(self):
        self.assertEqual(self.as_faculty().get(SUBJECT_REPORT, {'subject': self.maths.id}).data['total_students'], 3)
        self.assertEqual(self.as_faculty2().get(SUBJECT_REPORT, {'subject': self.maths.id}).data['total_students'], 0)

    def test_m2_32_subject_report_is_not_for_students(self):
        self.assertEqual(self.as_student().get(SUBJECT_REPORT, {'subject': self.maths.id}).status_code, 403)

    # --- M2-33 monthly
    def test_m2_33_monthly_statistics(self):
        res = self.as_admin().get(MONTHLY_REPORT, {'month': 9, 'year': 2026})
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.data['month'], res.data['year']), (9, 2026))
        self.assertEqual(res.data['total_sessions'], 12)  # 4 classes x 3 students, September only
        self.assertEqual(res.data['attended'], 8)

    def test_m2_33_monthly_has_a_student_and_a_daily_breakdown(self):
        res = self.as_admin().get(MONTHLY_REPORT, {'month': 9, 'year': 2026})
        self.assertEqual(len(res.data['student_report']), 3)
        days = [d['date'] for d in res.data['daily_report']]
        self.assertEqual(days, ['2026-09-01', '2026-09-02', '2026-09-03', '2026-09-04'])
        first = res.data['daily_report'][0]
        self.assertEqual((first['present'], first['late'], first['absent'], first['total']), (2, 0, 1, 3))

    def test_m2_33_a_month_with_no_classes_is_empty(self):
        res = self.as_admin().get(MONTHLY_REPORT, {'month': 1, 'year': 2026})
        self.assertEqual((res.data['total_sessions'], res.data['daily_report'], res.data['student_report']), (0, [], []))

    def test_m2_33_monthly_filters_by_subject_and_section(self):
        client = self.as_admin()
        self.assertEqual(client.get(MONTHLY_REPORT, {'month': 10, 'year': 2026,
                                                      'subject': self.physics.id}).data['total_sessions'], 6)
        self.assertEqual(client.get(MONTHLY_REPORT, {'month': 9, 'year': 2026,
                                                      'section': self.sec_b.id}).data['total_sessions'], 0)

    def test_m2_33_month_and_year_are_required_and_validated(self):
        client = self.as_admin()
        for params in ({}, {'month': 9}, {'year': 2026}, {'month': 13, 'year': 2026}, {'month': 0, 'year': 2026},
                       {'month': 'x', 'year': 2026}, {'month': 9, 'year': 'y'}):
            with self.subTest(params=params):
                self.assertEqual(client.get(MONTHLY_REPORT, params).status_code, 400)

    def test_m2_33_a_students_own_month_filter(self):
        res = self.report(month=10, year=2026)
        self.assertEqual((res.data['total_sessions'], res.data['attended']), (2, 1))
        self.assertEqual(self.report(month=13).status_code, 400)
        self.assertEqual(self.report(year='x').status_code, 400)

    def test_m2_33_monthly_is_not_for_students(self):
        self.assertEqual(self.as_student().get(MONTHLY_REPORT, {'month': 9, 'year': 2026}).status_code, 403)

    # --- M2-37 reports
    def test_m2_37_class_wise_and_student_wise_reports_exist(self):
        self.assertEqual(self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id,
                                                              'section': self.sec_a.id}).status_code, 200)
        self.assertEqual(self.as_admin().get(STUDENT_REPORT, {'student': self.students[0].id}).status_code, 200)

    # --- M2-34 warnings
    def test_m2_34_low_attendance_students_can_be_picked_out_from_the_subject_report(self):
        res = self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id})
        low = [s['enrollment_number'] for s in res.data['student_report'] if s['attendance_percentage'] < 75]
        self.assertEqual(low, ['SC20260002'])

    LOW = '/api/attendance/reports/low/'

    def low(self, client=None, **params):
        return (client or self.as_admin()).get(self.LOW, params)

    def test_m2_34_students_below_the_threshold_are_listed(self):
        res = self.low(subject=self.maths.id)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['threshold'], res.data['students_checked'], res.data['count']), (75.0, 3, 1))
        row = res.data['students'][0]
        self.assertEqual((row['enrollment_number'], row['attendance_percentage']), ('SC20260002', 25.0))
        self.assertEqual((row['attended'], row['total_sessions'], row['absent']), (1, 4, 3))

    def test_m2_34_a_student_exactly_on_the_threshold_is_not_flagged(self):
        # Sid has 3 of 4 (75%) in Maths
        names = [r['enrollment_number'] for r in self.low(subject=self.maths.id).data['students']]
        self.assertNotIn('SC20260001', names)

    def test_m2_34_overall_across_all_subjects(self):
        res = self.low()
        self.assertEqual([r['enrollment_number'] for r in res.data['students']], ['SC20260002', 'SC20260001'])
        self.assertEqual([r['attendance_percentage'] for r in res.data['students']], [16.67, 66.67])

    def test_m2_34_the_lowest_attendance_comes_first(self):
        pcts = [r['attendance_percentage'] for r in self.low().data['students']]
        self.assertEqual(pcts, sorted(pcts))

    def test_m2_34_the_threshold_can_be_changed(self):
        self.assertEqual(self.low(threshold=90).data['count'], 2)
        self.assertEqual(self.low(threshold=10).data['count'], 0)
        self.assertEqual(self.low(threshold=100).data['count'], 2)

    def test_m2_34_classes_needed_to_recover_are_worked_out(self):
        row = self.low(subject=self.maths.id).data['students'][0]
        # 1 of 4 attended; each extra class attended adds to both: (1+n)/(4+n) >= 0.75 -> n = 8
        self.assertEqual(row['classes_to_recover'], 8)
        attended, held = 1 + row['classes_to_recover'], 4 + row['classes_to_recover']
        self.assertGreaterEqual(attended / held, 0.75)
        self.assertLess((attended - 1) / (held - 1), 0.75)

    def test_m2_34_filters_by_subject_month_section_semester(self):
        self.assertEqual(self.low(subject=self.physics.id).data['count'], 2)  # Sid 50%, Att2 0%
        self.assertEqual(self.low(month=10, year=2026).data['count'], 2)
        self.assertEqual(self.low(section=self.sec_b.id).data['count'], 0)
        self.assertEqual(self.low(semester=self.sem1.id).data['count'], 2)
        self.assertEqual(self.low(semester=self.sem2.id).data['count'], 0)

    def test_m2_34_search_narrows_the_list(self):
        self.assertEqual([r['enrollment_number'] for r in self.low(search='Att2').data['students']], ['SC20260002'])

    def test_m2_34_archived_students_are_left_out(self):
        Student.objects.filter(pk=self.students[1].pk).update(record_status='ARCHIVED')
        self.assertEqual([r['enrollment_number'] for r in self.low().data['students']], ['SC20260001'])

    def test_m2_34_faculty_only_see_students_from_their_own_sessions(self):
        self.assertEqual(self.low(client=self.as_faculty()).data['count'], 2)
        self.assertEqual(self.low(client=self.as_faculty2()).data['count'], 0)

    def test_m2_34_nobody_with_no_classes_is_flagged(self):
        AttendanceRecord.objects.all().delete()
        res = self.low()
        self.assertEqual((res.data['students_checked'], res.data['count']), (0, 0))

    def test_m2_34_bad_parameters_are_rejected(self):
        for params in ({'threshold': 'x'}, {'threshold': 0}, {'threshold': 101}, {'month': 13},
                       {'month': 'x'}, {'year': 'x'}, {'subject': 'x'}):
            with self.subTest(params=params):
                self.assertEqual(self.low(**params).status_code, 400)

    def test_m2_34_students_and_anonymous_are_refused(self):
        self.assertEqual(self.low(client=self.as_student()).status_code, 403)
        self.assertEqual(self.low(client=APIClient()).status_code, 401)

    def test_m2_34_the_student_report_carries_the_warning_flag(self):
        # Sid: 4 of 6 = 66.67% overall
        res = self.report()
        self.assertEqual((res.data['threshold'], res.data['below_threshold']), (75, True))
        self.assertFalse(self.report(subject=self.maths.id).data['below_threshold'])  # exactly 75%
        self.assertTrue(self.report(subject=self.physics.id).data['below_threshold'])

    def test_m2_34_a_student_with_no_classes_is_not_flagged(self):
        AttendanceRecord.objects.all().delete()
        self.assertFalse(self.report().data['below_threshold'])

    def test_m2_34_the_subject_and_monthly_reports_flag_each_student(self):
        by_id = {s['enrollment_number']: s['below_threshold']
                 for s in self.as_admin().get(SUBJECT_REPORT, {'subject': self.maths.id}).data['student_report']}
        self.assertEqual(by_id, {'SC20260001': False, 'SC20260002': True, 'SC20260003': False})
        monthly = self.as_admin().get(MONTHLY_REPORT, {'month': 9, 'year': 2026}).data
        self.assertIn('below_threshold', monthly['student_report'][0])
