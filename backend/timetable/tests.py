"""
Member 2, Module 4: Timetable Management (M2-40 to M2-53).

Run: python manage.py test timetable --settings=config.test_settings
"""
import warnings
from datetime import time

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.testing import PASSWORD, FacultyOpsBase
from students.models import Student
from subjects.models import Subject, SubjectAllocation
from timetable.models import Timetable


def rows(res):
    return res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data


class TimetableBase(FacultyOpsBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # A subject in section B, also taught by F1: lets us test clashes across sections
        cls.chem = Subject.objects.create(name='Chemistry', code='C101', department=cls.dept,
                                          semester=cls.sem1, section=cls.sec_b)
        SubjectAllocation.objects.create(subject=cls.chem, faculty=cls.fac)
        # ...and a subject taught by F2 in section A
        cls.bio = Subject.objects.create(name='Biology', code='B101', department=cls.dept,
                                         semester=cls.sem1, section=cls.sec_a)
        SubjectAllocation.objects.create(subject=cls.bio, faculty=cls.fac2)

    def payload(self, **extra):
        return {'section': self.sec_a.id, 'subject': self.maths.id, 'faculty': self.fac.id,
                'day': 'MONDAY', 'start_time': '09:00', 'end_time': '10:00', 'room': 'R1', **extra}

    def create(self, client=None, **extra):
        return (client or self.as_admin()).post(reverse('timetable-list-create'), self.payload(**extra))

    def entry(self, **extra):
        data = dict(section=self.sec_a, subject=self.maths, faculty=self.fac, day='MONDAY',
                    start_time=time(9), end_time=time(10), room='R1')
        data.update(extra)
        return Timetable.objects.create(**data)


class CreateEditDeleteTests(TimetableBase):
    """M2-40 Create Timetable, M2-41 Add Entry, M2-42 Edit, M2-43 Delete."""

    def test_m2_40_m2_41_admin_adds_a_class(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['subject_details']['name'], 'Maths')
        self.assertEqual(res.data['section_details']['name'], 'A')
        self.assertEqual(res.data['faculty_details']['employee_id'], 'F1')

    def test_m2_40_a_whole_week_can_be_built_for_a_section(self):
        for i, day in enumerate(['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']):
            self.assertEqual(self.create(day=day, room=f'R{i}').status_code, 201, day)
        self.assertEqual(Timetable.objects.filter(section=self.sec_a).count(), 6)

    def test_m2_41_only_admins_can_add(self):
        self.assertEqual(self.create(client=self.as_faculty()).status_code, 403)
        self.assertEqual(self.create(client=self.as_student()).status_code, 403)
        self.assertEqual(self.create(client=APIClient()).status_code, 401)

    def test_m2_41_required_fields(self):
        for missing in ('section', 'subject', 'faculty', 'day', 'start_time', 'end_time', 'room'):
            data = self.payload()
            del data[missing]
            res = self.as_admin().post(reverse('timetable-list-create'), data)
            self.assertEqual(res.status_code, 400, missing)

    def test_m2_41_day_must_be_monday_to_saturday(self):
        self.assertEqual(self.create(day='SUNDAY').status_code, 400)
        self.assertEqual(self.create(day='FUNDAY').status_code, 400)

    def test_m2_41_end_must_be_after_start(self):
        self.assertEqual(self.create(start_time='10:00', end_time='09:00').status_code, 400)
        self.assertEqual(self.create(start_time='10:00', end_time='10:00').status_code, 400)

    def test_m2_41_bad_time_format_is_rejected(self):
        self.assertEqual(self.create(start_time='nine').status_code, 400)

    def test_m2_41_subject_must_belong_to_the_section(self):
        res = self.create(subject=self.chem.id)  # Chemistry is a section B subject
        self.assertEqual(res.status_code, 400)

    def test_m2_41_unknown_ids_are_rejected(self):
        for field in ('section', 'subject', 'faculty'):
            self.assertEqual(self.create(**{field: 9999}).status_code, 400, field)

    def test_m2_42_admin_edits_room_and_time(self):
        entry = self.entry()
        res = self.as_admin().patch(reverse('timetable-detail', args=[entry.id]),
                                    {'room': 'R9', 'start_time': '11:00', 'end_time': '12:00'})
        self.assertEqual(res.status_code, 200, res.data)
        entry.refresh_from_db()
        self.assertEqual((entry.room, entry.start_time), ('R9', time(11)))

    def test_m2_42_an_entry_does_not_clash_with_itself(self):
        entry = self.entry()
        res = self.as_admin().patch(reverse('timetable-detail', args=[entry.id]), {'room': 'R1'})
        self.assertEqual(res.status_code, 200)

    def test_m2_42_edits_are_validated_like_new_entries(self):
        entry = self.entry()
        self.assertEqual(self.as_admin().patch(reverse('timetable-detail', args=[entry.id]),
                                               {'end_time': '08:00'}).status_code, 400)

    def test_m2_42_only_admins_can_edit(self):
        entry = self.entry()
        for client in (self.as_faculty(), self.as_student()):
            self.assertEqual(client.patch(reverse('timetable-detail', args=[entry.id]), {'room': 'X'}).status_code,
                             403 if client is not None else 0)

    def test_m2_43_admin_deletes_an_entry(self):
        entry = self.entry()
        self.assertEqual(self.as_admin().delete(reverse('timetable-detail', args=[entry.id])).status_code, 204)
        self.assertFalse(Timetable.objects.filter(pk=entry.pk).exists())

    def test_m2_43_only_admins_can_delete(self):
        entry = self.entry()
        self.assertEqual(self.as_faculty().delete(reverse('timetable-detail', args=[entry.id])).status_code, 403)
        self.assertEqual(self.as_student().delete(reverse('timetable-detail', args=[entry.id])).status_code, 403)
        self.assertTrue(Timetable.objects.filter(pk=entry.pk).exists())

    def test_m2_43_deleted_slot_can_be_reused(self):
        entry = self.entry()
        self.as_admin().delete(reverse('timetable-detail', args=[entry.id]))
        self.assertEqual(self.create().status_code, 201)

    def test_m2_43_put_is_not_supported(self):
        entry = self.entry()
        self.assertEqual(self.as_admin().put(reverse('timetable-detail', args=[entry.id]), self.payload()).status_code, 405)


class AssignmentsTests(TimetableBase):
    """M2-44 Assign Faculty, M2-45 Assign Subject, M2-46 Assign Classroom."""

    def test_m2_44_faculty_must_be_allocated_to_the_subject(self):
        res = self.create(faculty=self.fac2.id)  # F2 is not mapped to Maths
        self.assertEqual(res.status_code, 400)

    def test_m2_44_allocated_faculty_is_accepted(self):
        res = self.create(subject=self.bio.id, faculty=self.fac2.id)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['faculty_details']['employee_id'], 'F2')

    def test_m2_44_inactive_faculty_is_refused(self):
        from faculty.models import Faculty
        Faculty.objects.filter(pk=self.fac.pk).update(is_active=False)
        self.assertEqual(self.create().status_code, 400)

    def test_m2_45_inactive_subject_is_refused(self):
        Subject.objects.filter(pk=self.maths.pk).update(is_active=False)
        self.assertEqual(self.create().status_code, 400)

    def test_m2_45_each_entry_links_one_subject(self):
        res = self.create(subject=self.physics.id, start_time='11:00', end_time='12:00')
        self.assertEqual(res.data['subject_details']['code'], 'P101')

    def test_m2_46_room_is_stored_and_required(self):
        self.assertEqual(self.create(room='Lab 3').data['room'], 'Lab 3')
        self.assertEqual(self.create(day='TUESDAY', room='').status_code, 400)


