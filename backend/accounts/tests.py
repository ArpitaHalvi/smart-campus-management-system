"""
Member 1, Module 1: Authentication and User Management (M1-01 to M1-13).

Run: python manage.py test accounts --settings=config.test_settings
"""
import re

from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, BaseAPITest


class LoginTests(BaseAPITest):
    """M1-01 User Login, M1-04 JWT Authentication, M1-07 Password Hashing."""

    def login(self, username, password):
        return APIClient().post(reverse('login'), {'username': username, 'password': password})

    def test_m1_01_each_role_can_log_in(self):
        for username in ('admin1', 'fac1', 'stu1'):
            with self.subTest(username=username):
                res = self.login(username, PASSWORD)
                self.assertEqual(res.status_code, 200)

    def test_m1_01_login_returns_the_role_for_routing(self):
        res = self.login('fac1', PASSWORD)
        self.assertEqual(res.data['user']['role'], 'FACULTY')
        self.assertEqual(res.data['user']['username'], 'fac1')

    def test_m1_01_wrong_password_is_rejected(self):
        self.assertEqual(self.login('stu1', 'nope').status_code, 401)

    def test_m1_01_unknown_user_is_rejected(self):
        self.assertEqual(self.login('ghost', PASSWORD).status_code, 401)

    def test_m1_01_blank_credentials_are_rejected(self):
        res = APIClient().post(reverse('login'), {})
        self.assertEqual(res.status_code, 400)

    def test_m1_04_login_issues_access_and_refresh_tokens(self):
        res = self.login('stu1', PASSWORD)
        self.assertTrue(res.data['access'])
        self.assertTrue(res.data['refresh'])

    def test_m1_04_access_token_unlocks_protected_endpoints(self):
        token = self.login('stu1', PASSWORD).data['access']
        client = APIClient()
        self.assertEqual(client.get(reverse('me')).status_code, 401)  # no token
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(client.get(reverse('me')).status_code, 200)

    def test_m1_04_refresh_token_issues_a_new_access_token(self):
        refresh = self.login('stu1', PASSWORD).data['refresh']
        res = APIClient().post('/api/auth/token/refresh/', {'refresh': refresh})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['access'])

    def test_m1_04_garbage_token_is_rejected(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION='Bearer not.a.token')
        self.assertEqual(client.get(reverse('me')).status_code, 401)

    def test_m1_04_login_records_last_login(self):
        self.assertIsNone(User.objects.get(username='stu1').last_login)
        self.login('stu1', PASSWORD)
        self.assertIsNotNone(User.objects.get(username='stu1').last_login)

    def test_m1_07_passwords_are_stored_hashed(self):
        stored = User.objects.get(username='stu1').password
        self.assertNotEqual(stored, PASSWORD)
        self.assertIn('$', stored)  # "<algorithm>$<salt>$<hash>"


class LogoutTests(BaseAPITest):
    """M1-02 User Logout: the server revokes the refresh token."""

    def tokens(self, username='stu1'):
        return APIClient().post(reverse('login'), {'username': username, 'password': PASSWORD}).data

    def refresh(self, token):
        return APIClient().post('/api/auth/token/refresh/', {'refresh': token})

    def logout(self, token, client=None):
        return (client or APIClient()).post(reverse('logout'), {'refresh': token})

    def test_m1_02_logout_succeeds(self):
        res = self.logout(self.tokens()['refresh'])
        self.assertEqual(res.status_code, 200)

    def test_m1_02_the_refresh_token_stops_working(self):
        refresh = self.tokens()['refresh']
        self.assertEqual(self.refresh(refresh).status_code, 200)  # works before
        self.logout(refresh)
        self.assertEqual(self.refresh(refresh).status_code, 401)  # revoked after

    def test_m1_02_logging_out_twice_is_harmless(self):
        refresh = self.tokens()['refresh']
        self.assertEqual(self.logout(refresh).status_code, 200)
        self.assertEqual(self.logout(refresh).status_code, 200)

    def test_m1_02_only_that_session_is_ended(self):
        first, second = self.tokens()['refresh'], self.tokens()['refresh']
        self.logout(first)
        self.assertEqual(self.refresh(first).status_code, 401)
        self.assertEqual(self.refresh(second).status_code, 200)  # signed in elsewhere stays signed in

    def test_m1_02_other_users_are_unaffected(self):
        self.logout(self.tokens('stu1')['refresh'])
        self.assertEqual(self.refresh(self.tokens('fac1')['refresh']).status_code, 200)

    def test_m1_02_a_new_login_works_after_logging_out(self):
        self.logout(self.tokens()['refresh'])
        self.assertEqual(APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD}).status_code, 200)

    def test_m1_02_the_token_is_required(self):
        res = APIClient().post(reverse('logout'), {})
        self.assertEqual(res.status_code, 400)

    def test_m1_02_a_junk_token_is_rejected(self):
        self.assertEqual(self.logout('not.a.token').status_code, 400)

    def test_m1_02_logout_works_without_a_valid_access_token(self):
        # the access token may already have expired; the refresh token is enough
        refresh = self.tokens()['refresh']
        self.assertEqual(self.logout(refresh, client=APIClient()).status_code, 200)

    def test_m1_02_an_access_token_is_not_accepted_as_a_refresh_token(self):
        access = self.tokens()['access']
        self.assertEqual(self.logout(access).status_code, 400)


