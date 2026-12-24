"""
Adds sample data so every Member 1 screen has something to show.

    python manage.py seed_demo_data            # add the data
    python manage.py seed_demo_data --remove   # take the demo records out again

It only ever ADDS: records are looked up by a unique key first, so running it
twice changes nothing, and existing records (and passwords) are never edited.
Everything it creates is recognisable: usernames start with "demo.", emails end
with "@demo.campus.edu", student IDs start with "DEMO" and subject codes with
"DEMO-". All demo accounts share the password in DEMO_PASSWORD.
"""
import random
from datetime import date, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from academics.models import AcademicYear, Course, Department, Section, Semester
from accounts.models import User
from attendance.models import AttendanceCorrection, AttendanceRecord, AttendanceSession
from faculty.models import Faculty
from students.models import Student
from subjects.models import Subject, SubjectAllocation
from timetable.models import Timetable

DEMO_PASSWORD = 'DemoPass#2026'
DOMAIN = 'demo.campus.edu'

FIRST = ['Aarav', 'Diya', 'Kabir', 'Meera', 'Rohan', 'Sana', 'Tara', 'Ishaan', 'Nisha',
         'Yash', 'Pooja', 'Arjun', 'Riya', 'Dev', 'Kiran', 'Zoya', 'Neel', 'Anika']
LAST = ['Sharma', 'Patel', 'Khan', 'Nair', 'Verma', 'Singh', 'Gupta', 'Reddy', 'Joshi',
        'Mehta', 'Iyer', 'Das', 'Kulkarni', 'Bose', 'Shah', 'Roy', 'Pillai', 'Desai']

DEMO_COURSES = ['B.Tech Information Technology', 'B.Com']
DEMO_DEPARTMENTS = ['Information Technology', 'Commerce']


def _get(model, lookup, defaults=None):
    obj, _ = model.objects.get_or_create(defaults=defaults or {}, **lookup)
    return obj


