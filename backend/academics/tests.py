"""
Member 1, Module 3: Department and Academic Structure (M1-26 to M1-32).

Run: python manage.py test academics --settings=config.test_settings
"""
from datetime import date

from django.db import IntegrityError, transaction
from django.urls import reverse

from academics.models import AcademicYear, Course, Department, Section, Semester
from accounts.testing import BaseAPITest


class DepartmentTests(BaseAPITest):
    """M1-26 Add, M1-27 Edit, M1-28 View departments."""

    def test_m1_26_admin_adds_a_department(self):
        res = self.as_admin().post(reverse('departments'),
                                   {'name': 'Information Technology', 'code': 'IT'})
        self.assertEqual(res.status_code, 201)
        self.assertTrue(Department.objects.filter(name='Information Technology').exists())

    def test_m1_26_name_is_required(self):
        self.assertEqual(self.as_admin().post(reverse('departments'), {'code': 'X'}).status_code, 400)

    def test_m1_26_blank_name_is_rejected(self):
        self.assertEqual(self.as_admin().post(reverse('departments'), {'name': '   '}).status_code, 400)

    def test_m1_26_duplicate_name_ignores_case(self):
        res = self.as_admin().post(reverse('departments'), {'name': 'computer science'})
        self.assertEqual(res.status_code, 400)
        self.assertIn('name', res.data)

    def test_m1_26_duplicate_code_ignores_case(self):
        res = self.as_admin().post(reverse('departments'), {'name': 'Physics', 'code': 'cse'})
        self.assertEqual(res.status_code, 400)
        self.assertIn('code', res.data)

    def test_m1_26_code_is_optional_and_blank_codes_do_not_clash(self):
        client = self.as_admin()
        self.assertEqual(client.post(reverse('departments'), {'name': 'Arts'}).status_code, 201)
        self.assertEqual(client.post(reverse('departments'), {'name': 'Law'}).status_code, 201)

    def test_m1_26_department_head_must_be_faculty(self):
        res = self.as_admin().post(reverse('departments'),
                                   {'name': 'Physics', 'head': self.student_user.id})
        self.assertEqual(res.status_code, 400)

    def test_m1_26_faculty_can_be_department_head(self):
        res = self.as_admin().post(reverse('departments'), {'name': 'Physics', 'head': self.faculty.id})
        self.assertEqual(res.status_code, 201)

    def test_m1_26_only_admins_can_add(self):
        for client in (self.as_faculty(), self.as_student()):
            self.assertIn(client.post(reverse('departments'), {'name': 'Zed'}).status_code, (403,))

    def test_m1_27_admin_edits_a_department(self):
        res = self.as_admin().patch(reverse('department-detail', args=[self.dept.id]),
                                    {'description': 'Computing and software'})
        self.assertEqual(res.status_code, 200)
        self.dept.refresh_from_db()
        self.assertEqual(self.dept.description, 'Computing and software')

    def test_m1_27_rename_is_reflected_in_student_profile(self):
        self.as_admin().patch(reverse('department-detail', args=[self.dept.id]), {'name': 'Computer Engineering'})
        res = self.as_student().get(reverse('student-me'))
        self.assertEqual(res.data['department_name'], 'Computer Engineering')

    def test_m1_27_cannot_rename_to_an_existing_name(self):
        res = self.as_admin().patch(reverse('department-detail', args=[self.dept.id]), {'name': 'Mechanical'})
        self.assertEqual(res.status_code, 400)

    def test_m1_27_can_save_without_changing_the_name(self):
        res = self.as_admin().patch(reverse('department-detail', args=[self.dept.id]),
                                    {'name': 'Computer Science', 'code': 'CSE'})
        self.assertEqual(res.status_code, 200)

    def test_m1_27_faculty_cannot_edit(self):
        res = self.as_faculty().patch(reverse('department-detail', args=[self.dept.id]), {'name': 'Hacked'})
        self.assertEqual(res.status_code, 403)

    def test_m1_27_departments_cannot_be_deleted(self):
        res = self.as_admin().delete(reverse('department-detail', args=[self.dept.id]))
        self.assertEqual(res.status_code, 405)

    def test_m1_28_admin_and_faculty_can_list(self):
        for client in (self.as_admin(), self.as_faculty()):
            res = client.get(reverse('departments'))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['count'], 2)

    def test_m1_28_list_shows_active_student_counts(self):
        res = self.as_admin().get(reverse('departments'), {'search': 'Computer'})
        self.assertEqual(res.data['results'][0]['student_count'], 1)

    def test_m1_28_search_by_name_or_code(self):
        for term in ('Mech', 'ME'):
            res = self.as_admin().get(reverse('departments'), {'search': term})
            self.assertEqual([d['name'] for d in res.data['results']], ['Mechanical'])

    def test_m1_28_students_cannot_list(self):
        self.assertEqual(self.as_student().get(reverse('departments')).status_code, 403)

    def test_m1_28_page_size_can_be_raised_for_dropdowns(self):
        res = self.as_admin().get(reverse('departments'), {'page_size': 200})
        self.assertEqual(res.status_code, 200)

    def test_m1_28_list_has_a_stable_order(self):
        """Pagination needs a defined order, or pages can repeat / skip rows."""
        for n in range(12):
            Department.objects.create(name=f'Dept {n:02d}')
        client = self.as_admin()
        seen = []
        for page in (1, 2):
            seen += [d['name'] for d in client.get(reverse('departments'), {'page': page}).data['results']]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(seen, sorted(seen))