class ConflictTests(TimetableBase):
    """M2-51 Faculty conflicts, M2-52 Room conflicts, M2-53 Section conflicts."""

    def test_m2_53_section_cannot_have_two_classes_at_once(self):
        self.entry()
        res = self.create(subject=self.physics.id, room='R2', start_time='09:30', end_time='10:30')
        self.assertEqual(res.status_code, 400)
        self.assertIn('section', str(res.data).lower())

    def test_m2_51_faculty_cannot_teach_two_places_at_once(self):
        self.entry()
        res = self.create(section=self.sec_b.id, subject=self.chem.id, room='R2')  # same time, F1 again
        self.assertEqual(res.status_code, 400)
        self.assertIn('faculty', str(res.data).lower())

    def test_m2_52_room_cannot_be_used_twice_at_once(self):
        self.entry()
        res = self.create(subject=self.bio.id, faculty=self.fac2.id, section=self.sec_a.id,
                          start_time='09:30', end_time='10:30')
        # same room R1, overlapping time (this also clashes with the section; both rules apply)
        self.assertEqual(res.status_code, 400)

    def test_m2_52_room_clash_across_sections_is_caught(self):
        self.entry()
        bio_b = Subject.objects.create(name='BioB', code='B201', department=self.dept,
                                       semester=self.sem1, section=self.sec_b)
        SubjectAllocation.objects.create(subject=bio_b, faculty=self.fac2)
        res = self.create(section=self.sec_b.id, subject=bio_b.id, faculty=self.fac2.id, room='R1')
        self.assertEqual(res.status_code, 400)
        self.assertIn('classroom', str(res.data).lower())

    def test_m2_52_room_names_are_compared_ignoring_case(self):
        self.entry()
        bio_b = Subject.objects.create(name='BioB', code='B201', department=self.dept,
                                       semester=self.sem1, section=self.sec_b)
        SubjectAllocation.objects.create(subject=bio_b, faculty=self.fac2)
        res = self.create(section=self.sec_b.id, subject=bio_b.id, faculty=self.fac2.id, room='r1')
        self.assertEqual(res.status_code, 400)

    def test_back_to_back_classes_are_allowed(self):
        self.entry()
        res = self.create(subject=self.physics.id, start_time='10:00', end_time='11:00')
        self.assertEqual(res.status_code, 201, res.data)

    def test_the_same_slot_on_another_day_is_allowed(self):
        self.entry()
        self.assertEqual(self.create(day='TUESDAY').status_code, 201)

    def test_a_class_inside_another_is_a_clash(self):
        self.entry(start_time=time(9), end_time=time(12))
        self.assertEqual(self.create(subject=self.physics.id, room='R2',
                                     start_time='10:00', end_time='11:00').status_code, 400)

    def test_a_class_wrapping_another_is_a_clash(self):
        self.entry(start_time=time(10), end_time=time(11))
        self.assertEqual(self.create(subject=self.physics.id, room='R2',
                                     start_time='09:00', end_time='12:00').status_code, 400)

    def test_edit_into_a_clash_is_refused(self):
        self.entry()
        other = self.entry(subject=self.physics, start_time=time(11), end_time=time(12), room='R2')
        res = self.as_admin().patch(reverse('timetable-detail', args=[other.id]),
                                    {'start_time': '09:30', 'end_time': '10:30'})
        self.assertEqual(res.status_code, 400)

    def test_the_conflict_check_is_not_bypassed_by_a_different_room(self):
        self.entry()
        res = self.create(section=self.sec_b.id, subject=self.chem.id, room='R-other')
        self.assertEqual(res.status_code, 400)  # F1 is still double-booked


