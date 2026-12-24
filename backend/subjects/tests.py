"""
Member 2, Module 2: Subject Management (M2-13 to M2-19).

Run: python manage.py test subjects --settings=config.test_settings
"""
import warnings

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.testing import FacultyOpsBase
from subjects.models import Subject, SubjectAllocation


class SubjectBase(FacultyOpsBase):
    def payload(self, **extra):
        return {'name': 'Chemistry', 'code': 'C101', 'description': 'Basics',
                'department': self.dept.id, 'semester': self.sem1.id, 'section': self.sec_a.id, **extra}

    def create(self, client=None, **extra):
        return (client or self.as_admin()).post(reverse('subject-list'), self.payload(**extra))


class AddSubjectTests(SubjectBase):
    """M2-13 Add Subject, M2-17 Subject Code."""

    def test_m2_13_admin_creates_a_subject(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['is_active'])
        self.assertEqual(res.data['department_details']['code'], 'CSE')

    def test_m2_13_only_admins_can_create(self):
        self.assertEqual(self.create(client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.create(client=self.as_student()).status_code, 403)
        self.assertEqual(self.create(client=APIClient()).status_code, 401)

    def test_m2_13_required_fields(self):
        for missing in ('name', 'code', 'department', 'semester', 'section'):
            data = self.payload(code=f'X{missing}')
            del data[missing]
            res = self.as_admin().post(reverse('subject-list'), data)
            self.assertEqual(res.status_code, 400, missing)
            self.assertIn(missing, res.data)

    def test_m2_13_description_is_optional(self):
        data = self.payload()
        del data['description']
        self.assertEqual(self.as_admin().post(reverse('subject-list'), data).status_code, 201)

    def test_m2_13_blank_name_is_rejected(self):
        self.assertEqual(self.create(name='').status_code, 400)

    def test_m2_13_unknown_department_semester_or_section_is_rejected(self):
        for field in ('department', 'semester', 'section'):
            self.assertEqual(self.create(**{field: 9999}).status_code, 400, field)

    def test_m2_17_code_must_be_unique(self):
        res = self.create(code='M101')
        self.assertEqual(res.status_code, 400)
        self.assertIn('code', res.data)

    def test_m2_17_code_is_required_and_not_blank(self):
        self.assertEqual(self.create(code='').status_code, 400)

    def test_m2_17_database_enforces_the_unique_code(self):
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError), transaction.atomic():
            Subject.objects.create(name='Dup', code='M101', department=self.dept,
                                   semester=self.sem1, section=self.sec_a)

    def test_m2_17_code_longer_than_20_is_rejected(self):
        self.assertEqual(self.create(code='X' * 21).status_code, 400)


