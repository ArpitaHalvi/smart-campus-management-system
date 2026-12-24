"""
Notice targeting (M3-39 / M3-47) as the frontend sends it: multipart form with
audience_data as JSON text. Also: wrong-role calls give 403, never 500.
"""
import json
from datetime import timedelta

from django.utils import timezone

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from students.models import Student

from .models import Notice, NoticeAudience

NOTICES = '/api/notices/notices/'


def rows(res):
    return res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data


class AudienceBase(FacultyOpsBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        user = User.objects.create_user('stub', 'stub@t.edu', PASSWORD, role='STUDENT')
        cls.student_b = Student.objects.create(
            user=user, enrollment_number='SC2', department=cls.dept2, course=cls.course2,
            semester=cls.sem1, section=cls.sec_dip, year_of_study=1)
        cls.student_b_user = user

    def create(self, audiences, client=None, **extra):
        body = {'title': 'T', 'content': 'c', 'category': 'GENERAL', 'is_published': 'true',
                'audience_data': json.dumps(audiences), **extra}
        return (client or self.as_admin()).post(NOTICES, body, format='multipart')

    def ids_for(self, user):
        return {x['id'] for x in rows(self.client_for(user).get(NOTICES))}


class AudienceSavedTests(AudienceBase):
    def test_audience_rows_are_created_from_the_multipart_json(self):
        res = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id}])
        self.assertEqual(res.status_code, 201, res.data)
        audiences = NoticeAudience.objects.filter(notice_id=res.data['id'])
        self.assertEqual([(a.audience_type, a.section_id) for a in audiences], [('SECTION', self.sec_a.id)])

    def test_several_audiences_in_one_notice(self):
        res = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id},
                           {'audience_type': 'DEPARTMENT', 'department': self.dept2.id}])
        self.assertEqual(NoticeAudience.objects.filter(notice_id=res.data['id']).count(), 2)

    def test_audience_data_as_a_real_json_list_in_the_form_also_works(self):
        res = self.as_admin().post(NOTICES, {
            'title': 'T', 'content': 'c', 'category': 'GENERAL', 'is_published': 'true',
            'audience_data': [json.dumps({'audience_type': 'ALL'})]}, format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(NoticeAudience.objects.filter(notice_id=res.data['id']).count(), 1)


class AudienceValidationTests(AudienceBase):
    def test_no_audience_is_rejected(self):
        self.assertEqual(self.create([]).status_code, 400)
        self.assertEqual(Notice.objects.count(), 0)

    def test_missing_audience_field_is_rejected(self):
        res = self.as_admin().post(NOTICES, {'title': 'T', 'content': 'c', 'category': 'GENERAL'}, format='multipart')
        self.assertEqual(res.status_code, 400)

    def test_unknown_audience_type_is_rejected(self):
        self.assertEqual(self.create([{'audience_type': 'EVERYONE'}]).status_code, 400)

    def test_a_section_audience_needs_a_section(self):
        self.assertEqual(self.create([{'audience_type': 'SECTION'}]).status_code, 400)
        self.assertEqual(self.create([{'audience_type': 'DEPARTMENT'}]).status_code, 400)

    def test_malformed_json_is_rejected(self):
        res = self.as_admin().post(NOTICES, {'title': 'T', 'content': 'c', 'category': 'GENERAL',
                                             'audience_data': '{not json'}, format='multipart')
        self.assertEqual(res.status_code, 400)

    def test_m3_42_an_expiry_in_the_past_is_rejected(self):
        res = self.create([{'audience_type': 'ALL'}], expires_at=(timezone.now() - timedelta(days=1)).isoformat())
        self.assertEqual(res.status_code, 400)

    def test_m3_42_a_future_expiry_is_accepted(self):
        res = self.create([{'audience_type': 'ALL'}], expires_at=(timezone.now() + timedelta(days=1)).isoformat())
        self.assertEqual(res.status_code, 201, res.data)


class VisibilityTests(AudienceBase):
    def test_m3_47_section_notice_reaches_only_that_section(self):
        nid = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id}]).data['id']
        self.assertIn(nid, self.ids_for(self.student_user))
        self.assertNotIn(nid, self.ids_for(self.student_b_user))

    def test_m3_47_department_notice_reaches_only_that_department(self):
        nid = self.create([{'audience_type': 'DEPARTMENT', 'department': self.dept2.id}]).data['id']
        self.assertNotIn(nid, self.ids_for(self.student_user))
        self.assertIn(nid, self.ids_for(self.student_b_user))

    def test_m3_47_all_notice_reaches_everyone(self):
        nid = self.create([{'audience_type': 'ALL'}]).data['id']
        self.assertIn(nid, self.ids_for(self.student_user))
        self.assertIn(nid, self.ids_for(self.student_b_user))
        self.assertIn(nid, self.ids_for(self.faculty))

    def test_m3_47_a_student_cannot_open_a_notice_meant_for_another_section(self):
        nid = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id}]).data['id']
        client = self.client_for(self.student_b_user)
        self.assertIn(client.get(f'{NOTICES}{nid}/').status_code, (403, 404))

    def test_m3_47_specific_student_notice(self):
        nid = self.create([{'audience_type': 'STUDENT', 'user': self.student_b_user.id}]).data['id']
        self.assertIn(nid, self.ids_for(self.student_b_user))
        self.assertNotIn(nid, self.ids_for(self.student_user))

    def test_m3_35_drafts_are_hidden_from_students(self):
        nid = self.create([{'audience_type': 'ALL'}], is_published='false').data['id']
        self.assertNotIn(nid, self.ids_for(self.student_user))


