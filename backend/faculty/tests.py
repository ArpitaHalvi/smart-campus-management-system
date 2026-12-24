"""
Member 2, Module 1: Faculty Management (M2-01 to M2-12).

Run: python manage.py test faculty --settings=config.test_settings
"""
import warnings

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from faculty.models import Faculty
from subjects.models import Subject, SubjectAllocation


class FacultyBase(FacultyOpsBase):
    def new_user(self, username=None, **extra):
        self._n = getattr(self, '_n', 0) + 1
        username = username or f'newfac{self._n}'
        return User.objects.create_user(username, f'{username}@t.edu', PASSWORD,
                                        first_name='New', last_name='Faculty',
                                        role=extra.pop('role', 'FACULTY'), **extra)

    def payload(self, user=None, **extra):
        user = user or self.new_user()
        return {'user': user.id, 'employee_id': 'F100', 'department': self.dept.id,
                'designation': 'Assistant Professor', **extra}


class AddFacultyTests(FacultyBase):
    """M2-01 Add Faculty, M2-02 Faculty Registration."""

    def create(self, client=None, **extra):
        return (client or self.as_admin()).post(reverse('faculty-list'), self.payload(**extra))

    def test_m2_01_admin_adds_a_faculty_record(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['employee_id'], 'F100')
        self.assertEqual(res.data['user_details']['first_name'], 'New')
        self.assertEqual(res.data['department_details']['name'], 'Computer Science')

    def test_m2_01_only_admins_can_add(self):
        self.assertEqual(self.create(client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.create(client=self.as_student()).status_code, 403)
        self.assertEqual(self.create(client=APIClient()).status_code, 401)

    def test_m2_01_linked_to_the_common_user_account(self):
        res = self.create()
        self.assertEqual(Faculty.objects.get(pk=res.data['id']).user.username, 'newfac1')

    def test_m2_01_the_account_must_be_a_faculty_account(self):
        student = self.new_user('stu9', role='STUDENT')
        res = self.create(user=student)
        self.assertEqual(res.status_code, 400)
        self.assertIn('user', res.data)

    def test_m2_01_admin_accounts_cannot_be_used(self):
        res = self.create(user=self.new_user('adm9', role='ADMIN'))
        self.assertEqual(res.status_code, 400)

    def test_m2_01_suspended_account_cannot_be_used(self):
        user = self.new_user('sus9', status='SUSPENDED')
        self.assertEqual(self.create(user=user).status_code, 400)

    def test_m2_01_one_record_per_account(self):
        res = self.create(user=self.faculty)  # fac1 already has F1
        self.assertEqual(res.status_code, 400)

    def test_m2_01_employee_id_must_be_unique(self):
        res = self.create(employee_id='F1')
        self.assertEqual(res.status_code, 400)
        self.assertIn('employee_id', res.data)

    def test_m2_01_required_fields(self):
        for missing in ('user', 'department', 'designation'):
            data = self.payload(user=self.new_user(f'u_{missing}'))
            del data[missing]
            res = self.as_admin().post(reverse('faculty-list'), data)
            self.assertEqual(res.status_code, 400, missing)
            self.assertIn(missing, res.data)

    def test_m2_01_unknown_department_is_rejected(self):
        self.assertEqual(self.create(department=9999).status_code, 400)

    def test_m2_02_personal_and_professional_details_are_stored(self):
        res = self.create(qualification='PhD', specialization='Databases', phone='+91 90000 12345',
                          joining_date='2020-07-01')
        self.assertEqual(res.status_code, 201)
        f = Faculty.objects.get(pk=res.data['id'])
        self.assertEqual((f.qualification, f.specialization, f.phone), ('PhD', 'Databases', '+91 90000 12345'))
        self.assertEqual(str(f.joining_date), '2020-07-01')
        self.assertTrue(f.is_active)

    def test_m2_02_optional_details_can_be_left_out(self):
        self.assertEqual(self.create().status_code, 201)

    def test_m2_02_bad_date_is_rejected(self):
        self.assertEqual(self.create(joining_date='not-a-date').status_code, 400)


class IdGenerationTests(FacultyBase):
    """M2-09 Faculty ID Generation."""

    def blank(self, **extra):
        data = self.payload(**extra)
        del data['employee_id']
        return self.as_admin().post(reverse('faculty-list'), data)

    def test_m2_09_an_id_is_generated_when_left_out(self):
        res = self.blank()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['employee_id'], 'F003')  # F1 and F2 already exist

    def test_m2_09_a_blank_id_is_treated_as_left_out(self):
        res = self.as_admin().post(reverse('faculty-list'), self.payload(employee_id=''))
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['employee_id'], 'F003')

    def test_m2_09_ids_keep_counting_up(self):
        self.assertEqual(self.blank().data['employee_id'], 'F003')
        self.assertEqual(self.blank().data['employee_id'], 'F004')

    def test_m2_09_generated_ids_are_unique(self):
        for _ in range(4):
            self.blank()
        ids = list(Faculty.objects.values_list('employee_id', flat=True))
        self.assertEqual(len(ids), len(set(ids)))

    def test_m2_09_a_hand_typed_number_moves_the_sequence_on(self):
        self.as_admin().post(reverse('faculty-list'), self.payload(employee_id='F050'))
        self.assertEqual(self.blank().data['employee_id'], 'F051')

    def test_m2_09_ids_in_other_styles_do_not_confuse_it(self):
        self.as_admin().post(reverse('faculty-list'), self.payload(employee_id='101'))
        self.assertEqual(self.blank().data['employee_id'], 'F003')

    def test_m2_09_a_typed_id_is_kept_and_uppercased(self):
        res = self.as_admin().post(reverse('faculty-list'), self.payload(employee_id='abc9'))
        self.assertEqual(res.data['employee_id'], 'ABC9')

    def test_m2_09_a_typed_id_clash_is_rejected_ignoring_case(self):
        res = self.as_admin().post(reverse('faculty-list'), self.payload(employee_id='f1'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('employee_id', res.data)

    def test_m2_09_the_id_cannot_be_blanked_on_edit(self):
        res = self.as_admin().patch(reverse('faculty-detail', args=[self.fac.id]), {'employee_id': ''})
        self.assertEqual(res.status_code, 400)

    def test_m2_09_next_id_preview_does_not_reserve_the_id(self):
        client = self.as_admin()
        self.assertEqual(client.get(reverse('faculty-next-id')).data['employee_id'], 'F003')
        self.assertEqual(client.get(reverse('faculty-next-id')).data['employee_id'], 'F003')
        self.assertEqual(self.blank().data['employee_id'], 'F003')

    def test_m2_09_next_id_preview_is_admin_only(self):
        self.assertEqual(self.as_faculty().get(reverse('faculty-next-id')).status_code, 403)
        self.assertEqual(self.as_student().get(reverse('faculty-next-id')).status_code, 403)


class ViewFacultyTests(FacultyBase):
    """M2-03 View Faculty, M2-04 Faculty Profile."""

    def test_m2_03_admin_and_faculty_can_list(self):
        for client in (self.as_admin(), self.as_faculty()):
            res = client.get(reverse('faculty-list'))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['count'], 2)

    def test_m2_03_students_and_anonymous_cannot(self):
        self.assertEqual(self.as_student().get(reverse('faculty-list')).status_code, 403)
        self.assertEqual(APIClient().get(reverse('faculty-list')).status_code, 401)

    def test_m2_03_list_is_paginated_without_repeats(self):
        for n in range(12):
            Faculty.objects.create(user=self.new_user(f'p{n}'), employee_id=f'P{n:02d}',
                                   department=self.dept, designation='Lecturer')
        seen = []
        for page in (1, 2):
            res = self.as_admin().get(reverse('faculty-list'), {'page': page})
            seen += [f['id'] for f in res.data['results']]
        self.assertEqual(len(seen), 14)
        self.assertEqual(len(set(seen)), 14)

    def test_m2_03_list_has_a_defined_order(self):
        """Pagination needs an ordered queryset or pages can repeat or skip rows."""
        from rest_framework.pagination import PageNumberPagination  # noqa: F401
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            res = self.as_admin().get(reverse('faculty-list'))
        self.assertEqual(res.status_code, 200)

    def test_m2_03_page_size_can_be_raised_for_dropdowns(self):
        res = self.as_admin().get(reverse('faculty-list'), {'page_size': 100})
        self.assertEqual(res.status_code, 200)

    def test_m2_04_profile_shows_user_and_department(self):
        res = self.as_admin().get(reverse('faculty-detail', args=[self.fac.id]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['employee_id'], 'F1')
        self.assertEqual(res.data['user_details']['email'], 'fac1@t.edu')
        self.assertEqual(res.data['department_details']['code'], 'CSE')
        self.assertNotIn('password', str(res.data))

    def test_m2_04_faculty_can_open_a_profile_students_cannot(self):
        self.assertEqual(self.as_faculty().get(reverse('faculty-detail', args=[self.fac2.id])).status_code, 200)
        self.assertEqual(self.as_student().get(reverse('faculty-detail', args=[self.fac.id])).status_code, 403)

    def test_m2_04_unknown_profile_is_404(self):
        self.assertEqual(self.as_admin().get(reverse('faculty-detail', args=[9999])).status_code, 404)


class UpdateAndDeactivateTests(FacultyBase):
    """M2-05 Update Faculty, M2-06 Deactivate Faculty."""

    def patch(self, data, client=None, faculty=None):
        return (client or self.as_admin()).patch(
            reverse('faculty-detail', args=[(faculty or self.fac).id]), data)

    def test_m2_05_admin_edits_details(self):
        res = self.patch({'designation': 'Head of Department', 'qualification': 'PhD', 'phone': '+91 1'})
        self.assertEqual(res.status_code, 200)
        self.fac.refresh_from_db()
        self.assertEqual((self.fac.designation, self.fac.qualification), ('Head of Department', 'PhD'))

    def test_m2_05_move_to_another_department(self):
        self.assertEqual(self.patch({'department': self.dept2.id}).data['department_details']['name'], 'Mechanical')

    def test_m2_05_employee_id_stays_unique(self):
        self.assertEqual(self.patch({'employee_id': 'F2'}).status_code, 400)

    def test_m2_05_only_admins_can_edit(self):
        self.assertEqual(self.patch({'phone': '1'}, client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.patch({'phone': '1'}, client=self.as_student()).status_code, 403)

    def test_m2_05_records_cannot_be_deleted(self):
        res = self.as_admin().delete(reverse('faculty-detail', args=[self.fac.id]))
        self.assertEqual(res.status_code, 405)

    def test_m2_05_blank_designation_is_rejected(self):
        self.assertEqual(self.patch({'designation': ''}).status_code, 400)

    def test_m2_06_admin_deactivates_and_reactivates(self):
        self.assertFalse(self.patch({'is_active': False}).data['is_active'])
        self.fac.refresh_from_db()
        self.assertFalse(self.fac.is_active)
        self.assertTrue(self.patch({'is_active': True}).data['is_active'])

    def test_m2_06_inactive_faculty_cannot_be_allocated_subjects(self):
        self.patch({'is_active': False}, faculty=self.fac2)
        res = self.as_admin().post(reverse('subject-allocation-list'),
                                   {'subject': self.maths.id, 'faculty': self.fac2.id})
        self.assertEqual(res.status_code, 400)

    def test_m2_06_inactive_faculty_cannot_be_given_timetable_classes(self):
        SubjectAllocation.objects.create(subject=self.maths, faculty=self.fac2)
        self.patch({'is_active': False}, faculty=self.fac2)
        res = self.as_admin().post(reverse('timetable-list-create'), {
            'section': self.sec_a.id, 'subject': self.maths.id, 'faculty': self.fac2.id,
            'day': 'MONDAY', 'start_time': '09:00', 'end_time': '10:00', 'room': 'R1'})
        self.assertEqual(res.status_code, 400)

    def test_m2_06_inactive_faculty_cannot_start_attendance_sessions(self):
        self.patch({'is_active': False})
        res = self.as_admin().post('/api/attendance/sessions/', {
            'subject': self.maths.id, 'section': self.sec_a.id, 'faculty': self.fac.id,
            'attendance_date': '2026-11-20', 'session_number': 1})
        self.assertEqual(res.status_code, 400)

    def login(self, username='fac1'):
        return APIClient().post(reverse('login'), {'username': username, 'password': PASSWORD})

    def test_m2_06_deactivating_faculty_also_switches_off_their_login(self):
        self.patch({'is_active': False})
        res = self.login()
        self.assertEqual(res.status_code, 401)
        self.assertIn('deactivated', str(res.data).lower())
        self.assertFalse(User.objects.get(pk=self.faculty.pk).is_active)

    def test_m2_06_reactivating_restores_the_login(self):
        self.patch({'is_active': False})
        self.patch({'is_active': True})
        self.assertEqual(self.login().status_code, 200)
        user = User.objects.get(pk=self.faculty.pk)
        self.assertEqual((user.status, user.status_reason), ('ACTIVE', ''))

    def test_m2_06_an_admins_separate_suspension_is_not_overridden(self):
        self.patch({'is_active': False})
        self.as_admin().patch(reverse('user-status', args=[self.faculty.id]),
                              {'status': 'SUSPENDED', 'status_reason': 'Investigation'})
        self.patch({'is_active': True})
        self.assertEqual(User.objects.get(pk=self.faculty.pk).status, 'SUSPENDED')

    def test_m2_06_editing_an_inactive_record_does_not_touch_the_login_again(self):
        self.patch({'is_active': False})
        self.patch({'phone': '123'})
        self.assertEqual(User.objects.get(pk=self.faculty.pk).status, 'INACTIVE')

    def test_m2_06_deactivating_one_member_leaves_others_alone(self):
        self.patch({'is_active': False})
        self.assertEqual(self.login('fac2').status_code, 200)

    def test_m2_06_an_already_suspended_login_is_left_as_it_is(self):
        self.as_admin().patch(reverse('user-status', args=[self.faculty.id]),
                              {'status': 'SUSPENDED', 'status_reason': 'x'})
        self.patch({'is_active': False})
        self.assertEqual(User.objects.get(pk=self.faculty.pk).status, 'SUSPENDED')


class SearchFilterFacultyTests(FacultyBase):
    """M2-07 Search Faculty, M2-08 Filter Faculty."""

    def ids(self, **params):
        res = self.as_admin().get(reverse('faculty-list'), params)
        self.assertEqual(res.status_code, 200)
        return sorted(f['employee_id'] for f in res.data['results'])

    def test_m2_07_search_by_first_name(self):
        self.assertEqual(self.ids(search='Finn'), ['F2'])

    def test_m2_07_search_by_employee_id(self):
        self.assertEqual(self.ids(search='F1'), ['F1'])

    def test_m2_07_search_by_email(self):
        self.assertEqual(self.ids(search='fac2@t.edu'), ['F2'])

    def test_m2_07_search_is_case_insensitive_and_partial(self):
        self.assertEqual(self.ids(search='FIN'), ['F2'])

    def test_m2_07_no_match_gives_empty(self):
        self.assertEqual(self.ids(search='zzz'), [])

    def test_m2_08_filter_by_department(self):
        self.assertEqual(self.ids(department=self.dept2.id), ['F2'])

    def test_m2_08_filter_by_designation_partial_match(self):
        self.assertEqual(self.ids(designation='prof'), ['F1'])

    def test_m2_08_filters_combine(self):
        self.assertEqual(self.ids(department=self.dept.id, designation='lecturer'), [])
        self.assertEqual(self.ids(department=self.dept2.id, designation='lecturer'), ['F2'])

    def test_m2_08_search_and_filter_combine(self):
        self.assertEqual(self.ids(search='Finn', department=self.dept.id), [])


class AllocationTests(FacultyBase):
    """M2-10 Faculty Subject Allocation, M2-11 Class Allocation."""

    url = '/api/subjects/allocations/'

    def allocate(self, subject, faculty, client=None):
        return (client or self.as_admin()).post(self.url, {'subject': subject.id, 'faculty': faculty.id})

    def test_m2_10_admin_assigns_a_subject_to_faculty(self):
        res = self.allocate(self.maths, self.fac2)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['subject_details']['code'], 'M101')
        self.assertEqual(res.data['faculty_details']['employee_id'], 'F2')

    def test_m2_10_same_pair_cannot_be_assigned_twice(self):
        res = self.allocate(self.maths, self.fac)  # already allocated in setup
        self.assertEqual(res.status_code, 400)

    def test_m2_10_inactive_subject_or_faculty_is_refused(self):
        Subject.objects.filter(pk=self.maths.pk).update(is_active=False)
        self.assertEqual(self.allocate(self.maths, self.fac2).status_code, 400)
        Faculty.objects.filter(pk=self.fac2.pk).update(is_active=False)
        self.assertEqual(self.allocate(self.physics, self.fac2).status_code, 400)

    def test_m2_10_only_admins_can_allocate_or_remove(self):
        self.assertEqual(self.allocate(self.maths, self.fac2, client=self.as_faculty()).status_code, 403)
        alloc = SubjectAllocation.objects.first()
        self.assertEqual(self.as_faculty().delete(f'{self.url}{alloc.id}/').status_code, 403)

    def test_m2_10_admin_can_remove_an_allocation(self):
        alloc = SubjectAllocation.objects.first()
        self.assertEqual(self.as_admin().delete(f'{self.url}{alloc.id}/').status_code, 204)
        self.assertFalse(SubjectAllocation.objects.filter(pk=alloc.pk).exists())

    def test_m2_10_list_filters_by_faculty_and_subject(self):
        self.allocate(self.maths, self.fac2)
        res = self.as_admin().get(self.url, {'faculty': self.fac2.id})
        self.assertEqual([a['subject'] for a in res.data['results']], [self.maths.id])
        res = self.as_admin().get(self.url, {'subject': self.maths.id})
        self.assertEqual(res.data['count'], 2)

    def test_m2_10_faculty_can_view_allocations_students_cannot(self):
        self.assertEqual(self.as_faculty().get(self.url).status_code, 200)
        self.assertEqual(self.as_student().get(self.url).status_code, 403)

    def test_m2_10_unknown_ids_are_rejected(self):
        res = self.as_admin().post(self.url, {'subject': 9999, 'faculty': 9999})
        self.assertEqual(res.status_code, 400)

    def test_m2_11_a_faculty_member_gets_a_class_through_their_subjects(self):
        """
        There is no separate "assign faculty to semester and section" screen.
        Class allocation works through the subject, which belongs to one
        department, semester and section: allocating faculty to the subject is
        what assigns them to that class.
        """
        res = self.as_admin().get('/api/subjects/', {'section': self.sec_a.id})
        self.assertEqual(res.data['count'], 2)
        self.assertEqual(res.data['results'][0]['section_details']['name'], 'A')
        self.assertEqual(res.data['results'][0]['semester_details']['number'], 1)

class WorkloadTests(FacultyBase):
    """M2-12 Faculty Workload."""

    def workload(self, faculty=None, client=None):
        return (client or self.as_admin()).get(reverse('faculty-workload', args=[(faculty or self.fac).id]))

    def timetable(self, day, start, end, room, subject=None, section=None, faculty=None):
        from datetime import time
        from timetable.models import Timetable
        return Timetable.objects.create(
            section=section or self.sec_a, subject=subject or self.maths, faculty=faculty or self.fac,
            day=day, start_time=time(*start), end_time=time(*end), room=room)

    def test_m2_12_counts_subjects_and_classes(self):
        data = self.workload().data
        self.assertEqual((data['subjects'], data['classes']), (2, 1))  # Maths and Physics, both in section A
        self.assertEqual(data['employee_id'], 'F1')

    def test_m2_12_a_second_section_adds_a_class(self):
        chem = Subject.objects.create(name='Chem', code='C1', department=self.dept,
                                      semester=self.sem1, section=self.sec_b)
        SubjectAllocation.objects.create(subject=chem, faculty=self.fac)
        data = self.workload().data
        self.assertEqual((data['subjects'], data['classes']), (3, 2))
        self.assertEqual(sorted(c['section'] for c in data['class_list']), ['A', 'B'])

    def test_m2_12_class_list_shows_the_semester_and_subjects(self):
        row = self.workload().data['class_list'][0]
        self.assertEqual((row['section'], row['semester'], row['course']), ('A', 1, 'B.Tech'))
        self.assertEqual(sorted(row['subjects']), ['M101', 'P101'])

    def test_m2_12_timetable_periods_and_hours(self):
        self.timetable('MONDAY', (9, 0), (10, 0), 'R1')
        self.timetable('MONDAY', (10, 0), (11, 30), 'R2', subject=self.physics)
        self.timetable('FRIDAY', (9, 0), (10, 0), 'R3')
        data = self.workload().data
        self.assertEqual(data['periods_per_week'], 3)
        self.assertEqual(data['hours_per_week'], 3.5)
        self.assertEqual((data['periods_by_day']['MONDAY'], data['periods_by_day']['FRIDAY'],
                          data['periods_by_day']['TUESDAY']), (2, 1, 0))

    def test_m2_12_inactive_subjects_are_not_counted_as_current_load(self):
        Subject.objects.filter(pk=self.physics.pk).update(is_active=False)
        data = self.workload().data
        self.assertEqual(data['subjects'], 1)
        self.assertEqual(len(data['subject_list']), 2)  # still listed, marked inactive

    def test_m2_12_a_member_with_no_load_shows_zeros(self):
        data = self.workload(faculty=self.fac2).data
        self.assertEqual((data['subjects'], data['classes'], data['periods_per_week'], data['hours_per_week']),
                         (0, 0, 0, 0))

    def test_m2_12_one_members_load_does_not_include_anothers(self):
        self.timetable('MONDAY', (9, 0), (10, 0), 'R1')
        self.assertEqual(self.workload(faculty=self.fac2).data['periods_per_week'], 0)

    def test_m2_12_admin_sees_anyone(self):
        self.assertEqual(self.workload(faculty=self.fac2).status_code, 200)

    def test_m2_12_faculty_see_only_their_own(self):
        self.assertEqual(self.workload(client=self.as_faculty()).status_code, 200)
        self.assertEqual(self.workload(faculty=self.fac2, client=self.as_faculty()).status_code, 403)

    def test_m2_12_students_and_anonymous_are_refused(self):
        self.assertEqual(self.workload(client=self.as_student()).status_code, 403)
        self.assertEqual(self.workload(client=APIClient()).status_code, 401)

    def test_m2_12_unknown_member_is_404(self):
        self.assertEqual(self.as_admin().get(reverse('faculty-workload', args=[9999])).status_code, 404)

    def test_m2_11_class_allocation_is_the_set_of_sections_a_member_teaches(self):
        """Assigning faculty to a semester and section happens through the subject; the workload shows the result."""
        data = self.workload().data
        self.assertEqual([(c['semester'], c['section']) for c in data['class_list']], [(1, 'A')])
