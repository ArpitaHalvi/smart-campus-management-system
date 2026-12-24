"""
Member 3, Module 1: Assignments (M3-01 to M3-30).

Run: python manage.py test assignments --settings=config.test_settings
"""
import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from students.models import Student

from .models import Assignment, AssignmentSubmission

ASSIGNMENTS = '/api/assignments/assignments/'
SUBMISSIONS = '/api/assignments/submissions/'
MEDIA = tempfile.mkdtemp()


def pdf(name='work.pdf', size=100):
    return SimpleUploadedFile(name, b'%PDF-1.4 ' + b'x' * size, content_type='application/pdf')


def rows(res):
    return res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data


@override_settings(MEDIA_ROOT=MEDIA)
class AssignmentBase(FacultyOpsBase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.assignment = Assignment.objects.create(
            title='HW1', description='d', semester=self.sem1, section=self.sec_a, created_by=self.faculty,
            deadline=timezone.now() + timedelta(days=2), max_marks=50, is_published=True)

    def submit(self, client=None, assignment=None, name='work.pdf'):
        return (client or self.as_student()).post(
            SUBMISSIONS, {'assignment': (assignment or self.assignment).id, 'submission_file': pdf(name)},
            format='multipart')

    def make_submission(self):
        res = self.submit()
        self.assertEqual(res.status_code, 201, res.data)
        return AssignmentSubmission.objects.get(id=res.data['id'])


class RoleErrorTests(AssignmentBase):
    """Wrong-role requests must be a clean 403, never a 500."""

    payload = None

    def setUp(self):
        super().setUp()
        self.payload = {'title': 'New', 'description': 'd', 'semester': self.sem1.id, 'section': self.sec_a.id,
                        'subject': self.maths.id,
                        'deadline': (timezone.now() + timedelta(days=3)).isoformat(), 'max_marks': 10}

    def test_m3_01_faculty_can_create(self):
        res = self.as_faculty().post(ASSIGNMENTS, self.payload, format='multipart')
        self.assertEqual(res.status_code, 201, res.data)

    def test_m3_01_admin_and_student_get_403_not_500(self):
        for client in (self.as_admin(), self.as_student()):
            client.raise_request_exception = False
            self.assertEqual(client.post(ASSIGNMENTS, self.payload, format='multipart').status_code, 403)

    def test_m3_10_student_editing_an_assignment_gets_403_not_500(self):
        client = self.as_student()
        client.raise_request_exception = False
        self.assertEqual(client.patch(f'{ASSIGNMENTS}{self.assignment.id}/', {'title': 'x'}, format='multipart').status_code, 403)
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.title, 'HW1')

    def test_m3_10_student_deleting_an_assignment_gets_403(self):
        client = self.as_student()
        client.raise_request_exception = False
        self.assertEqual(client.delete(f'{ASSIGNMENTS}{self.assignment.id}/').status_code, 403)

    def test_m3_10_other_faculty_cannot_edit(self):
        res = self.client_for(self.faculty2).patch(f'{ASSIGNMENTS}{self.assignment.id}/', {'title': 'x'}, format='multipart')
        self.assertIn(res.status_code, (403, 404))