class AcademicYearTests(BaseAPITest):
    """M1-32 Academic Year."""

    def payload(self, **extra):
        return {'name': '2027-28', 'start_date': '2027-06-01', 'end_date': '2028-05-31', **extra}

    def test_m1_32_admin_creates_an_academic_year(self):
        res = self.as_admin().post(reverse('academic-years'), self.payload())
        self.assertEqual(res.status_code, 201)

    def test_m1_32_end_must_be_after_start(self):
        res = self.as_admin().post(reverse('academic-years'),
                                   self.payload(start_date='2028-06-01', end_date='2027-06-01'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('end_date', res.data)

    def test_m1_32_years_cannot_overlap(self):
        res = self.as_admin().post(reverse('academic-years'),
                                   self.payload(start_date='2027-01-01', end_date='2027-12-31'))
        self.assertEqual(res.status_code, 400)

    def test_m1_32_duplicate_name_is_rejected(self):
        res = self.as_admin().post(reverse('academic-years'), self.payload(name='2026-27'))
        self.assertEqual(res.status_code, 400)

    def test_m1_32_only_one_year_is_current(self):
        self.as_admin().post(reverse('academic-years'), self.payload(is_current=True))
        self.assertEqual(AcademicYear.objects.filter(is_current=True).count(), 1)
        self.assertEqual(AcademicYear.objects.get(is_current=True).name, '2027-28')

    def test_m1_32_database_refuses_two_current_years(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            AcademicYear.objects.create(name='X', start_date=date(2030, 1, 1),
                                        end_date=date(2030, 12, 31), is_current=True)

    def test_m1_32_year_cannot_shrink_past_its_semesters(self):
        res = self.as_admin().patch(reverse('academic-year-detail', args=[self.year.id]),
                                    {'end_date': '2026-09-30'})
        self.assertEqual(res.status_code, 400)

    def test_m1_32_list_and_edit(self):
        client = self.as_admin()
        self.assertEqual(client.get(reverse('academic-years')).data['count'], 1)
        res = client.patch(reverse('academic-year-detail', args=[self.year.id]), {'name': '2026-2027'})
        self.assertEqual(res.status_code, 200)

    def test_m1_32_faculty_read_only(self):
        self.assertEqual(self.as_faculty().get(reverse('academic-years')).status_code, 200)
        self.assertEqual(self.as_faculty().post(reverse('academic-years'), self.payload()).status_code, 403)


class SemesterTests(BaseAPITest):
    """M1-30 Manage Semesters."""

    def payload(self, **extra):
        return {'academic_year': self.year.id, 'number': 3,
                'start_date': '2026-07-01', 'end_date': '2026-12-15', **extra}

    def test_m1_30_admin_creates_a_semester(self):
        res = self.as_admin().post(reverse('semesters'), self.payload())
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['name'], 'Semester 3')

    def test_m1_30_number_must_be_1_to_12(self):
        for number in (0, 13):
            res = self.as_admin().post(reverse('semesters'), self.payload(number=number))
            self.assertEqual(res.status_code, 400, number)

    def test_m1_30_number_is_unique_within_a_year(self):
        res = self.as_admin().post(reverse('semesters'), self.payload(number=1))
        self.assertEqual(res.status_code, 400)
        self.assertIn('number', res.data)

    def test_m1_30_dates_must_fall_inside_the_academic_year(self):
        res = self.as_admin().post(reverse('semesters'), self.payload(end_date='2028-01-01'))
        self.assertEqual(res.status_code, 400)

    def test_m1_30_end_after_start(self):
        res = self.as_admin().post(reverse('semesters'),
                                   self.payload(start_date='2026-12-01', end_date='2026-11-01'))
        self.assertEqual(res.status_code, 400)

    def test_m1_30_list_filters_by_year(self):
        other = AcademicYear.objects.create(name='2025-26', start_date=date(2025, 6, 1), end_date=date(2026, 5, 31))
        Semester.objects.create(academic_year=other, number=1, start_date=date(2025, 6, 1), end_date=date(2025, 11, 30))
        res = self.as_admin().get(reverse('semesters'), {'year': self.year.id})
        self.assertEqual(res.data['count'], 2)

    def test_m1_30_edit(self):
        res = self.as_admin().patch(reverse('semester-detail', args=[self.sem1.id]), {'end_date': '2026-11-15'})
        self.assertEqual(res.status_code, 200)

    def test_m1_30_faculty_cannot_write(self):
        self.assertEqual(self.as_faculty().post(reverse('semesters'), self.payload()).status_code, 403)

    def test_m1_30_semester_shows_section_count(self):
        res = self.as_admin().get(reverse('semester-detail', args=[self.sem1.id]))
        self.assertEqual(res.data['section_count'], 3)


class CourseTests(BaseAPITest):
    """M1-29 Manage Courses."""

    def payload(self, **extra):
        return {'name': 'B.Com', 'code': 'BCOM', 'department': self.dept.id, 'duration_years': 3, **extra}

    def test_m1_29_admin_creates_a_course(self):
        res = self.as_admin().post(reverse('courses'), self.payload())
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['department_name'], 'Computer Science')

    def test_m1_29_duplicate_name_or_code_rejected(self):
        client = self.as_admin()
        self.assertEqual(client.post(reverse('courses'), self.payload(name='b.tech')).status_code, 400)
        self.assertEqual(client.post(reverse('courses'), self.payload(code='bt')).status_code, 400)

    def test_m1_29_duration_must_be_1_to_8_years(self):
        for years in (0, 9):
            self.assertEqual(self.as_admin().post(reverse('courses'), self.payload(duration_years=years)).status_code, 400)

    def test_m1_29_department_is_optional(self):
        res = self.as_admin().post(reverse('courses'), self.payload(department=None))
        self.assertEqual(res.status_code, 201)

    def test_m1_29_list_search_and_filter_by_department(self):
        client = self.as_admin()
        self.assertEqual(client.get(reverse('courses'), {'search': 'Dip'}).data['count'], 1)
        res = client.get(reverse('courses'), {'department': self.dept2.id})
        self.assertEqual([c['name'] for c in res.data['results']], ['Diploma'])

    def test_m1_29_active_student_count(self):
        res = self.as_admin().get(reverse('course-detail', args=[self.course.id]))
        self.assertEqual(res.data['student_count'], 1)

    def test_m1_29_edit_and_rename_flows_to_students(self):
        self.as_admin().patch(reverse('course-detail', args=[self.course.id]), {'name': 'B.Tech (Hons)'})
        self.assertEqual(self.as_student().get(reverse('student-me')).data['course_name'], 'B.Tech (Hons)')

    def test_m1_29_faculty_cannot_write(self):
        self.assertEqual(self.as_faculty().post(reverse('courses'), self.payload()).status_code, 403)

    def test_m1_29_course_with_students_cannot_be_deleted_from_database(self):
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            self.course.delete()


class SectionTests(BaseAPITest):
    """M1-31 Manage Sections."""

    def payload(self, **extra):
        return {'course': self.course.id, 'semester': self.sem2.id, 'name': 'C', 'capacity': 50, **extra}

    def test_m1_31_admin_creates_a_section(self):
        res = self.as_admin().post(reverse('sections'), self.payload())
        self.assertEqual(res.status_code, 201)

    def test_m1_31_name_is_unique_within_course_and_semester_ignoring_case(self):
        res = self.as_admin().post(reverse('sections'), self.payload(semester=self.sem1.id, name='a'))
        self.assertEqual(res.status_code, 400)

    def test_m1_31_same_name_allowed_in_another_semester(self):
        res = self.as_admin().post(reverse('sections'), self.payload(name='A'))
        self.assertEqual(res.status_code, 201)

    def test_m1_31_semester_is_optional(self):
        res = self.as_admin().post(reverse('sections'), self.payload(semester=None, name='Z'))
        self.assertEqual(res.status_code, 201)

    def test_m1_31_capacity_must_be_positive(self):
        self.assertEqual(self.as_admin().post(reverse('sections'), self.payload(capacity=0)).status_code, 400)

    def test_m1_31_name_is_required(self):
        self.assertEqual(self.as_admin().post(reverse('sections'), self.payload(name='')).status_code, 400)

    def test_m1_31_list_filters(self):
        client = self.as_admin()
        self.assertEqual(client.get(reverse('sections'), {'course': self.course2.id}).data['count'], 1)
        self.assertEqual(client.get(reverse('sections'), {'semester': self.sem1.id}).data['count'], 3)
        self.assertEqual(client.get(reverse('sections'), {'year': self.year.id}).data['count'], 3)

    def test_m1_31_active_student_count(self):
        res = self.as_admin().get(reverse('section-detail', args=[self.sec_a.id]))
        self.assertEqual(res.data['student_count'], 1)

    def test_m1_31_edit_and_faculty_read_only(self):
        res = self.as_admin().patch(reverse('section-detail', args=[self.sec_b.id]), {'capacity': 70})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.as_faculty().get(reverse('sections')).status_code, 200)
        self.assertEqual(self.as_faculty().post(reverse('sections'), self.payload()).status_code, 403)

    def test_m1_31_database_constraint_blocks_duplicates(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Section.objects.create(course=self.course, semester=self.sem1, name='A')


class FacultyOptionsTests(BaseAPITest):
    """Helper behind the department-head picker."""

    def test_lists_only_active_faculty(self):
        res = self.as_admin().get(reverse('faculty-options'))
        self.assertEqual([f['id'] for f in res.data], [self.faculty.id])

    def test_admin_only(self):
        self.assertEqual(self.as_faculty().get(reverse('faculty-options')).status_code, 403)