class UserRegistrationTests(BaseAPITest):
    """M1-03 User Registration (admin creates accounts), M1-05 Role Management."""

    def payload(self, **extra):
        return {'username': 'newfac', 'email': 'newfac@t.edu', 'password': PASSWORD,
                'first_name': 'New', 'last_name': 'Faculty', 'role': 'FACULTY', **extra}

    def test_m1_03_admin_can_create_a_faculty_account(self):
        res = self.as_admin().post(reverse('users'), self.payload())
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(username='newfac')
        self.assertEqual(user.role, 'FACULTY')
        self.assertTrue(user.check_password(PASSWORD))

    def test_m1_03_new_account_can_log_in(self):
        self.as_admin().post(reverse('users'), self.payload())
        res = APIClient().post(reverse('login'), {'username': 'newfac', 'password': PASSWORD})
        self.assertEqual(res.status_code, 200)

    def test_m1_03_password_is_not_returned(self):
        res = self.as_admin().post(reverse('users'), self.payload())
        self.assertNotIn('password', res.data)

    def test_m1_03_faculty_and_students_cannot_create_accounts(self):
        self.assertEqual(self.as_faculty().post(reverse('users'), self.payload()).status_code, 403)
        self.assertEqual(self.as_student().post(reverse('users'), self.payload()).status_code, 403)

    def test_m1_03_anonymous_cannot_create_accounts(self):
        self.assertEqual(APIClient().post(reverse('users'), self.payload()).status_code, 401)

    def test_m1_03_duplicate_username_is_rejected(self):
        res = self.as_admin().post(reverse('users'), self.payload(username='fac1'))
        self.assertEqual(res.status_code, 400)

    def test_m1_03_duplicate_email_is_rejected_ignoring_case(self):
        res = self.as_admin().post(reverse('users'), self.payload(email='FAC1@T.EDU'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('email', res.data)

    def test_m1_03_weak_password_is_rejected(self):
        res = self.as_admin().post(reverse('users'), self.payload(password='123'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('password', res.data)

    def test_m1_03_invalid_email_is_rejected(self):
        res = self.as_admin().post(reverse('users'), self.payload(email='not-an-email'))
        self.assertEqual(res.status_code, 400)

    def test_m1_03_email_is_stored_lowercase(self):
        self.as_admin().post(reverse('users'), self.payload(email='MiXed@T.edu'))
        self.assertEqual(User.objects.get(username='newfac').email, 'mixed@t.edu')

    def test_m1_05_admin_accounts_cannot_be_created_through_the_api(self):
        res = self.as_admin().post(reverse('users'), self.payload(role='ADMIN'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('role', res.data)

    def test_m1_05_student_role_is_not_created_here(self):
        res = self.as_admin().post(reverse('users'), self.payload(role='STUDENT'))
        self.assertEqual(res.status_code, 400)

    def test_m1_05_role_is_required(self):
        data = self.payload()
        del data['role']
        self.assertEqual(self.as_admin().post(reverse('users'), data).status_code, 400)

    def test_m1_05_roles_are_admin_faculty_student(self):
        self.assertEqual(set(User.Role.values), {'ADMIN', 'FACULTY', 'STUDENT'})


class UserListTests(BaseAPITest):
    """M1-03/M1-12 admin user list, filters and statistics."""

    def test_admin_can_list_users(self):
        res = self.as_admin().get(reverse('users'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 3)

    def test_filter_by_role(self):
        res = self.as_admin().get(reverse('users'), {'role': 'FACULTY'})
        self.assertEqual([u['username'] for u in res.data['results']], ['fac1'])

    def test_search_by_name_username_or_email(self):
        for term in ('Sid', 'stu1', 'stu1@t.edu'):
            with self.subTest(term=term):
                res = self.as_admin().get(reverse('users'), {'search': term})
                self.assertEqual([u['username'] for u in res.data['results']], ['stu1'])

    def test_filter_by_status(self):
        self.admin_suspend(self.student_user)
        res = self.as_admin().get(reverse('users'), {'status': 'suspended'})
        self.assertEqual([u['username'] for u in res.data['results']], ['stu1'])

    def test_never_signed_in_filter(self):
        res = self.as_admin().get(reverse('users'), {'status': 'never'})
        self.assertEqual(res.data['count'], 3)
        APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})
        res = self.as_admin().get(reverse('users'), {'status': 'never'})
        self.assertEqual(res.data['count'], 2)

    def test_stats_count_users_by_role(self):
        res = self.as_admin().get(reverse('user-stats'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['total'], 3)
        by_role = {r['role']: r for r in res.data['by_role']}
        self.assertEqual(by_role['STUDENT']['total'], 1)
        self.assertEqual(by_role['FACULTY']['active'], 1)

    def test_non_admins_cannot_list_users_or_stats(self):
        for client in (self.as_faculty(), self.as_student()):
            self.assertEqual(client.get(reverse('users')).status_code, 403)
            self.assertEqual(client.get(reverse('user-stats')).status_code, 403)

    def admin_suspend(self, user):
        return self.as_admin().patch(
            reverse('user-status', args=[user.id]), {'status': 'SUSPENDED', 'status_reason': 'x'})


class RoleBasedAccessTests(BaseAPITest):
    """M1-06 Role-Based Access: modules are restricted by role."""

    def test_m1_06_student_cannot_open_admin_or_faculty_modules(self):
        client = self.as_student()
        for url in (reverse('users'), reverse('students'), reverse('departments'),
                    reverse('courses'), reverse('sections'), reverse('semesters'),
                    reverse('academic-years')):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_m1_06_faculty_can_read_but_not_write_academics(self):
        client = self.as_faculty()
        self.assertEqual(client.get(reverse('departments')).status_code, 200)
        self.assertEqual(client.post(reverse('departments'), {'name': 'X'}).status_code, 403)

    def test_m1_06_faculty_cannot_archive_students(self):
        res = self.as_faculty().post(reverse('student-archive', args=[self.student.id]))
        self.assertEqual(res.status_code, 403)

    def test_m1_06_student_can_only_read_own_record(self):
        self.assertEqual(self.as_student().get(reverse('student-me')).status_code, 200)

    def test_m1_06_admin_and_faculty_cannot_use_student_me(self):
        self.assertEqual(self.as_admin().get(reverse('student-me')).status_code, 403)
        self.assertEqual(self.as_faculty().get(reverse('student-me')).status_code, 403)

    def test_m1_06_unauthenticated_requests_are_rejected_everywhere(self):
        anon = APIClient()
        for url in (reverse('me'), reverse('users'), reverse('students'), reverse('departments')):
            with self.subTest(url=url):
                self.assertEqual(anon.get(url).status_code, 401)

    def test_m1_06_user_role_endpoint_reports_the_callers_role(self):
        res = self.as_faculty().get(reverse('user-role'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['role'], 'FACULTY')


class PasswordRecoveryTests(BaseAPITest):
    """M1-08 Forgot Password, M1-09 Reset Password."""

    def setUp(self):
        cache.clear()  # the forgot-password endpoint is rate limited per IP

    def request_reset(self, email='stu1@t.edu'):
        return APIClient().post(reverse('password-forgot'), {'email': email})

    def link_params(self):
        body = mail.outbox[-1].body
        return dict(re.findall(r'(uid|token)=([^&\s]+)', body))

    def test_m1_08_known_email_gets_a_reset_link(self):
        res = self.request_reset()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['stu1@t.edu'])
        self.assertIn('reset-password?uid=', mail.outbox[0].body)

    def test_m1_08_unknown_email_gets_the_same_answer_and_no_mail(self):
        known = self.request_reset()
        unknown = self.request_reset('nobody@t.edu')
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(known.data, unknown.data)  # never reveals who has an account
        self.assertEqual(len(mail.outbox), 1)

    def test_m1_08_email_lookup_ignores_case(self):
        self.request_reset('STU1@T.EDU')
        self.assertEqual(len(mail.outbox), 1)

    def test_m1_08_suspended_accounts_get_no_link(self):
        User.objects.filter(pk=self.student_user.pk).update(status='SUSPENDED', is_active=False)
        self.request_reset()
        self.assertEqual(len(mail.outbox), 0)

    def test_m1_08_invalid_email_is_rejected(self):
        self.assertEqual(self.request_reset('bad').status_code, 400)

    def test_m1_08_requests_are_rate_limited(self):
        codes = [self.request_reset().status_code for _ in range(7)]
        self.assertIn(429, codes)

    def test_m1_09_valid_link_verifies(self):
        self.request_reset()
        res = APIClient().post(reverse('password-verify'), self.link_params())
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['valid'])

    def test_m1_09_tampered_token_is_rejected(self):
        self.request_reset()
        params = self.link_params()
        params['token'] = 'abc-123'
        self.assertEqual(APIClient().post(reverse('password-verify'), params).status_code, 400)

    def test_m1_09_reset_sets_the_new_password(self):
        self.request_reset()
        res = APIClient().post(reverse('password-reset'), {**self.link_params(), 'new_password': 'Brand#New-9981'})
        self.assertEqual(res.status_code, 200)
        login = APIClient().post(reverse('login'), {'username': 'stu1', 'password': 'Brand#New-9981'})
        self.assertEqual(login.status_code, 200)
        old = APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})
        self.assertEqual(old.status_code, 401)

    def test_m1_09_a_link_can_only_be_used_once(self):
        self.request_reset()
        params = self.link_params()
        client = APIClient()
        self.assertEqual(client.post(reverse('password-reset'), {**params, 'new_password': 'Brand#New-9981'}).status_code, 200)
        again = client.post(reverse('password-reset'), {**params, 'new_password': 'Another#Pass-7712'})
        self.assertEqual(again.status_code, 400)

    def test_m1_09_weak_new_password_is_rejected(self):
        self.request_reset()
        res = APIClient().post(reverse('password-reset'), {**self.link_params(), 'new_password': '123'})
        self.assertEqual(res.status_code, 400)
        self.assertIn('new_password', res.data)

    def test_m1_09_bad_uid_is_rejected(self):
        res = APIClient().post(reverse('password-reset'), {'uid': 'zzz', 'token': 'x', 'new_password': PASSWORD})
        self.assertEqual(res.status_code, 400)


class ProfileTests(BaseAPITest):
    """M1-10 Profile Management, M1-11 Update Profile."""

    def test_m1_10_user_sees_own_profile(self):
        res = self.as_student().get(reverse('me'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['username'], 'stu1')
        self.assertEqual(res.data['role'], 'STUDENT')
        self.assertNotIn('password', res.data)

    def test_m1_10_each_user_gets_their_own_data(self):
        self.assertEqual(self.as_faculty().get(reverse('me')).data['username'], 'fac1')
        self.assertEqual(self.as_admin().get(reverse('me')).data['username'], 'admin1')

    def test_m1_11_user_can_update_name_and_email(self):
        res = self.as_student().patch(reverse('me'), {'first_name': 'Sidharth', 'email': 'sid.new@t.edu'})
        self.assertEqual(res.status_code, 200)
        user = User.objects.get(username='stu1')
        self.assertEqual((user.first_name, user.email), ('Sidharth', 'sid.new@t.edu'))

    def test_m1_11_role_status_and_username_cannot_be_changed(self):
        self.as_student().patch(reverse('me'), {'role': 'ADMIN', 'status': 'SUSPENDED', 'username': 'hacker'})
        user = User.objects.get(pk=self.student_user.pk)
        self.assertEqual((user.role, user.status, user.username), ('STUDENT', 'ACTIVE', 'stu1'))

    def test_m1_11_cannot_take_another_users_email(self):
        res = self.as_student().patch(reverse('me'), {'email': 'FAC1@t.edu'})
        self.assertEqual(res.status_code, 400)

    def test_m1_11_can_keep_own_email(self):
        res = self.as_student().patch(reverse('me'), {'email': 'stu1@t.edu'})
        self.assertEqual(res.status_code, 200)

    def test_m1_11_first_name_cannot_be_blank(self):
        self.assertEqual(self.as_student().patch(reverse('me'), {'first_name': ''}).status_code, 400)

    def test_m1_11_invalid_email_is_rejected(self):
        self.assertEqual(self.as_student().patch(reverse('me'), {'email': 'nope'}).status_code, 400)


class AccountStatusTests(BaseAPITest):
    """M1-12 Account Status: activate, deactivate, suspend."""

    def set_status(self, user, status, reason='', client=None):
        return (client or self.as_admin()).patch(
            reverse('user-status', args=[user.id]), {'status': status, 'status_reason': reason})

    def login(self):
        return APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})

    def test_m1_12_suspended_user_cannot_log_in_and_is_told_why(self):
        self.assertEqual(self.set_status(self.student_user, 'SUSPENDED', 'Fees unpaid').status_code, 200)
        res = self.login()
        self.assertEqual(res.status_code, 401)
        self.assertIn('suspended', str(res.data).lower())
        self.assertIn('Fees unpaid', str(res.data))

    def test_m1_12_deactivated_user_cannot_log_in(self):
        self.set_status(self.student_user, 'INACTIVE')
        res = self.login()
        self.assertEqual(res.status_code, 401)
        self.assertIn('deactivated', str(res.data).lower())

    def test_m1_12_reactivated_user_can_log_in_again(self):
        self.set_status(self.student_user, 'SUSPENDED', 'x')
        self.set_status(self.student_user, 'ACTIVE')
        self.assertEqual(self.login().status_code, 200)

    def test_m1_12_reason_is_cleared_when_reactivated(self):
        self.set_status(self.student_user, 'SUSPENDED', 'x')
        self.set_status(self.student_user, 'ACTIVE')
        self.assertEqual(User.objects.get(pk=self.student_user.pk).status_reason, '')

    def test_m1_12_is_active_follows_status(self):
        self.set_status(self.student_user, 'SUSPENDED')
        self.assertFalse(User.objects.get(pk=self.student_user.pk).is_active)
        self.set_status(self.student_user, 'ACTIVE')
        self.assertTrue(User.objects.get(pk=self.student_user.pk).is_active)

    def test_m1_12_wrong_password_on_suspended_account_does_not_reveal_it(self):
        self.set_status(self.student_user, 'SUSPENDED', 'x')
        res = APIClient().post(reverse('login'), {'username': 'stu1', 'password': 'wrong'})
        self.assertNotIn('suspended', str(res.data).lower())

    def test_m1_12_admin_cannot_change_own_status(self):
        res = self.set_status(self.admin, 'INACTIVE')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(User.objects.get(pk=self.admin.pk).status, 'ACTIVE')

    def test_m1_12_invalid_status_is_rejected(self):
        self.assertEqual(self.set_status(self.student_user, 'BANNED').status_code, 400)

    def test_m1_12_only_admins_can_change_status(self):
        self.assertEqual(self.set_status(self.student_user, 'SUSPENDED', client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.set_status(self.faculty, 'SUSPENDED', client=self.as_student()).status_code, 403)

    def test_m1_12_existing_token_stops_working_once_suspended(self):
        client = self.as_student()
        self.assertEqual(client.get(reverse('me')).status_code, 200)
        self.set_status(self.student_user, 'SUSPENDED')
        fresh = APIClient()
        fresh.credentials(HTTP_AUTHORIZATION='Bearer ' + self._token_for_suspended())
        self.assertEqual(fresh.get(reverse('me')).status_code, 401)

    def _token_for_suspended(self):
        from rest_framework_simplejwt.tokens import AccessToken
        return str(AccessToken.for_user(User.objects.get(pk=self.student_user.pk)))


class ChangePasswordTests(BaseAPITest):
    """M1-13 Change Password."""

    url = '/api/auth/me/password/'

    def change(self, current=PASSWORD, new='Brand#New-9981', client=None):
        return (client or self.as_student()).post(
            self.url, {'current_password': current, 'new_password': new})

    def test_m1_13_password_is_changed(self):
        self.assertEqual(self.change().status_code, 200)
        login = APIClient().post(reverse('login'), {'username': 'stu1', 'password': 'Brand#New-9981'})
        self.assertEqual(login.status_code, 200)

    def test_m1_13_old_password_stops_working(self):
        self.change()
        old = APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})
        self.assertEqual(old.status_code, 401)

    def test_m1_13_wrong_current_password_is_rejected(self):
        res = self.change(current='wrong')
        self.assertEqual(res.status_code, 400)
        self.assertIn('current_password', res.data)

    def test_m1_13_new_password_must_differ(self):
        res = self.change(new=PASSWORD)
        self.assertEqual(res.status_code, 400)
        self.assertIn('new_password', res.data)

    def test_m1_13_weak_new_password_is_rejected(self):
        res = self.change(new='12345678')
        self.assertEqual(res.status_code, 400)

    def test_m1_13_requires_login(self):
        self.assertEqual(self.change(client=APIClient()).status_code, 401)

    def test_m1_13_password_stays_hashed(self):
        self.change()
        self.assertNotIn('Brand#New-9981', User.objects.get(username='stu1').password)