class ViewTimetableTests(TimetableBase):
    """M2-47 Student timetable, M2-48 Faculty timetable, M2-49 Daily, M2-50 Weekly."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.mon1 = Timetable.objects.create(section=cls.sec_a, subject=cls.maths, faculty=cls.fac, day='MONDAY',
                                            start_time=time(9), end_time=time(10), room='R1')
        cls.mon2 = Timetable.objects.create(section=cls.sec_a, subject=cls.physics, faculty=cls.fac, day='MONDAY',
                                            start_time=time(10), end_time=time(11), room='R2')
        cls.tue = Timetable.objects.create(section=cls.sec_a, subject=cls.bio, faculty=cls.fac2, day='TUESDAY',
                                           start_time=time(9), end_time=time(10), room='R3')
        cls.other = Timetable.objects.create(section=cls.sec_b, subject=cls.chem, faculty=cls.fac, day='MONDAY',
                                             start_time=time(13), end_time=time(14), room='R4')

    url = '/api/timetable/my/'

    def rooms(self, client, **params):
        res = client.get(self.url, params)
        self.assertEqual(res.status_code, 200, res.data)
        return sorted(r['room'] for r in rows(res))

    def test_m2_47_student_sees_their_sections_whole_week(self):
        self.assertEqual(self.rooms(self.as_student()), ['R1', 'R2', 'R3'])

    def test_m2_47_student_never_sees_another_sections_classes(self):
        self.assertNotIn('R4', self.rooms(self.as_student()))

    def test_m2_47_student_cannot_pass_a_section_filter_to_peek(self):
        self.assertEqual(self.rooms(self.as_student(), section=self.sec_b.id), ['R1', 'R2', 'R3'])

    def test_m2_47_student_without_a_section_sees_nothing(self):
        user = User.objects.create_user('nosec', 'ns@t.edu', PASSWORD, role='STUDENT')
        Student.objects.create(user=user, enrollment_number='SC20269990')
        self.assertEqual(self.rooms(self.client_for(user)), [])

    def test_m2_47_student_without_a_record_sees_nothing(self):
        user = User.objects.create_user('norec', 'nr@t.edu', PASSWORD, role='STUDENT')
        self.assertEqual(self.rooms(self.client_for(user)), [])

    def test_m2_47_archived_student_sees_nothing(self):
        Student.objects.filter(pk=self.student.pk).update(record_status='ARCHIVED')
        fresh = User.objects.get(pk=self.student_user.pk)  # the shared user object caches its old profile
        self.assertEqual(self.rooms(self.client_for(fresh)), [])

    def test_m2_48_faculty_sees_only_their_own_classes(self):
        self.assertEqual(self.rooms(self.as_faculty()), ['R1', 'R2', 'R4'])
        self.assertEqual(self.rooms(self.as_faculty2()), ['R3'])

    def test_m2_48_faculty_without_a_record_sees_nothing(self):
        user = User.objects.create_user('nofac', 'nf@t.edu', PASSWORD, role='FACULTY')
        self.assertEqual(self.rooms(self.client_for(user)), [])

    def test_m2_48_faculty_cannot_filter_to_see_colleagues(self):
        self.assertEqual(self.rooms(self.as_faculty(), faculty=self.fac2.id), ['R1', 'R2', 'R4'])

    def test_m2_49_daily_timetable(self):
        self.assertEqual(self.rooms(self.as_student(), day='MONDAY'), ['R1', 'R2'])
        self.assertEqual(self.rooms(self.as_student(), day='tuesday'), ['R3'])

    def test_m2_49_a_day_with_no_classes_is_empty(self):
        self.assertEqual(self.rooms(self.as_student(), day='SATURDAY'), [])

    def test_m2_49_invalid_day_is_rejected(self):
        self.assertEqual(self.as_student().get(self.url, {'day': 'FUNDAY'}).status_code, 400)

    def test_m2_50_weekly_timetable_has_every_day(self):
        days = {r['day'] for r in rows(self.as_student().get(self.url))}
        self.assertEqual(days, {'MONDAY', 'TUESDAY'})

    def test_m2_50_each_row_has_what_a_weekly_grid_needs(self):
        row = rows(self.as_student().get(self.url, {'day': 'MONDAY'}))[0]
        for key in ('day', 'start_time', 'end_time', 'room', 'subject_details', 'faculty_details', 'section_details'):
            self.assertIn(key, row)

    def test_m2_50_admin_sees_everything_and_can_filter(self):
        client = self.as_admin()
        self.assertEqual(self.rooms(client), ['R1', 'R2', 'R3', 'R4'])
        self.assertEqual(self.rooms(client, section=self.sec_b.id), ['R4'])
        self.assertEqual(self.rooms(client, faculty=self.fac2.id), ['R3'])
        self.assertEqual(self.rooms(client, section=self.sec_a.id, day='MONDAY'), ['R1', 'R2'])

    def test_m2_50_list_endpoint_matches_the_my_endpoint_for_students(self):
        res = self.as_student().get(reverse('timetable-list-create'))
        self.assertEqual(sorted(r['room'] for r in rows(res)), ['R1', 'R2', 'R3'])

    def test_m2_50_list_has_a_defined_order(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            res = self.as_admin().get(reverse('timetable-list-create'))
        self.assertEqual(res.status_code, 200)

    def test_m2_50_the_week_comes_back_monday_first_not_alphabetically(self):
        self.entry(day='FRIDAY', start_time=time(9), end_time=time(10), room='R5', subject=self.physics)
        self.entry(day='WEDNESDAY', start_time=time(9), end_time=time(10), room='R6', subject=self.physics)
        self.entry(day='SATURDAY', start_time=time(9), end_time=time(10), room='R7', subject=self.physics)
        days = [r['day'] for r in rows(self.as_student().get(self.url))]
        order = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']
        self.assertEqual(days, sorted(days, key=order.index))
        self.assertEqual(days[0], 'MONDAY')
        self.assertEqual(days[-1], 'SATURDAY')

    def test_m2_50_within_a_day_classes_are_in_time_order(self):
        times = [r['start_time'] for r in rows(self.as_student().get(self.url, {'day': 'MONDAY'}))]
        self.assertEqual(times, sorted(times))

    def test_m2_50_the_order_applies_to_the_faculty_and_admin_lists_too(self):
        order = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']
        for client in (self.as_admin(), self.as_faculty()):
            days = [r['day'] for r in rows(client.get(reverse('timetable-list-create')))]
            self.assertEqual(days, sorted(days, key=order.index))

    def test_m2_47_a_student_cannot_open_another_sections_entry(self):
        self.assertEqual(self.as_student().get(reverse('timetable-detail', args=[self.other.id])).status_code, 404)
        self.assertEqual(self.as_student().get(reverse('timetable-detail', args=[self.mon1.id])).status_code, 200)

    def test_m2_47_anonymous_is_refused(self):
        self.assertEqual(APIClient().get(self.url).status_code, 401)