class SubjectLinksTests(SubjectBase):
    """M2-18 Subject Allocation: link subjects with departments, semesters and sections."""

    def test_m2_18_subject_shows_its_department_semester_and_section(self):
        data = self.as_admin().get(reverse('subject-detail', args=[self.maths.id])).data
        self.assertEqual(data['department_details']['name'], 'Computer Science')
        self.assertEqual(data['semester_details']['number'], 1)
        self.assertEqual(data['section_details']['name'], 'A')

    def test_m2_18_list_filters_by_department_semester_and_section(self):
        Subject.objects.create(name='Thermo', code='T101', department=self.dept2,
                               semester=self.sem2, section=self.sec_dip)
        client = self.as_admin()
        self.assertEqual(client.get(reverse('subject-list'), {'department': self.dept2.id}).data['count'], 1)
        self.assertEqual(client.get(reverse('subject-list'), {'semester': self.sem1.id}).data['count'], 2)
        self.assertEqual(client.get(reverse('subject-list'), {'section': self.sec_dip.id}).data['count'], 1)

    def test_m2_18_filters_combine(self):
        res = self.as_admin().get(reverse('subject-list'),
                                  {'department': self.dept.id, 'semester': self.sem1.id, 'section': self.sec_a.id})
        self.assertEqual(res.data['count'], 2)

    def test_m2_18_a_subject_can_be_moved_to_another_section(self):
        res = self.as_admin().patch(reverse('subject-detail', args=[self.maths.id]), {'section': self.sec_b.id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['section_details']['name'], 'B')


class EditDeactivateSubjectTests(SubjectBase):
    """M2-14 Edit Subject, M2-15 Delete/Deactivate Subject."""

    def patch(self, data, client=None):
        return (client or self.as_admin()).patch(reverse('subject-detail', args=[self.maths.id]), data)

    def test_m2_14_admin_edits_a_subject(self):
        res = self.patch({'name': 'Advanced Maths', 'description': 'Calculus'})
        self.assertEqual(res.status_code, 200)
        self.maths.refresh_from_db()
        self.assertEqual(self.maths.name, 'Advanced Maths')

    def test_m2_14_code_can_change_but_stays_unique(self):
        self.assertEqual(self.patch({'code': 'M102'}).status_code, 200)
        self.assertEqual(self.patch({'code': 'P101'}).status_code, 400)

    def test_m2_14_keeping_the_same_code_is_fine(self):
        self.assertEqual(self.patch({'code': 'M101', 'name': 'Maths II'}).status_code, 200)

    def test_m2_14_only_admins_can_edit(self):
        self.assertEqual(self.patch({'name': 'x'}, client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.patch({'name': 'x'}, client=self.as_student()).status_code, 403)

    def test_m2_14_blank_name_is_rejected(self):
        self.assertEqual(self.patch({'name': ''}).status_code, 400)

    def test_m2_15_subjects_are_deactivated_not_deleted(self):
        self.assertEqual(self.as_admin().delete(reverse('subject-detail', args=[self.maths.id])).status_code, 405)
        res = self.patch({'is_active': False})
        self.assertFalse(res.data['is_active'])
        self.assertTrue(Subject.objects.filter(pk=self.maths.pk).exists())

    def test_m2_15_inactive_subject_can_be_reactivated(self):
        self.patch({'is_active': False})
        self.assertTrue(self.patch({'is_active': True}).data['is_active'])

    def test_m2_15_inactive_subject_cannot_be_allocated(self):
        self.patch({'is_active': False})
        res = self.as_admin().post('/api/subjects/allocations/', {'subject': self.maths.id, 'faculty': self.fac2.id})
        self.assertEqual(res.status_code, 400)

    def test_m2_15_inactive_subject_cannot_be_scheduled(self):
        SubjectAllocation.objects.get_or_create(subject=self.maths, faculty=self.fac)
        self.patch({'is_active': False})
        res = self.as_admin().post(reverse('timetable-list-create'), {
            'section': self.sec_a.id, 'subject': self.maths.id, 'faculty': self.fac.id,
            'day': 'MONDAY', 'start_time': '09:00', 'end_time': '10:00', 'room': 'R1'})
        self.assertEqual(res.status_code, 400)

    def test_m2_15_inactive_subject_cannot_get_attendance_sessions(self):
        self.patch({'is_active': False})
        res = self.as_admin().post('/api/attendance/sessions/', {
            'subject': self.maths.id, 'section': self.sec_a.id, 'faculty': self.fac.id,
            'attendance_date': '2026-11-20', 'session_number': 1})
        self.assertEqual(res.status_code, 400)

    def test_m2_15_inactive_subjects_still_show_in_the_list(self):
        self.patch({'is_active': False})
        res = self.as_admin().get(reverse('subject-list'))
        self.assertEqual(res.data['count'], 2)
        self.assertIn(False, [s['is_active'] for s in res.data['results']])


class ViewSubjectsTests(SubjectBase):
    """M2-16 View Subjects."""

    def test_m2_16_admin_and_faculty_can_list(self):
        for client in (self.as_admin(), self.as_faculty()):
            res = client.get(reverse('subject-list'))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['count'], 2)

    def test_m2_16_students_and_anonymous_cannot(self):
        self.assertEqual(self.as_student().get(reverse('subject-list')).status_code, 403)
        self.assertEqual(APIClient().get(reverse('subject-list')).status_code, 401)

    def test_m2_16_search_by_name_or_code(self):
        client = self.as_admin()
        self.assertEqual([s['code'] for s in client.get(reverse('subject-list'), {'search': 'phys'}).data['results']], ['P101'])
        self.assertEqual([s['code'] for s in client.get(reverse('subject-list'), {'search': 'M101'}).data['results']], ['M101'])

    def test_m2_16_search_no_match_is_empty(self):
        self.assertEqual(self.as_admin().get(reverse('subject-list'), {'search': 'zzz'}).data['count'], 0)

    def test_m2_16_pagination_without_repeats(self):
        for n in range(12):
            Subject.objects.create(name=f'S{n}', code=f'S{n:03d}', department=self.dept,
                                   semester=self.sem1, section=self.sec_a)
        ids = []
        for page in (1, 2):
            ids += [s['id'] for s in self.as_admin().get(reverse('subject-list'), {'page': page}).data['results']]
        self.assertEqual((len(ids), len(set(ids))), (14, 14))

    def test_m2_16_list_has_a_defined_order(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            res = self.as_admin().get(reverse('subject-list'))
        self.assertEqual(res.status_code, 200)

    def test_m2_16_detail(self):
        res = self.as_faculty().get(reverse('subject-detail', args=[self.maths.id]))
        self.assertEqual((res.status_code, res.data['code']), (200, 'M101'))
        self.assertEqual(self.as_admin().get(reverse('subject-detail', args=[9999])).status_code, 404)


class FacultyMappingTests(SubjectBase):
    """M2-19 Faculty Mapping: map faculty to their subjects."""

    url = '/api/subjects/allocations/'

    def test_m2_19_mapping_lists_faculty_per_subject(self):
        SubjectAllocation.objects.create(subject=self.maths, faculty=self.fac2)
        res = self.as_admin().get(self.url, {'subject': self.maths.id})
        self.assertEqual(sorted(a['faculty_details']['employee_id'] for a in res.data['results']), ['F1', 'F2'])

    def test_m2_19_mapping_lists_subjects_per_faculty(self):
        res = self.as_admin().get(self.url, {'faculty': self.fac.id})
        self.assertEqual(sorted(a['subject_details']['code'] for a in res.data['results']), ['M101', 'P101'])

    def test_m2_19_the_spec_example(self):
        """Computer Science, semester 3, section A, Database Management Systems, faculty F001."""
        from academics.models import Section, Semester
        from faculty.models import Faculty
        from accounts.models import User
        import datetime
        sem3 = Semester.objects.create(academic_year=self.year, number=3,
                                       start_date=datetime.date(2026, 7, 1), end_date=datetime.date(2026, 12, 15))
        section = Section.objects.create(course=self.course, semester=sem3, name='A')
        f001 = Faculty.objects.create(
            user=User.objects.create_user('f001', 'f001@t.edu', 'Str0ng#Pass-2026', role='FACULTY'),
            employee_id='F001', department=self.dept, designation='Professor')
        res = self.create(name='Database Management Systems', code='DBMS', semester=sem3.id, section=section.id)
        self.assertEqual(res.status_code, 201)
        alloc = self.as_admin().post(self.url, {'subject': res.data['id'], 'faculty': f001.id})
        self.assertEqual(alloc.status_code, 201)
        data = self.as_admin().get(reverse('subject-detail', args=[res.data['id']])).data
        self.assertEqual((data['department_details']['name'], data['semester_details']['number'],
                          data['section_details']['name']), ('Computer Science', 3, 'A'))

    def test_m2_19_mapping_is_used_by_attendance_and_timetable(self):
        # A faculty member who is not mapped to the subject cannot take its attendance or be timetabled
        res = self.as_admin().post('/api/attendance/sessions/', {
            'subject': self.maths.id, 'section': self.sec_a.id, 'faculty': self.fac2.id,
            'attendance_date': '2026-11-20', 'session_number': 1})
        self.assertEqual(res.status_code, 400)
        res = self.as_admin().post(reverse('timetable-list-create'), {
            'section': self.sec_a.id, 'subject': self.maths.id, 'faculty': self.fac2.id,
            'day': 'MONDAY', 'start_time': '09:00', 'end_time': '10:00', 'room': 'R1'})
        self.assertEqual(res.status_code, 400)

    def test_m2_19_removing_the_mapping_stops_new_classes(self):
        alloc = SubjectAllocation.objects.get(subject=self.maths, faculty=self.fac)
        self.as_admin().delete(f'{self.url}{alloc.id}/')
        res = self.as_admin().post(reverse('timetable-list-create'), {
            'section': self.sec_a.id, 'subject': self.maths.id, 'faculty': self.fac.id,
            'day': 'MONDAY', 'start_time': '09:00', 'end_time': '10:00', 'room': 'R1'})
        self.assertEqual(res.status_code, 400)


class SubjectConsistencyTests(SubjectBase):
    """M2-18: a subject's department, semester and section must agree with each other."""

    def test_m2_18_section_of_another_semester_is_refused(self):
        res = self.create(code='X1', semester=self.sem2.id)  # section A is a semester 1 section
        self.assertEqual(res.status_code, 400)
        self.assertIn('section', res.data)

    def test_m2_18_section_of_another_departments_course_is_refused(self):
        res = self.create(code='X2', section=self.sec_dip.id)  # Diploma sits under Mechanical, not CS
        self.assertEqual(res.status_code, 400)
        self.assertIn('Mechanical', str(res.data))

    def test_m2_18_a_consistent_subject_is_accepted(self):
        self.assertEqual(self.create(code='X3').status_code, 201)
        self.assertEqual(self.create(code='X4', department=self.dept2.id, section=self.sec_dip.id).status_code, 201)

    def test_m2_18_a_section_with_no_semester_fits_any_semester(self):
        from academics.models import Section
        open_section = Section.objects.create(course=self.course, name='Open')
        self.assertEqual(self.create(code='X5', section=open_section.id, semester=self.sem2.id).status_code, 201)

    def test_m2_18_a_course_with_no_department_fits_any_department(self):
        from academics.models import Course, Section
        course = Course.objects.create(name='Short course')
        section = Section.objects.create(course=course, name='A')
        self.assertEqual(self.create(code='X6', section=section.id, department=self.dept2.id).status_code, 201)

    def test_m2_18_editing_the_section_is_checked_too(self):
        res = self.as_admin().patch(reverse('subject-detail', args=[self.maths.id]), {'section': self.sec_dip.id})
        self.assertEqual(res.status_code, 400)
        self.maths.refresh_from_db()
        self.assertEqual(self.maths.section_id, self.sec_a.id)

    def test_m2_18_editing_the_semester_alone_is_checked_against_the_section(self):
        res = self.as_admin().patch(reverse('subject-detail', args=[self.maths.id]), {'semester': self.sem2.id})
        self.assertEqual(res.status_code, 400)

    def test_m2_18_older_inconsistent_subjects_can_still_be_deactivated_and_renamed(self):
        Subject.objects.filter(pk=self.maths.pk).update(semester=self.sem2)  # an old, inconsistent row
        client = self.as_admin()
        self.assertEqual(client.patch(reverse('subject-detail', args=[self.maths.id]), {'is_active': False}).status_code, 200)
        self.assertEqual(client.patch(reverse('subject-detail', args=[self.maths.id]), {'name': 'Maths II'}).status_code, 200)
