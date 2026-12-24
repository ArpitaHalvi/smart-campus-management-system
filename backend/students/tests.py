"""
Member 1, Module 2: Student Management (M1-14 to M1-25).

Run: python manage.py test students --settings=config.test_settings
"""
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, BaseAPITest
from students.models import Student

YEAR = timezone.now().year


class AddAndRegisterStudentTests(BaseAPITest):
    """M1-14 Add Student, M1-15 Student Registration, M1-22 Student ID Generation."""

    def register(self, client=None, **extra):
        return (client or self.as_admin()).post(reverse('students'), self.new_student_payload(**extra))

    def test_m1_14_admin_registers_a_student(self):
        res = self.register()
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['username'], 'newstu1')
        self.assertEqual(res.data['record_status'], 'ACTIVE')

    def test_m1_14_faculty_can_also_register(self):
        self.assertEqual(self.register(client=self.as_faculty()).status_code, 201)

    def test_m1_14_students_cannot_register_students(self):
        self.assertEqual(self.register(client=self.as_student()).status_code, 403)

    def test_m1_14_creates_a_login_account_with_the_student_role(self):
        self.register()
        user = User.objects.get(username='newstu1')
        self.assertEqual(user.role, 'STUDENT')
        self.assertTrue(user.check_password(PASSWORD))

    def test_m1_14_new_student_can_log_in(self):
        self.register()
        res = APIClient().post(reverse('login'), {'username': 'newstu1', 'password': PASSWORD})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['user']['role'], 'STUDENT')

    def test_m1_14_records_who_registered_the_student(self):
        self.register()
        self.assertEqual(Student.objects.get(user__username='newstu1').created_by, self.admin)

    def test_m1_14_required_fields(self):
        for missing in ('username', 'email', 'password', 'first_name'):
            payload = self.new_student_payload()
            del payload[missing]
            res = self.as_admin().post(reverse('students'), payload)
            self.assertEqual(res.status_code, 400, missing)
            self.assertIn(missing, res.data)

    def test_m1_14_duplicate_username_email_rejected(self):
        self.register()
        self.assertEqual(self.register(email='other@t.edu').status_code, 400)  # same username
        self.assertEqual(self.register(n=2, email='NEWSTU1@T.EDU').status_code, 400)  # same email

    def test_m1_14_weak_password_rejected(self):
        self.assertEqual(self.register(password='abc').status_code, 400)

    def test_m1_14_failed_registration_creates_no_account(self):
        before = User.objects.count()
        self.register(date_of_birth='2999-01-01')
        self.assertEqual(User.objects.count(), before)

    def test_m1_15_personal_and_academic_details_are_stored(self):
        res = self.register(date_of_birth='2007-03-04', gender='FEMALE', phone='+91 99999 11111',
                            address='1 Main Rd', guardian_name='G Rao', guardian_phone='+91 98888 22222',
                            admission_date='2026-08-01')
        self.assertEqual(res.status_code, 201)
        s = Student.objects.get(user__username='newstu1')
        self.assertEqual(s.date_of_birth, date(2007, 3, 4))
        self.assertEqual((s.gender, s.guardian_name), ('FEMALE', 'G Rao'))
        self.assertEqual((s.department, s.course, s.semester, s.section),
                         (self.dept, self.course, self.sem1, self.sec_a))
        self.assertEqual(res.data['course_name'], 'B.Tech')
        self.assertEqual(res.data['section_name'], 'A')
        self.assertEqual(res.data['semester_name'], 'Semester 1')

    def test_m1_15_date_of_birth_must_be_in_the_past(self):
        self.assertEqual(self.register(date_of_birth='2999-01-01').status_code, 400)

    def test_m1_15_year_of_study_must_be_1_to_8(self):
        for year in (0, 9):
            self.assertEqual(self.register(year_of_study=year).status_code, 400)

    def test_m1_15_gender_must_be_a_valid_choice(self):
        self.assertEqual(self.register(gender='ROBOT').status_code, 400)

    def test_m1_15_unknown_department_is_rejected(self):
        self.assertEqual(self.register(department=9999).status_code, 400)

    def test_m1_15_section_must_belong_to_the_chosen_course(self):
        res = self.register(section=self.sec_dip.id)  # Diploma section, B.Tech course
        self.assertEqual(res.status_code, 400)
        self.assertIn('section', res.data)

    def test_m1_15_section_must_match_the_chosen_semester(self):
        res = self.register(semester=self.sem2.id)  # section A is for semester 1
        self.assertEqual(res.status_code, 400)

    def test_m1_15_section_fills_in_course_and_semester(self):
        payload = self.new_student_payload()
        del payload['course'], payload['semester']
        res = self.as_admin().post(reverse('students'), payload)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['course_name'], 'B.Tech')
        self.assertEqual(res.data['semester_number'], 1)

    def test_m1_15_academic_fields_are_optional(self):
        res = self.as_admin().post(reverse('students'), {
            'username': 'bare', 'email': 'bare@t.edu', 'password': PASSWORD, 'first_name': 'Bare'})
        self.assertEqual(res.status_code, 201)

    def test_m1_22_ids_are_generated_in_sequence(self):
        first = self.register(n=1).data
        second = self.register(n=2).data
        self.assertEqual(first['enrollment_number'], f'SC{YEAR}0002')  # SC...0001 already exists
        self.assertEqual(second['enrollment_number'], f'SC{YEAR}0003')

    def test_m1_22_next_id_preview(self):
        res = self.as_admin().get(reverse('student-next-id'))
        self.assertEqual(res.data['enrollment_number'], f'SC{YEAR}0002')

    def test_m1_22_preview_does_not_reserve_the_id(self):
        self.as_admin().get(reverse('student-next-id'))
        self.assertEqual(self.register().data['enrollment_number'], f'SC{YEAR}0002')

    def test_m1_22_ids_are_unique(self):
        self.register(n=1)
        self.register(n=2)
        ids = list(Student.objects.values_list('enrollment_number', flat=True))
        self.assertEqual(len(ids), len(set(ids)))

    def test_m1_22_custom_id_is_accepted_and_uppercased(self):
        self.assertEqual(self.register(enrollment_number='abc123').data['enrollment_number'], 'ABC123')

    def test_m1_22_custom_id_clash_is_rejected_ignoring_case(self):
        res = self.register(enrollment_number=f'sc{YEAR}0001')
        self.assertEqual(res.status_code, 400)
        self.assertIn('enrollment_number', res.data)

    def test_m1_22_archived_students_do_not_free_their_ids(self):
        s = Student.objects.get(user__username='stu1')
        s.record_status = 'ARCHIVED'
        s.save()
        self.assertEqual(self.register().data['enrollment_number'], f'SC{YEAR}0002')

    def test_m1_22_hand_typed_higher_number_moves_the_sequence_on(self):
        Student.objects.create(user=User.objects.create_user('x', 'x@t.edu', PASSWORD, role='STUDENT'),
                               enrollment_number=f'SC{YEAR}0050')
        self.assertEqual(self.as_admin().get(reverse('student-next-id')).data['enrollment_number'], f'SC{YEAR}0051')


