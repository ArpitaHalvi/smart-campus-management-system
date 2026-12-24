"""Wrong-role event calls must be a clean 403, never a 500."""
from datetime import timedelta

from django.utils import timezone

from accounts.testing import FacultyOpsBase

EVENTS = '/api/events/events/'


class EventRoleErrorTests(FacultyOpsBase):
    def payload(self):
        now = timezone.now()
        return {'title': 'Fest', 'description': 'd', 'venue': 'Hall',
                'start_datetime': (now + timedelta(days=5)).isoformat(),
                'end_datetime': (now + timedelta(days=5, hours=2)).isoformat(),
                'registration_deadline': (now + timedelta(days=3)).isoformat(), 'max_participants': 10}

    def quiet(self, client):
        client.raise_request_exception = False
        return client

    def make_event(self):
        res = self.as_faculty().post(EVENTS, self.payload(), format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        self.as_faculty().post(f"{EVENTS}{res.data['id']}/publish/")
        return res.data['id']

    def test_student_cannot_create_an_event(self):
        self.assertEqual(self.quiet(self.as_student()).post(EVENTS, self.payload(), format='multipart').status_code, 403)

    def test_student_cannot_edit_or_cancel_an_event(self):
        eid = self.make_event()
        student = self.quiet(self.as_student())
        self.assertEqual(student.patch(f'{EVENTS}{eid}/', {'title': 'x'}, format='multipart').status_code, 403)
        self.assertEqual(student.delete(f'{EVENTS}{eid}/').status_code, 403)

    def test_other_faculty_cannot_edit_or_cancel_an_event(self):
        eid = self.make_event()
        other = self.quiet(self.client_for(self.faculty2))
        self.assertIn(other.patch(f'{EVENTS}{eid}/', {'title': 'x'}, format='multipart').status_code, (403, 404))
        self.assertIn(other.delete(f'{EVENTS}{eid}/').status_code, (403, 404))

    def test_organizer_and_admin_can_still_manage_it(self):
        eid = self.make_event()
        self.assertEqual(self.as_faculty().patch(f'{EVENTS}{eid}/', {'title': 'A'}, format='multipart').status_code, 200)
        self.assertEqual(self.as_admin().patch(f'{EVENTS}{eid}/', {'venue': 'B'}, format='multipart').status_code, 200)
        self.assertEqual(self.as_faculty().delete(f'{EVENTS}{eid}/').status_code, 204)


class EventStatusTests(FacultyOpsBase):
    """M3-67: status follows the clock, and a cancelled event stays cancelled."""

    def make(self, start, end, **extra):
        from .models import Event
        return Event.objects.create(
            title='E', description='d', venue='V', organizer=self.faculty, is_published=True,
            start_datetime=start, end_datetime=end,
            registration_deadline=start - timedelta(hours=1), **extra)

    def test_status_moves_with_time_without_any_save(self):
        from .models import Event
        now = timezone.now()
        upcoming = self.make(now + timedelta(days=2), now + timedelta(days=2, hours=1))
        running = self.make(now - timedelta(hours=1), now + timedelta(hours=1))
        done = self.make(now - timedelta(days=2), now - timedelta(days=1))
        Event.objects.filter(id__in=[upcoming.id, running.id, done.id]).update(status='UPCOMING')
        Event.objects.sync_statuses()
        statuses = {e.id: e.status for e in Event.objects.all()}
        self.assertEqual(statuses[upcoming.id], 'UPCOMING')
        self.assertEqual(statuses[running.id], 'ONGOING')
        self.assertEqual(statuses[done.id], 'COMPLETED')

    def test_the_api_returns_the_current_status(self):
        from .models import Event
        now = timezone.now()
        running = self.make(now - timedelta(hours=1), now + timedelta(hours=1))
        Event.objects.filter(id=running.id).update(status='UPCOMING')
        self.assertEqual(self.as_faculty().get(f'{EVENTS}{running.id}/').data['status'], 'ONGOING')

    def test_cancelling_an_upcoming_event_sticks(self):
        from .models import Event
        now = timezone.now()
        event = self.make(now + timedelta(days=2), now + timedelta(days=2, hours=1))
        self.assertEqual(self.as_faculty().delete(f'{EVENTS}{event.id}/').status_code, 204)
        event.refresh_from_db()
        self.assertEqual(event.status, 'CANCELLED')
        Event.objects.sync_statuses()
        event.refresh_from_db()
        self.assertEqual(event.status, 'CANCELLED')
        self.assertEqual(self.as_student().get(f'{EVENTS}{event.id}/').status_code, 404)

    def test_cannot_register_once_the_event_is_over(self):
        from .models import Event
        now = timezone.now()
        done = self.make(now - timedelta(days=2), now - timedelta(days=1))
        Event.objects.filter(id=done.id).update(status='UPCOMING')
        res = self.as_student().post('/api/events/registrations/', {'event': done.id}, format='json')
        self.assertEqual(res.status_code, 403)


class RegistrationExportTests(FacultyOpsBase):
    """M3-68: the organizer (or an admin) can download the participant list."""

    def setUp(self):
        from .models import Event, EventRegistration
        now = timezone.now()
        self.event = Event.objects.create(
            title='Fest', description='d', venue='V', organizer=self.faculty, is_published=True,
            start_datetime=now + timedelta(days=3), end_datetime=now + timedelta(days=3, hours=2),
            registration_deadline=now + timedelta(days=2))
        EventRegistration.objects.create(event=self.event, student=self.student)
        self.url = f'{EVENTS}{self.event.id}/registrations/export/'

    def test_organizer_downloads_csv(self):
        res = self.as_faculty().get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertIn('csv', res['Content-Type'])
        self.assertIn('SC20260001', res.content.decode('utf-8-sig'))

    def test_pdf_is_available_too(self):
        res = self.as_admin().get(self.url, {'export_format': 'pdf'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Type'], 'application/pdf')
        self.assertTrue(res.content.startswith(b'%PDF'))

    def test_students_and_other_faculty_are_refused(self):
        self.assertEqual(self.as_student().get(self.url).status_code, 403)
        self.assertIn(self.client_for(self.faculty2).get(self.url).status_code, (403, 404))
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get(self.url).status_code, 401)

    def test_bad_format_is_a_400(self):
        self.assertEqual(self.as_admin().get(self.url, {'export_format': 'xls'}).status_code, 400)


class DuplicateRegistrationTests(FacultyOpsBase):
    def make_event(self, capacity):
        from .models import Event
        now = timezone.now()
        return Event.objects.create(
            title='Small', description='d', venue='V', organizer=self.faculty, is_published=True,
            start_datetime=now + timedelta(days=3), end_datetime=now + timedelta(days=3, hours=1),
            registration_deadline=now + timedelta(days=2), max_participants=capacity)

    def register(self, event):
        return self.as_student().post('/api/events/registrations/', {'event': event.id}, format='json')

    def test_duplicate_on_a_full_event_says_already_registered(self):
        event = self.make_event(capacity=1)
        self.assertEqual(self.register(event).status_code, 201)
        res = self.register(event)
        self.assertEqual(res.status_code, 400)
        self.assertIn('already registered', res.data['detail'])

    def test_re_registering_after_cancelling_works_when_there_is_room(self):
        event = self.make_event(capacity=1)
        rid = self.register(event).data['id']
        self.as_student().post(f'/api/events/registrations/{rid}/cancel/')
        self.assertEqual(self.register(event).status_code, 201)

    def test_re_registering_after_cancelling_is_refused_when_someone_took_the_seat(self):
        from accounts.models import User
        from accounts.testing import PASSWORD
        from students.models import Student
        from .models import EventRegistration
        event = self.make_event(capacity=1)
        rid = self.register(event).data['id']
        self.as_student().post(f'/api/events/registrations/{rid}/cancel/')
        other = User.objects.create_user('quick', 'q@t.edu', PASSWORD, role='STUDENT')
        EventRegistration.objects.create(event=event, student=Student.objects.create(
            user=other, enrollment_number='SC77', department=self.dept, course=self.course,
            semester=self.sem1, section=self.sec_a))
        event.update_participant_count()
        self.assertEqual(self.register(event).status_code, 403)