class Command(BaseCommand):
    help = 'Add (or with --remove, delete) demo data for testing Member 1 modules.'

    def add_arguments(self, parser):
        parser.add_argument('--remove', action='store_true', help='Delete the demo records.')

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts['remove']:
            return self.remove()
        self.academics()
        self.people()
        self.students()
        self.timetable_and_attendance()
        self.it_class()
        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready. Demo accounts use password: {DEMO_PASSWORD}'))

    # ------------------------------------------------------------ academics
    def academics(self):
        self.it = _get(Department, {'name': 'Information Technology'}, {'code': 'IT'})
        self.com = _get(Department, {'name': 'Commerce'}, {'code': 'COM'})
        self.cs = Department.objects.get(name='Computer Science')

        past = _get(AcademicYear, {'name': '2025-26'}, {
            'start_date': date(2025, 6, 9), 'end_date': date(2026, 6, 8), 'is_current': False})
        self.year = AcademicYear.objects.get(is_current=True)
        _get(Semester, {'academic_year': past, 'number': 1},
             {'start_date': date(2025, 6, 9), 'end_date': date(2025, 11, 9)})
        _get(Semester, {'academic_year': past, 'number': 2},
             {'start_date': date(2025, 11, 10), 'end_date': date(2026, 6, 8)})
        self.sem1 = Semester.objects.get(academic_year=self.year, number=1)
        _get(Semester, {'academic_year': self.year, 'number': 3},
             {'start_date': date(2026, 6, 10), 'end_date': date(2026, 11, 8)})

        self.btech = Course.objects.get(name='B.Tech')
        self.btit = _get(Course, {'name': 'B.Tech Information Technology'},
                         {'code': 'BTIT', 'department': self.it, 'duration_years': 4})
        self.bcom = _get(Course, {'name': 'B.Com'},
                         {'code': 'BCOM', 'department': self.com, 'duration_years': 3})

        self.sec = {
            'btech_a': Section.objects.get(course=self.btech, name='A', semester__isnull=True),
            'btech_b': Section.objects.get(course=self.btech, name='B', semester__isnull=True),
            'btit_a': _get(Section, {'course': self.btit, 'semester': self.sem1, 'name': 'A'}, {'capacity': 60}),
            'btit_b': _get(Section, {'course': self.btit, 'semester': self.sem1, 'name': 'B'}, {'capacity': 60}),
            'bcom_a': _get(Section, {'course': self.bcom, 'semester': self.sem1, 'name': 'A'}, {'capacity': 40}),
        }

    # --------------------------------------------------------------- people
    def user(self, username, role, first, last, status=User.Status.ACTIVE, reason=''):
        user = User.objects.filter(username=username).first()
        if user:
            return user
        user = User.objects.create_user(
            username=username, email=f'{username}@{DOMAIN}', password=DEMO_PASSWORD,
            first_name=first, last_name=last, role=role)
        if status != User.Status.ACTIVE:
            user.status, user.status_reason = status, reason
            user.save()
        return user

    def people(self):
        self.faculty = []
        for n, (first, last, dept, desig) in enumerate([
            ('Neha', 'Kapoor', self.cs, 'Associate Professor'),
            ('Suresh', 'Iyer', self.it, 'Assistant Professor'),
        ], start=1):
            u = self.user(f'demo.faculty{n}', User.Role.FACULTY, first, last)
            self.faculty.append(_get(Faculty, {'user': u}, {
                'employee_id': f'F90{n}', 'department': dept, 'designation': desig,
                'joining_date': date(2020, 7, 1)}))
        # A faculty login with no faculty record yet, and non-active accounts for the admin screens
        self.user('demo.faculty3', User.Role.FACULTY, 'Anita', 'Rao')
        self.user('demo.suspended', User.Role.STUDENT, 'Sam', 'Suspended',
                  User.Status.SUSPENDED, 'Under review')
        self.user('demo.deactivated', User.Role.STUDENT, 'Dina', 'Deactivated',
                  User.Status.INACTIVE, 'Left the college')

    # ------------------------------------------------------------- students
    def students(self):
        admin = User.objects.filter(role=User.Role.ADMIN).order_by('id').first()
        # (section key, course, department, year of study)
        plan = (
            [('btech_a', self.btech, self.cs, 1)] * 3
            + [('btech_b', self.btech, self.cs, 1)] * 2
            + [('btit_a', self.btit, self.it, 1)] * 4
            + [('btit_b', self.btit, self.it, 2)] * 3
            + [('bcom_a', self.bcom, self.com, 1)] * 3
        )
        for i, (sec, course, dept, year) in enumerate(plan):
            username = f'demo.student{i + 1:02d}'
            if Student.objects.filter(user__username=username).exists():
                continue
            u = self.user(username, User.Role.STUDENT, FIRST[i % len(FIRST)], LAST[i % len(LAST)])
            Student.objects.create(
                user=u, enrollment_number=f'DEMO{i + 1:04d}', created_by=admin,
                date_of_birth=date(2007 - year // 2, (i % 12) + 1, (i % 27) + 1),
                gender=['MALE', 'FEMALE'][i % 2],
                phone=f'+91 98000 {10000 + i}', address=f'{i + 10}, Demo Nagar, Pune',
                guardian_name=f'{LAST[i % len(LAST)]} (guardian)', guardian_phone=f'+91 98100 {10000 + i}',
                department=dept, course=course, semester=self.sem1, section=self.sec[sec],
                year_of_study=year, admission_date=date(2026 - year + 1, 8, 1))

        # A student not yet placed in any class (to test Enrollment)
        if not Student.objects.filter(user__username='demo.unassigned').exists():
            u = self.user('demo.unassigned', User.Role.STUDENT, 'Uma', 'Unassigned')
            Student.objects.create(user=u, enrollment_number='DEMO0100', created_by=admin)

        # Two archived students (account switched off, as the archive endpoint does)
        for n in (1, 2):
            username = f'demo.archived{n}'
            if Student.objects.filter(user__username=username).exists():
                continue
            u = self.user(username, User.Role.STUDENT, 'Archie', f'Past{n}',
                          User.Status.INACTIVE, 'Graduated')
            Student.objects.create(
                user=u, enrollment_number=f'DEMO02{n:02d}', created_by=admin,
                department=self.cs, course=self.btech, semester=self.sem1,
                section=self.sec['btech_a'], year_of_study=4,
                record_status=Student.RecordStatus.ARCHIVED, archived_at=timezone.now(),
                archive_reason='Graduated')

    # ------------------------------------------- timetable + attendance data
    def timetable_and_attendance(self):
        """
        Gives B.Tech section A (where the existing students student1 and
        asha.menon sit) a week of classes and ten weeks of attendance, so the
        student dashboard's attendance and timetable panels show real data.
        """
        section = self.sec['btech_a']
        faculty = self.faculty[0]
        base = [
            ('DEMO-CS101', 'Data Structures', 'Room 204'),
            ('DEMO-CS102', 'Database Systems', 'Room 108'),
            ('DEMO-CS103', 'Operating Systems', 'Room 206'),
            ('DEMO-MA101', 'Engineering Mathematics', 'Hall B'),
        ]
        subjects = []
        for code, name, _room in base:
            s = _get(Subject, {'code': code}, {
                'name': name, 'department': self.cs, 'semester': self.sem1, 'section': section})
            _get(SubjectAllocation, {'subject': s, 'faculty': faculty})
            subjects.append(s)

        # Mon..Sat, two or three classes a day, never overlapping
        slots = [(time(9, 0), time(10, 0)), (time(10, 0), time(11, 0)), (time(11, 30), time(12, 30))]
        days = list(Timetable.Day.values)
        entries = []
        for d, day in enumerate(days):
            for k, (start, end) in enumerate(slots[: 2 + (d % 2)]):
                i = (d + k) % len(subjects)
                entries.append(_get(Timetable, {'section': section, 'day': day, 'start_time': start}, {
                    'subject': subjects[i], 'faculty': faculty, 'end_time': end, 'room': base[i][2]}))

        # Ten weeks of past sessions on the timetabled days, with repeatable attendance
        rng = random.Random(2026)
        roster = list(Student.objects.filter(section=section, record_status='ACTIVE'))
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())
        for week in range(10, 0, -1):
            for e in entries:
                when = monday - timedelta(weeks=week) + timedelta(days=days.index(e.day))
                session, created = AttendanceSession.objects.get_or_create(
                    subject=e.subject, section=section, attendance_date=when,
                    session_number=1 + (e.start_time.hour > 10),
                    defaults={'faculty': faculty})
                if not created:
                    continue
                AttendanceRecord.objects.bulk_create([
                    AttendanceRecord(
                        session=session, student=st,
                        status=rng.choices(['PRESENT', 'LATE', 'ABSENT'], [78, 7, 15])[0])
                    for st in roster])

    # --------------------------------------- a second class, for Member 2 tests
    def it_class(self):
        """
        B.Tech IT section A, taught by demo.faculty2 (F902): two subjects, three
        days of timetable and six weeks of attendance. demo.student06 is kept
        well under 75% so the low-attendance reports have someone to show, and a
        few absences are corrected so the correction history has entries.
        """
        section = self.sec['btit_a']
        faculty = self.faculty[1]
        rows = [
            ('DEMO-IT101', 'Computer Networks', 'Room 301'),
            ('DEMO-IT102', 'Software Engineering', 'Lab 2'),
        ]
        subjects = []
        for code, name, _room in rows:
            s = _get(Subject, {'code': code}, {
                'name': name, 'department': self.it, 'semester': self.sem1, 'section': section})
            _get(SubjectAllocation, {'subject': s, 'faculty': faculty})
            subjects.append(s)

        entries = []
        slots = [
            ('MONDAY', 0, time(9, 0), time(10, 0)),
            ('WEDNESDAY', 1, time(9, 0), time(10, 0)),
            ('FRIDAY', 0, time(10, 0), time(11, 0)),
            ('FRIDAY', 1, time(11, 30), time(12, 30)),
        ]
        for day, i, start, end in slots:
            entries.append(_get(Timetable, {'section': section, 'day': day, 'start_time': start}, {
                'subject': subjects[i], 'faculty': faculty, 'end_time': end, 'room': rows[i][2]}))

        rng = random.Random(77)
        roster = list(Student.objects.filter(section=section, record_status='ACTIVE').order_by('enrollment_number'))
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())
        days = list(Timetable.Day.values)
        for week in range(6, 0, -1):
            for e in entries:
                when = monday - timedelta(weeks=week) + timedelta(days=days.index(e.day))
                session, created = AttendanceSession.objects.get_or_create(
                    subject=e.subject, section=section, attendance_date=when,
                    session_number=1 + (e.start_time.hour > 10), defaults={'faculty': faculty})
                if not created:
                    continue
                AttendanceRecord.objects.bulk_create([
                    AttendanceRecord(session=session, student=st, status=(
                        rng.choices(['PRESENT', 'ABSENT'], [45, 55])[0] if st.user.username == 'demo.student06'
                        else rng.choices(['PRESENT', 'LATE', 'ABSENT'], [80, 8, 12])[0]))
                    for st in roster])

        admin = User.objects.filter(role=User.Role.ADMIN).order_by('id').first()
        absent = AttendanceRecord.objects.filter(
            session__subject__code__startswith='DEMO-IT', status='ABSENT',
            corrections__isnull=True).order_by('id')[:3]
        for record in absent:
            AttendanceCorrection.objects.create(
                attendance_record=record, previous_status='ABSENT', new_status='PRESENT',
                reason='Student was present; marked by mistake', updated_by=admin)
            record.status = 'PRESENT'
            record.save()

    # --------------------------------------------------------------- remove
    def remove(self):
        AttendanceSession.objects.filter(subject__code__startswith='DEMO-').delete()
        Timetable.objects.filter(subject__code__startswith='DEMO-').delete()
        SubjectAllocation.objects.filter(subject__code__startswith='DEMO-').delete()
        Subject.objects.filter(code__startswith='DEMO-').delete()
        Student.objects.filter(user__username__startswith='demo.').delete()
        Faculty.objects.filter(user__username__startswith='demo.').delete()
        User.objects.filter(username__startswith='demo.').delete()
        Section.objects.filter(course__name__in=DEMO_COURSES).delete()
        Course.objects.filter(name__in=DEMO_COURSES).delete()
        Semester.objects.filter(academic_year__name='2025-26').delete()
        AcademicYear.objects.filter(name='2025-26').delete()
        Semester.objects.filter(academic_year__is_current=True, number=3, start_date=date(2026, 6, 10)).delete()
        Department.objects.filter(name__in=DEMO_DEPARTMENTS).delete()
        self.stdout.write(self.style.SUCCESS('Demo data removed.'))