class ViewDetailProfileTests(BaseAPITest):
    """M1-16 View Students, M1-17 Student Details, M1-23 Student Profile."""

    def make_students(self, count):
        for n in range(count):
            self.as_admin().post(reverse('students'), self.new_student_payload(n=n + 10))

    def test_m1_16_admin_and_faculty_can_list(self):
        for client in (self.as_admin(), self.as_faculty()):
            res = client.get(reverse('students'))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['count'], 1)

    def test_m1_16_students_cannot_list(self):
        self.assertEqual(self.as_student().get(reverse('students')).status_code, 403)

    def test_m1_16_list_is_paginated(self):
        self.make_students(12)
        page1 = self.as_admin().get(reverse('students')).data
        self.assertEqual(page1['count'], 13)
        self.assertEqual(len(page1['results']), 10)
        self.assertTrue(page1['next'])
        page2 = self.as_admin().get(reverse('students'), {'page': 2}).data
        self.assertEqual(len(page2['results']), 3)

    def test_m1_16_pages_do_not_repeat_students(self):
        self.make_students(12)
        ids = []
        for page in (1, 2):
            ids += [s['id'] for s in self.as_admin().get(reverse('students'), {'page': page}).data['results']]
        self.assertEqual(len(ids), len(set(ids)))

    def test_m1_16_empty_list_is_handled(self):
        Student.objects.all().delete()
        res = self.as_admin().get(reverse('students'))
        self.assertEqual((res.status_code, res.data['count'], res.data['results']), (200, 0, []))

    def test_m1_16_archived_students_are_hidden_by_default(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        self.assertEqual(self.as_admin().get(reverse('students')).data['count'], 0)

    def test_m1_17_complete_profile(self):
        res = self.as_admin().get(reverse('student-detail', args=[self.student.id]))
        self.assertEqual(res.status_code, 200)
        for key in ('username', 'email', 'first_name', 'enrollment_number', 'gender', 'phone',
                    'department_name', 'course_name', 'section_name', 'semester_name',
                    'academic_year_name', 'record_status', 'account_status'):
            self.assertIn(key, res.data)
        self.assertEqual(res.data['academic_year_name'], '2026-27')
        self.assertNotIn('password', res.data)

    def test_m1_17_unknown_student_is_404(self):
        self.assertEqual(self.as_admin().get(reverse('student-detail', args=[99999])).status_code, 404)

    def test_m1_17_students_cannot_open_other_profiles(self):
        res = self.as_student().get(reverse('student-detail', args=[self.student.id]))
        self.assertEqual(res.status_code, 403)

    def test_m1_23_student_sees_own_profile(self):
        res = self.as_student().get(reverse('student-me'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['enrollment_number'], 'SC20260001')
        self.assertEqual(res.data['department_name'], 'Computer Science')
        self.assertEqual(res.data['semester_name'], 'Semester 1')

    def test_m1_23_student_without_a_record_gets_404(self):
        user = User.objects.create_user('norecord', 'nr@t.edu', PASSWORD, role='STUDENT')
        res = self.client_for(user).get(reverse('student-me'))
        self.assertEqual(res.status_code, 404)

    def test_m1_23_student_me_is_read_only(self):
        res = self.as_student().patch(reverse('student-me'), {'phone': '1'})
        self.assertEqual(res.status_code, 405)


class UpdateAndArchiveTests(BaseAPITest):
    """M1-18 Update Student, M1-19 Delete/Deactivate Student."""

    def patch(self, data, client=None, student=None):
        return (client or self.as_admin()).patch(
            reverse('student-detail', args=[(student or self.student).id]), data)

    def test_m1_18_edit_personal_details(self):
        res = self.patch({'phone': '+91 91111 22222', 'address': 'New address', 'guardian_name': 'Gee'})
        self.assertEqual(res.status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual((self.student.phone, self.student.address), ('+91 91111 22222', 'New address'))

    def test_m1_18_edit_account_name_and_email(self):
        res = self.patch({'first_name': 'Siddharth', 'last_name': 'R', 'email': 'sid2@t.edu'})
        self.assertEqual(res.status_code, 200)
        self.student_user.refresh_from_db()
        self.assertEqual((self.student_user.first_name, self.student_user.email), ('Siddharth', 'sid2@t.edu'))
        self.assertEqual(res.data['first_name'], 'Siddharth')

    def test_m1_18_faculty_can_edit(self):
        self.assertEqual(self.patch({'phone': '5'}, client=self.as_faculty()).status_code, 200)

    def test_m1_18_students_cannot_edit(self):
        self.assertEqual(self.patch({'phone': '5'}, client=self.as_student()).status_code, 403)

    def test_m1_18_email_must_be_unique(self):
        self.assertEqual(self.patch({'email': 'fac1@t.edu'}).status_code, 400)

    def test_m1_18_first_name_cannot_be_blank(self):
        self.assertEqual(self.patch({'first_name': '  '}).status_code, 400)

    def test_m1_18_enrollment_number_can_be_changed_but_stays_unique(self):
        other = self.as_admin().post(reverse('students'), self.new_student_payload()).data
        self.assertEqual(self.patch({'enrollment_number': 'new-77'}).status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual(self.student.enrollment_number, 'NEW-77')
        self.assertEqual(self.patch({'enrollment_number': other['enrollment_number']}).status_code, 400)

    def test_m1_18_academic_consistency_is_enforced_on_edit(self):
        res = self.patch({'course': self.course2.id})  # section A is a B.Tech section
        self.assertEqual(res.status_code, 400)

    def test_m1_18_moving_section_updates_the_profile(self):
        res = self.patch({'section': self.sec_b.id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['section_name'], 'B')

    def test_m1_18_username_and_password_are_not_editable_here(self):
        self.patch({'username': 'changed', 'password': 'Whatever#1234'})
        self.student_user.refresh_from_db()
        self.assertEqual(self.student_user.username, 'stu1')
        self.assertTrue(self.student_user.check_password(PASSWORD))

    def test_m1_18_delete_is_not_allowed(self):
        res = self.as_admin().delete(reverse('student-detail', args=[self.student.id]))
        self.assertEqual(res.status_code, 405)

    def test_m1_19_archive_hides_the_record_and_switches_off_the_account(self):
        res = self.as_admin().post(reverse('student-archive', args=[self.student.id]), {'reason': 'Graduated'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['record_status'], 'ARCHIVED')
        self.student.refresh_from_db()
        self.student_user.refresh_from_db()
        self.assertEqual(self.student.archive_reason, 'Graduated')
        self.assertIsNotNone(self.student.archived_at)
        self.assertEqual(self.student_user.status, 'INACTIVE')
        self.assertFalse(self.student_user.is_active)

    def test_m1_19_archived_student_cannot_log_in(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        res = APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})
        self.assertEqual(res.status_code, 401)

    def test_m1_19_nothing_is_deleted(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        self.assertTrue(Student.objects.filter(pk=self.student.id).exists())
        self.assertTrue(User.objects.filter(pk=self.student_user.id).exists())

    def test_m1_19_archiving_twice_is_rejected(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        res = self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        self.assertEqual(res.status_code, 400)

    def test_m1_19_reason_is_optional(self):
        res = self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        self.assertEqual(res.status_code, 200)

    def test_m1_19_restore_reverses_it(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]), {'reason': 'x'})
        res = self.as_admin().post(reverse('student-restore', args=[self.student.id]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['record_status'], 'ACTIVE')
        self.student.refresh_from_db()
        self.student_user.refresh_from_db()
        self.assertIsNone(self.student.archived_at)
        self.assertEqual(self.student.archive_reason, '')
        self.assertTrue(self.student_user.is_active)
        login = APIClient().post(reverse('login'), {'username': 'stu1', 'password': PASSWORD})
        self.assertEqual(login.status_code, 200)

    def test_m1_19_restoring_an_active_student_is_rejected(self):
        self.assertEqual(self.as_admin().post(reverse('student-restore', args=[self.student.id])).status_code, 400)

    def test_m1_19_only_admins_archive_or_restore(self):
        for client in (self.as_faculty(), self.as_student()):
            self.assertEqual(client.post(reverse('student-archive', args=[self.student.id])).status_code, 403)
            self.assertEqual(client.post(reverse('student-restore', args=[self.student.id])).status_code, 403)

    def test_m1_19_archived_records_are_listed_with_record_filter(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        res = self.as_admin().get(reverse('students'), {'record': 'archived'})
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(self.as_admin().get(reverse('students'), {'record': 'all'}).data['count'], 1)

    def test_m1_19_archived_student_is_skipped_by_enrollment(self):
        self.as_admin().post(reverse('student-archive', args=[self.student.id]))
        res = self.as_admin().post(reverse('student-enroll'),
                                   {'student_ids': [self.student.id], 'year_of_study': 3})
        self.assertEqual((res.data['updated'], res.data['skipped_archived']), (0, 1))


class SearchAndFilterTests(BaseAPITest):
    """M1-20 Search Students, M1-21 Filter Students."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from accounts.models import User as U

        def add(username, first, last, dept, course, sem, section, year):
            user = U.objects.create_user(username, f'{username}@t.edu', PASSWORD,
                                         first_name=first, last_name=last, role='STUDENT')
            return Student.objects.create(user=user, enrollment_number=f'SC2026{username[-2:]}',
                                          department=dept, course=course, semester=sem,
                                          section=section, year_of_study=year)

        add('asha01', 'Asha', 'Menon', cls.dept, cls.course, cls.sem1, cls.sec_b, 2)
        add('vikram02', 'Vikram', 'Rao', cls.dept2, cls.course2, cls.sem1, cls.sec_dip, 1)
        add('meera03', 'Meera', 'Nair', cls.dept, cls.course, cls.sem2, None, 3)

    def names(self, **params):
        res = self.as_admin().get(reverse('students'), params)
        self.assertEqual(res.status_code, 200)
        return sorted(s['username'] for s in res.data['results'])

    def test_m1_20_search_by_first_name(self):
        self.assertEqual(self.names(search='Asha'), ['asha01'])

    def test_m1_20_search_by_last_name(self):
        self.assertEqual(self.names(search='Nair'), ['meera03'])

    def test_m1_20_search_by_email(self):
        self.assertEqual(self.names(search='vikram02@t.edu'), ['vikram02'])

    def test_m1_20_search_by_student_id(self):
        self.assertEqual(self.names(search='SC20260001'), ['stu1'])

    def test_m1_20_search_is_case_insensitive(self):
        self.assertEqual(self.names(search='aSHa'), ['asha01'])

    def test_m1_20_search_by_course_or_department(self):
        self.assertEqual(self.names(search='Diploma'), ['vikram02'])
        self.assertEqual(self.names(search='Mechanical'), ['vikram02'])

    def test_m1_20_search_with_no_match_is_empty(self):
        self.assertEqual(self.names(search='zzzz'), [])

    def test_m1_20_search_matches_part_of_a_name(self):
        self.assertEqual(self.names(search='ikra'), ['vikram02'])

    def test_m1_21_filter_by_department(self):
        self.assertEqual(self.names(department=self.dept2.id), ['vikram02'])

    def test_m1_21_filter_by_course(self):
        self.assertEqual(self.names(course=self.course.id), ['asha01', 'meera03', 'stu1'])

    def test_m1_21_filter_by_year(self):
        self.assertEqual(self.names(year=2), ['asha01'])

    def test_m1_21_filter_by_semester_number(self):
        self.assertEqual(self.names(semester=2), ['meera03'])

    def test_m1_21_filter_by_section_name_ignores_case(self):
        self.assertEqual(self.names(section='b'), ['asha01'])

    def test_m1_21_filters_combine(self):
        self.assertEqual(self.names(department=self.dept.id, year=1), ['stu1'])
        self.assertEqual(self.names(department=self.dept.id, semester=1, section='A'), ['stu1'])

    def test_m1_21_search_and_filter_combine(self):
        self.assertEqual(self.names(search='Asha', department=self.dept2.id), [])

    def test_m1_21_junk_filter_values_are_ignored(self):
        self.assertEqual(len(self.names(department='abc', year='x')), 4)

    def test_m1_21_filter_options_for_the_dropdowns(self):
        res = self.as_admin().get(reverse('student-filter-options'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(sorted(d['name'] for d in res.data['departments']), ['Computer Science', 'Mechanical'])
        self.assertEqual(res.data['sections'], ['A', 'B'])

    def test_m1_21_filter_options_not_for_students(self):
        self.assertEqual(self.as_student().get(reverse('student-filter-options')).status_code, 403)


CSV_HEADER = 'first_name,last_name,email,student_id,department,course,year_of_study,semester,section\n'


def csv_file(text, name='students.csv'):
    return SimpleUploadedFile(name, text.encode('utf-8'), content_type='text/csv')


class BulkImportTests(BaseAPITest):
    """M1-24 Bulk Student Import."""

    def upload(self, text, dry_run=False, client=None):
        url = reverse('student-import') + ('?dry_run=true' if dry_run else '')
        return (client or self.as_admin()).post(url, {'file': csv_file(text)}, format='multipart')

    GOOD = CSV_HEADER + (
        'Ravi,Kumar,ravi.k@t.edu,,Computer Science,B.Tech,1,1,A\n'
        'Sita,Devi,sita.d@t.edu,,Computer Science,B.Tech,1,1,B\n')

    def test_m1_24_template_download(self):
        res = self.as_admin().get(reverse('student-import-template'))
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/csv', res['Content-Type'])
        self.assertIn('first_name', res.content.decode('utf-8-sig'))

    def test_m1_24_imports_valid_rows(self):
        res = self.upload(self.GOOD)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['summary'], {'total': 2, 'valid': 2, 'invalid': 0})
        self.assertEqual(len(res.data['created']), 2)
        self.assertEqual(Student.objects.count(), 3)

    def test_m1_24_imported_students_can_log_in_with_the_generated_password(self):
        res = self.upload(self.GOOD)
        row = res.data['created'][0]
        creds = {k: v for k, v in row.items() if k in ('username', 'password')}
        login = APIClient().post(reverse('login'), creds)
        self.assertEqual(login.status_code, 200)

    def test_m1_24_imported_students_get_unique_ids_and_links(self):
        self.upload(self.GOOD)
        ravi = Student.objects.get(user__email='ravi.k@t.edu')
        self.assertTrue(ravi.enrollment_number.startswith(f'SC{YEAR}'))
        self.assertEqual((ravi.department, ravi.course, ravi.semester, ravi.section),
                         (self.dept, self.course, self.sem1, self.sec_a))

    def test_m1_24_dry_run_creates_nothing(self):
        res = self.upload(self.GOOD, dry_run=True)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['summary']['valid'], 2)
        self.assertEqual(Student.objects.count(), 1)

    def test_m1_24_invalid_rows_are_skipped_and_listed(self):
        text = self.GOOD + 'Bad,Row,not-an-email,,Computer Science,B.Tech,1,1,A\n'
        res = self.upload(text)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['summary'], {'total': 3, 'valid': 2, 'invalid': 1})
        bad = [r for r in res.data['rows'] if not r['ok']][0]
        self.assertIn('email', bad['errors'])
        self.assertEqual(Student.objects.count(), 3)

    def test_m1_24_all_invalid_rows_import_nothing(self):
        res = self.upload(CSV_HEADER + 'A,B,bad-email,,,,,,\n')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Student.objects.count(), 1)

    def test_m1_24_duplicate_email_in_database_is_flagged(self):
        res = self.upload(CSV_HEADER + 'Dup,Licate,stu1@t.edu,,,,,,\n', dry_run=True)
        self.assertEqual(res.data['summary']['invalid'], 1)

    def test_m1_24_duplicate_email_within_the_file_is_flagged(self):
        text = CSV_HEADER + 'A,One,same@t.edu,,,,,,\nB,Two,same@t.edu,,,,,,\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['summary'], {'total': 2, 'valid': 1, 'invalid': 1})

    def test_m1_24_unknown_department_or_course_is_flagged(self):
        text = CSV_HEADER + 'A,One,a1@t.edu,,Astrology,B.Tech,1,1,A\nB,Two,b2@t.edu,,Computer Science,Wizardry,1,1,A\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['summary']['invalid'], 2)

    def test_m1_24_unknown_section_is_flagged(self):
        res = self.upload(CSV_HEADER + 'A,One,a1@t.edu,,Computer Science,B.Tech,1,1,Q\n', dry_run=True)
        self.assertEqual(res.data['summary']['invalid'], 1)

    def test_m1_24_missing_required_column_is_rejected(self):
        res = self.upload('first_name,last_name\nA,B\n')
        self.assertEqual(res.status_code, 400)
        self.assertIn('email', res.data['detail'])

    def test_m1_24_no_file_is_rejected(self):
        res = self.as_admin().post(reverse('student-import'), {}, format='multipart')
        self.assertEqual(res.status_code, 400)

    def test_m1_24_empty_and_header_only_files_are_rejected(self):
        self.assertEqual(self.upload('').status_code, 400)
        self.assertEqual(self.upload(CSV_HEADER).status_code, 400)

    def test_m1_24_non_utf8_file_is_rejected(self):
        bad = SimpleUploadedFile('s.csv', 'é'.encode('latin-1') + b',x\n', content_type='text/csv')
        res = self.as_admin().post(reverse('student-import'), {'file': bad}, format='multipart')
        self.assertEqual(res.status_code, 400)

    def test_m1_24_semicolon_separated_files_work(self):
        res = self.upload(self.GOOD.replace(',', ';'), dry_run=True)
        self.assertEqual(res.data['summary']['valid'], 2)

    def test_m1_24_column_headings_are_forgiving(self):
        text = 'First Name,Last Name,E-mail\nZed,Zee,zed@t.edu\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['summary']['valid'], 1)

    def test_m1_24_dates_in_several_formats(self):
        text = CSV_HEADER.strip() + ',date_of_birth\nZed,Zee,zed@t.edu,,,,,,,14/05/2008\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['summary']['valid'], 1)

    def test_m1_24_bad_date_is_flagged(self):
        text = CSV_HEADER.strip() + ',date_of_birth\nZed,Zee,zed@t.edu,,,,,,,not-a-date\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['summary']['invalid'], 1)

    def test_m1_24_unknown_columns_are_ignored_not_fatal(self):
        text = 'first_name,email,favourite_colour\nZed,zed@t.edu,blue\n'
        res = self.upload(text, dry_run=True)
        self.assertEqual(res.data['ignored_columns'], ['favourite_colour'])
        self.assertEqual(res.data['summary']['valid'], 1)

    def test_m1_24_blank_lines_are_skipped(self):
        res = self.upload(CSV_HEADER + '\n\nZed,Zee,zed@t.edu,,,,,,\n\n', dry_run=True)
        self.assertEqual(res.data['summary']['total'], 1)

    def test_m1_24_file_over_1mb_is_rejected(self):
        big = CSV_HEADER + ('x' * 1_100_000)
        self.assertEqual(self.upload(big).status_code, 400)

    def test_m1_24_import_is_for_admin_and_faculty_only(self):
        self.assertEqual(self.upload(self.GOOD, client=self.as_faculty()).status_code, 201)
        self.assertEqual(self.upload(self.GOOD, client=self.as_student()).status_code, 403)


class EnrollmentTests(BaseAPITest):
    """M1-25 Student Enrollment: assign departments, semesters and sections."""

    def enroll(self, data, client=None):
        return (client or self.as_admin()).post(reverse('student-enroll'), data)

    def setUp(self):
        self.s2 = Student.objects.get(
            pk=self.as_admin().post(reverse('students'), {
                'username': 'loose', 'email': 'loose@t.edu', 'password': PASSWORD, 'first_name': 'Loose'}).data['id'])

    def test_m1_25_assign_by_student_ids(self):
        res = self.enroll({'student_ids': [self.s2.id], 'department': self.dept.id, 'year_of_study': 2})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['updated'], 1)
        self.s2.refresh_from_db()
        self.assertEqual((self.s2.department, self.s2.year_of_study), (self.dept, 2))

    def test_m1_25_assign_by_filters(self):
        res = self.enroll({'filters': {'department': ''}, 'year_of_study': 4})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['updated'], 2)

    def test_m1_25_section_brings_its_course_and_semester(self):
        self.enroll({'student_ids': [self.s2.id], 'section': self.sec_b.id})
        self.s2.refresh_from_db()
        self.assertEqual((self.s2.course, self.s2.semester, self.s2.section), (self.course, self.sem1, self.sec_b))

    def test_m1_25_only_fields_sent_are_changed(self):
        self.enroll({'student_ids': [self.student.id], 'year_of_study': 3})
        self.student.refresh_from_db()
        self.assertEqual((self.student.department, self.student.section, self.student.year_of_study),
                         (self.dept, self.sec_a, 3))

    def test_m1_25_section_of_another_course_is_refused(self):
        res = self.enroll({'student_ids': [self.student.id], 'section': self.sec_dip.id})
        self.assertEqual(res.status_code, 400)
        self.student.refresh_from_db()
        self.assertEqual(self.student.section, self.sec_a)  # nothing changed

    def test_m1_25_section_of_another_semester_is_refused(self):
        sec2 = Section.objects.create(course=self.course, semester=self.sem2, name='Z')
        res = self.enroll({'student_ids': [self.student.id], 'section': sec2.id})
        self.assertEqual(res.status_code, 400)

    def test_m1_25_conflicting_course_and_section_is_refused(self):
        res = self.enroll({'student_ids': [self.s2.id], 'course': self.course2.id, 'section': self.sec_a.id})
        self.assertEqual(res.status_code, 400)

    def test_m1_25_must_choose_something_to_assign(self):
        self.assertEqual(self.enroll({'student_ids': [self.s2.id]}).status_code, 400)

    def test_m1_25_must_name_the_students_one_way(self):
        self.assertEqual(self.enroll({'year_of_study': 2}).status_code, 400)
        res = self.enroll({'student_ids': [1], 'filters': {}, 'year_of_study': 2})
        self.assertEqual(res.status_code, 400)

    def test_m1_25_unknown_ids_are_ignored(self):
        res = self.enroll({'student_ids': [99999], 'year_of_study': 2})
        self.assertEqual(res.data['updated'], 0)

    def test_m1_25_year_range(self):
        self.assertEqual(self.enroll({'student_ids': [self.s2.id], 'year_of_study': 9}).status_code, 400)

    def test_m1_25_unknown_department_is_refused(self):
        self.assertEqual(self.enroll({'student_ids': [self.s2.id], 'department': 9999}).status_code, 400)

    def test_m1_25_faculty_can_enroll_students_cannot(self):
        self.assertEqual(self.enroll({'student_ids': [self.s2.id], 'year_of_study': 2}, client=self.as_faculty()).status_code, 200)
        self.assertEqual(self.enroll({'student_ids': [self.s2.id], 'year_of_study': 2}, client=self.as_student()).status_code, 403)

    def test_m1_25_enrollment_updates_the_timestamp(self):
        before = Student.objects.get(pk=self.s2.pk).updated_at
        self.enroll({'student_ids': [self.s2.id], 'year_of_study': 2})
        self.assertGreater(Student.objects.get(pk=self.s2.pk).updated_at, before)


from academics.models import Section  # noqa: E402  (used by the enrollment tests above)