class SubmissionTests(AssignmentBase):
    def test_m3_16_student_submits_and_gets_timestamp_and_status(self):
        sub = self.make_submission()
        self.assertEqual(sub.status, 'submitted')
        self.assertIsNotNone(sub.submitted_at)

    def test_m3_16_student_outside_the_section_is_refused(self):
        other = User.objects.create_user('other', 'o@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=other, enrollment_number='SC9', department=self.dept, course=self.course,
                               semester=self.sem1, section=self.sec_b)
        self.assertEqual(self.submit(client=self.client_for(other)).status_code, 403)

    def test_m3_16_bad_file_type_is_rejected(self):
        res = self.as_student().post(
            SUBMISSIONS, {'assignment': self.assignment.id, 'submission_file': SimpleUploadedFile('x.exe', b'MZ')},
            format='multipart')
        self.assertEqual(res.status_code, 400)

    def test_m3_20_second_submission_blocked_unless_resubmission_enabled(self):
        self.make_submission()
        self.assertEqual(self.submit().status_code, 403)

    def test_m3_20_patch_resubmit_replaces_the_file_when_enabled(self):
        self.assignment.allow_resubmission = True
        self.assignment.save()
        sub = self.make_submission()
        res = self.as_student().patch(f'{SUBMISSIONS}{sub.id}/', {'submission_file': pdf('second.pdf')}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        sub.refresh_from_db()
        self.assertIn('second', sub.submission_file.name)
        self.assertIsNotNone(sub.revised_at)

    def test_m3_20_patch_resubmit_refused_when_not_enabled(self):
        sub = self.make_submission()
        old = sub.submission_file.name
        res = self.as_student().patch(f'{SUBMISSIONS}{sub.id}/', {'submission_file': pdf('second.pdf')}, format='multipart')
        self.assertEqual(res.status_code, 403)
        sub.refresh_from_db()
        self.assertEqual(sub.submission_file.name, old)

    def test_m3_20_patch_resubmit_needs_a_file_and_a_valid_type(self):
        self.assignment.allow_resubmission = True
        self.assignment.save()
        sub = self.make_submission()
        self.assertEqual(self.as_student().patch(f'{SUBMISSIONS}{sub.id}/', {}, format='multipart').status_code, 400)
        bad = SimpleUploadedFile('x.exe', b'MZ')
        self.assertEqual(self.as_student().patch(f'{SUBMISSIONS}{sub.id}/', {'submission_file': bad}, format='multipart').status_code, 400)

    def test_m3_20_resubmitting_clears_an_earlier_grade(self):
        self.assignment.allow_resubmission = True
        self.assignment.save()
        sub = self.make_submission()
        self.as_faculty().post(f'{SUBMISSIONS}{sub.id}/evaluate/', {'marks_obtained': 40, 'feedback_visible': 'true'}, format='multipart')
        self.as_student().patch(f'{SUBMISSIONS}{sub.id}/', {'submission_file': pdf('v2.pdf')}, format='multipart')
        sub.refresh_from_db()
        self.assertIsNone(sub.marks_obtained)
        self.assertEqual(sub.status, 'submitted')


class GradingSecurityTests(AssignmentBase):
    def test_a_student_cannot_grade_their_own_submission_by_patching(self):
        sub = self.make_submission()
        res = self.as_student().patch(
            f'{SUBMISSIONS}{sub.id}/', {'marks_obtained': 50, 'feedback': 'great', 'feedback_visible': 'true'},
            format='multipart')
        self.assertEqual(res.status_code, 403)
        sub.refresh_from_db()
        self.assertIsNone(sub.marks_obtained)
        self.assertEqual(sub.status, 'submitted')
        self.assertFalse(sub.feedback_visible)

    def test_another_students_patch_cannot_reach_the_submission(self):
        sub = self.make_submission()
        other = User.objects.create_user('other', 'o@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=other, enrollment_number='SC9', department=self.dept, course=self.course,
                               semester=self.sem1, section=self.sec_a)
        res = self.client_for(other).patch(f'{SUBMISSIONS}{sub.id}/', {'marks_obtained': 50}, format='multipart')
        self.assertEqual(res.status_code, 404)

    def test_admin_and_other_faculty_cannot_grade_through_patch(self):
        sub = self.make_submission()
        for client in (self.as_admin(), self.client_for(self.faculty2)):
            res = client.patch(f'{SUBMISSIONS}{sub.id}/', {'marks_obtained': 10}, format='multipart')
            self.assertIn(res.status_code, (403, 404))
        sub.refresh_from_db()
        self.assertIsNone(sub.marks_obtained)

    def test_the_assignment_creator_can_grade_through_patch(self):
        sub = self.make_submission()
        res = self.as_faculty().patch(f'{SUBMISSIONS}{sub.id}/', {'marks_obtained': 30, 'feedback': 'ok'}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        sub.refresh_from_db()
        self.assertEqual((float(sub.marks_obtained), sub.status), (30.0, 'evaluated'))

    def test_marks_cannot_exceed_the_maximum(self):
        sub = self.make_submission()
        res = self.as_faculty().post(f'{SUBMISSIONS}{sub.id}/evaluate/', {'marks_obtained': 51}, format='multipart')
        self.assertEqual(res.status_code, 400)


class ResultVisibilityTests(AssignmentBase):
    """M3-28 / M3-29: marks and feedback reach the student only once published."""

    def grade(self, sub, visible):
        res = self.as_faculty().post(
            f'{SUBMISSIONS}{sub.id}/evaluate/',
            {'marks_obtained': 42, 'feedback': 'Good work', 'feedback_visible': 'true' if visible else 'false'},
            format='multipart')
        self.assertEqual(res.status_code, 200, res.data)

    def mine(self, sub):
        return next(x for x in self.as_student().get(SUBMISSIONS + 'my_submissions/').data if x['id'] == sub.id)

    def test_unpublished_result_is_hidden_from_the_student(self):
        sub = self.make_submission()
        self.grade(sub, visible=False)
        row = self.mine(sub)
        self.assertIsNone(row['marks_obtained'])
        self.assertEqual(row['feedback'], '')
        detail = self.as_student().get(f'{SUBMISSIONS}{sub.id}/').data
        self.assertIsNone(detail['marks_obtained'])
        self.assertEqual(detail['feedback'], '')

    def test_published_result_is_visible_to_the_student(self):
        sub = self.make_submission()
        self.grade(sub, visible=True)
        row = self.mine(sub)
        self.assertEqual(float(row['marks_obtained']), 42.0)
        self.assertEqual(row['feedback'], 'Good work')

    def test_faculty_always_sees_the_marks(self):
        sub = self.make_submission()
        self.grade(sub, visible=False)
        detail = self.as_faculty().get(f'{SUBMISSIONS}{sub.id}/').data
        self.assertEqual(float(detail['marks_obtained']), 42.0)


class LateStatusTests(AssignmentBase):
    def test_m3_19_a_graded_late_submission_stays_evaluated(self):
        sub = self.make_submission()
        Assignment.objects.filter(id=self.assignment.id).update(deadline=timezone.now() - timedelta(hours=1))
        sub = AssignmentSubmission.objects.get(id=sub.id)
        sub.submitted_at = timezone.now()
        sub.save()
        self.assertEqual(sub.status, 'late')
        res = self.as_faculty().post(f'{SUBMISSIONS}{sub.id}/evaluate/', {'marks_obtained': 5}, format='multipart')
        self.assertEqual(res.status_code, 200)
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'evaluated')

    def test_m3_19_submitting_after_the_deadline_is_flagged_late(self):
        Assignment.objects.filter(id=self.assignment.id).update(deadline=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.make_submission().status, 'late')


class SubjectLinkTests(AssignmentBase):
    """M3-04: an assignment is for a real Subject taught to the class."""

    def payload(self, **extra):
        return {'title': 'New', 'description': 'd', 'semester': self.sem1.id, 'section': self.sec_a.id,
                'subject': self.maths.id, 'deadline': (timezone.now() + timedelta(days=3)).isoformat(),
                'max_marks': 10, **extra}

    def create(self, client=None, **extra):
        return (client or self.as_faculty()).post(ASSIGNMENTS, self.payload(**extra), format='multipart')

    def test_subject_is_linked_and_named(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['subject'], self.maths.id)
        self.assertEqual(res.data['subject_name'], 'Maths')
        self.assertEqual(res.data['subject_label'], 'M101 - Maths')

    def test_subject_is_required_on_create(self):
        data = self.payload()
        del data['subject']
        self.assertEqual(self.as_faculty().post(ASSIGNMENTS, data, format='multipart').status_code, 400)

    def test_subject_from_another_section_is_rejected(self):
        from subjects.models import Subject, SubjectAllocation
        other = Subject.objects.create(name='Chem', code='C1', department=self.dept, semester=self.sem1, section=self.sec_b)
        SubjectAllocation.objects.create(subject=other, faculty=self.fac)
        self.assertEqual(self.create(subject=other.id).status_code, 400)

    def test_faculty_must_be_allocated_to_the_subject(self):
        from subjects.models import Subject
        free = Subject.objects.create(name='Art', code='A1', department=self.dept, semester=self.sem1, section=self.sec_a)
        res = self.create(subject=free.id)
        self.assertEqual(res.status_code, 400)
        self.assertIn('subject', res.data)

    def test_inactive_subject_is_rejected(self):
        self.maths.is_active = False
        self.maths.save()
        self.assertEqual(self.create().status_code, 400)

    def test_editing_other_fields_does_not_need_the_subject_again(self):
        res = self.as_faculty().patch(f'{ASSIGNMENTS}{self.assignment.id}/', {'title': 'Renamed'}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)

    def test_migration_style_legacy_assignment_still_reads(self):
        res = self.as_faculty().get(f'{ASSIGNMENTS}{self.assignment.id}/')
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.data['subject'])


