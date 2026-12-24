"""
Notices: who gets to see which notice.

Run: python manage.py test notices --settings=config.test_settings
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from accounts.testing import PASSWORD, BaseAPITest
from notices.models import Notice, NoticeAudience
from students.models import Student

User = get_user_model()


class NoticeAudienceTests(BaseAPITest):
    def notice(self, title, *audiences, **extra):
        fields = dict(is_published=True, published_at=timezone.now(), created_by=self.admin)
        fields.update(extra)
        n = Notice.objects.create(title=title, description='d', content='c', category='GENERAL', **fields)
        for kind, link in audiences:
            NoticeAudience.objects.create(notice=n, audience_type=kind, **link)
        return n

    def titles(self, client=None):
        res = (client or self.as_student()).get(reverse('notice-list'))
        self.assertEqual(res.status_code, 200)
        return sorted(n['title'] for n in res.data['results'])

    def test_notice_with_no_audience_is_for_everyone(self):
        self.notice('Old notice')
        self.assertEqual(self.titles(), ['Old notice'])

    def test_all_users_notice(self):
        self.notice('Everyone', ('ALL', {}))
        self.assertEqual(self.titles(), ['Everyone'])

    def test_own_department_semester_and_section_are_seen(self):
        self.notice('Dept', ('DEPARTMENT', {'department': self.dept}))
        self.notice('Sem', ('SEMESTER', {'semester': self.sem1}))
        self.notice('Sec', ('SECTION', {'section': self.sec_a}))
        self.assertEqual(self.titles(), ['Dept', 'Sec', 'Sem'])

    def test_other_departments_semesters_and_sections_are_not_seen(self):
        self.notice('Dept', ('DEPARTMENT', {'department': self.dept2}))
        self.notice('Sem', ('SEMESTER', {'semester': self.sem2}))
        self.notice('Sec', ('SECTION', {'section': self.sec_b}))
        self.assertEqual(self.titles(), [])

    def test_any_matching_audience_is_enough(self):
        self.notice('Mixed', ('SECTION', {'section': self.sec_b}), ('DEPARTMENT', {'department': self.dept}))
        self.assertEqual(self.titles(), ['Mixed'])

    def test_a_notice_for_one_named_student(self):
        self.notice('For Sid', ('STUDENT', {'user': self.student_user}))
        self.assertEqual(self.titles(), ['For Sid'])
        other = User.objects.create_user('o', 'o@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=other, enrollment_number='SC20269999')
        self.assertEqual(self.titles(self.client_for(other)), [])

    def test_student_with_no_section_is_not_matched_by_a_section_notice(self):
        user = User.objects.create_user('loose', 'l@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=user, enrollment_number='SC20269998')
        self.notice('Sec', ('SECTION', {'section': self.sec_a}))
        self.assertEqual(self.titles(self.client_for(user)), [])

    def test_hidden_notice_cannot_be_opened_directly(self):
        n = self.notice('Not yours', ('SECTION', {'section': self.sec_b}))
        res = self.as_student().get(reverse('notice-detail', args=[n.id]))
        self.assertEqual(res.status_code, 404)

    def test_visible_notice_can_be_opened(self):
        n = self.notice('Yours', ('SECTION', {'section': self.sec_a}))
        self.assertEqual(self.as_student().get(reverse('notice-detail', args=[n.id])).status_code, 200)

    def test_unpublished_and_expired_notices_stay_hidden(self):
        self.notice('Draft', ('ALL', {}), is_published=False)
        self.notice('Expired', ('ALL', {}), expires_at=timezone.now() - timedelta(days=1))
        self.assertEqual(self.titles(), [])

    def test_admin_sees_every_notice(self):
        self.notice('A', ('SECTION', {'section': self.sec_b}))
        self.notice('B', ('DEPARTMENT', {'department': self.dept2}))
        self.assertEqual(self.titles(self.as_admin()), ['A', 'B'])

    def test_faculty_see_their_own_plus_notices_for_everyone_or_for_them(self):
        self.notice('Students only', ('SECTION', {'section': self.sec_a}))
        self.notice('All', ('ALL', {}))
        self.notice('For Fay', ('FACULTY', {'user': self.faculty}))
        self.notice('Mine', ('SECTION', {'section': self.sec_b}), created_by=self.faculty)
        self.assertEqual(self.titles(self.as_faculty()), ['All', 'For Fay', 'Mine'])

    def test_no_duplicate_rows_when_several_audiences_match(self):
        self.notice('Twice', ('ALL', {}), ('SECTION', {'section': self.sec_a}),
                    ('DEPARTMENT', {'department': self.dept}))
        res = self.as_student().get(reverse('notice-list'))
        self.assertEqual(res.data['count'], 1)