class RoleErrorTests(AudienceBase):
    def test_student_creating_a_notice_gets_403_not_500(self):
        client = self.as_student()
        client.raise_request_exception = False
        self.assertEqual(self.create([{'audience_type': 'ALL'}], client=client).status_code, 403)

    def test_other_faculty_editing_a_notice_is_refused(self):
        nid = self.create([{'audience_type': 'ALL'}], client=self.as_faculty()).data['id']
        client = self.client_for(self.faculty2)
        client.raise_request_exception = False
        res = client.patch(f'{NOTICES}{nid}/', {'title': 'x'}, format='multipart')
        self.assertIn(res.status_code, (403, 404))


class AudienceEditTests(AudienceBase):
    def edit(self, nid, audiences, client=None, **extra):
        body = {'audience_data': json.dumps(audiences), **extra} if audiences is not None else extra
        return (client or self.as_admin()).patch(f'{NOTICES}{nid}/', body, format='multipart')

    def test_editing_the_audience_replaces_it(self):
        nid = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id}]).data['id']
        self.assertIn(nid, self.ids_for(self.student_user))
        res = self.edit(nid, [{'audience_type': 'DEPARTMENT', 'department': self.dept2.id}])
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([a.audience_type for a in NoticeAudience.objects.filter(notice_id=nid)], ['DEPARTMENT'])
        self.assertNotIn(nid, self.ids_for(self.student_user))
        self.assertIn(nid, self.ids_for(self.student_b_user))

    def test_editing_other_fields_leaves_the_audience_alone(self):
        nid = self.create([{'audience_type': 'SECTION', 'section': self.sec_a.id}]).data['id']
        res = self.edit(nid, None, title='Renamed')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(NoticeAudience.objects.filter(notice_id=nid).count(), 1)

    def test_an_invalid_audience_edit_changes_nothing(self):
        nid = self.create([{'audience_type': 'ALL'}]).data['id']
        self.assertEqual(self.edit(nid, []).status_code, 400)
        self.assertEqual(self.edit(nid, [{'audience_type': 'SECTION'}]).status_code, 400)
        self.assertEqual(NoticeAudience.objects.filter(notice_id=nid).count(), 1)

    def test_other_faculty_cannot_change_the_audience(self):
        nid = self.create([{'audience_type': 'ALL'}], client=self.as_faculty()).data['id']
        res = self.edit(nid, [{'audience_type': 'DEPARTMENT', 'department': self.dept2.id}], client=self.client_for(self.faculty2))
        self.assertIn(res.status_code, (403, 404))
        self.assertEqual(NoticeAudience.objects.get(notice_id=nid).audience_type, 'ALL')


class AudienceTargetExistsTests(AudienceBase):
    def test_ids_that_do_not_exist_are_a_400_not_a_500(self):
        client = self.as_admin()
        client.raise_request_exception = False
        for audience in ({'audience_type': 'SECTION', 'section': 99999},
                         {'audience_type': 'DEPARTMENT', 'department': 99999},
                         {'audience_type': 'SEMESTER', 'semester': 99999},
                         {'audience_type': 'STUDENT', 'user': 99999},
                         {'audience_type': 'SECTION', 'section': 'abc'}):
            self.assertEqual(self.create([audience], client=client).status_code, 400, audience)
        self.assertEqual(Notice.objects.count(), 0)