class AttachmentTests(AssignmentBase):
    def create(self, upload):
        return self.as_faculty().post(ASSIGNMENTS, {
            'title': 'A', 'description': 'd', 'semester': self.sem1.id, 'section': self.sec_a.id,
            'subject': self.maths.id, 'deadline': (timezone.now() + timedelta(days=3)).isoformat(),
            'max_marks': 10, 'attachment': upload}, format='multipart')

    def test_documents_are_accepted(self):
        for name in ('a.pdf', 'a.doc', 'a.docx'):
            self.assertEqual(self.create(SimpleUploadedFile(name, b'x' * 10)).status_code, 201, name)

    def test_other_types_are_rejected(self):
        for name in ('a.exe', 'a.zip', 'a.png'):
            self.assertEqual(self.create(SimpleUploadedFile(name, b'x' * 10)).status_code, 400, name)

    def test_oversize_is_rejected(self):
        self.assertEqual(self.create(pdf('big.pdf', 10 * 1024 * 1024 + 10)).status_code, 400)


class ClassWideSubmissionTests(AssignmentBase):
    """M3-23 / M3-30: the class list and the counts include students who have not submitted."""

    def setUp(self):
        super().setUp()
        for n in (2, 3):
            user = User.objects.create_user(f'cls{n}', f'c{n}@t.edu', PASSWORD, role='STUDENT')
            Student.objects.create(user=user, enrollment_number=f'SC10{n}', department=self.dept,
                                   course=self.course, semester=self.sem1, section=self.sec_a)
        # a student in another section, who must not appear
        other = User.objects.create_user('elsewhere', 'e@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=other, enrollment_number='SC200', department=self.dept,
                               course=self.course, semester=self.sem1, section=self.sec_b)
        # an archived student in the section, who must not appear either
        gone = User.objects.create_user('gone', 'g@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=gone, enrollment_number='SC300', department=self.dept, course=self.course,
                               semester=self.sem1, section=self.sec_a, record_status='ARCHIVED')

    def rows(self):
        res = self.as_faculty().get(f'{ASSIGNMENTS}{self.assignment.id}/submissions/')
        self.assertEqual(res.status_code, 200)
        return res.data

    def test_every_active_student_in_the_class_is_listed(self):
        rows = self.rows()
        self.assertEqual(len(rows), 3)
        self.assertEqual({r['enrollment_number'] for r in rows}, {'SC20260001', 'SC102', 'SC103'})
        self.assertTrue(all(r['status'] == 'pending' and r['id'] is None for r in rows))

    def test_a_submission_replaces_the_pending_row_for_that_student(self):
        self.make_submission()
        rows = self.rows()
        self.assertEqual(len(rows), 3)
        mine = next(r for r in rows if r['enrollment_number'] == 'SC20260001')
        self.assertEqual(mine['status'], 'submitted')
        self.assertIsNotNone(mine['id'])
        self.assertEqual(sum(1 for r in rows if r['status'] == 'pending'), 2)

    def test_stats_count_students_who_have_not_submitted(self):
        self.make_submission()
        stats = self.as_faculty().get(f'{ASSIGNMENTS}{self.assignment.id}/submission_stats/').data
        self.assertEqual((stats['total'], stats['submitted'], stats['pending']), (3, 1, 2))
        self.assertEqual((stats['late'], stats['evaluated'], stats['awaiting_evaluation']), (0, 0, 1))

    def test_a_graded_late_submission_still_counts_as_late(self):
        sub = self.make_submission()
        Assignment.objects.filter(id=self.assignment.id).update(deadline=timezone.now() - timedelta(hours=1))
        sub.submitted_at = timezone.now()
        sub.save()
        self.as_faculty().post(f'{SUBMISSIONS}{sub.id}/evaluate/', {'marks_obtained': 5}, format='multipart')
        stats = self.as_faculty().get(f'{ASSIGNMENTS}{self.assignment.id}/submission_stats/').data
        self.assertEqual((stats['late'], stats['evaluated'], stats['on_time']), (1, 1, 0))

    def test_detail_carries_the_same_counts(self):
        detail = self.as_faculty().get(f'{ASSIGNMENTS}{self.assignment.id}/').data
        self.assertEqual((detail['submission_stats']['total'], detail['submission_stats']['pending']), (3, 3))

    def test_students_cannot_read_class_stats_or_the_class_list(self):
        self.assertEqual(self.as_student().get(f'{ASSIGNMENTS}{self.assignment.id}/submission_stats/').status_code, 403)
        self.assertEqual(self.as_student().get(f'{ASSIGNMENTS}{self.assignment.id}/submissions/').status_code, 403)

    def test_other_faculty_cannot_read_the_class_list(self):
        res = self.client_for(self.faculty2).get(f'{ASSIGNMENTS}{self.assignment.id}/submissions/')
        self.assertIn(res.status_code, (403, 404))
