"""
Events: time validation.

Run: python manage.py test events --settings=config.test_settings
"""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts.testing import BaseAPITest
from events.models import Event


class EventTimeTests(BaseAPITest):
    def payload(self, **extra):
        start = timezone.now() + timedelta(days=10)
        return {
            'title': 'Tech Talk', 'description': 'x', 'venue': 'Hall A',
            'start_datetime': start.isoformat(),
            'end_datetime': (start + timedelta(hours=3)).isoformat(),
            'registration_deadline': (start - timedelta(days=2)).isoformat(),
            **extra,
        }

    def create(self, **extra):
        return self.as_faculty().post(reverse('event-list'), self.payload(**extra), format='multipart')

    def test_valid_event_is_created(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)

    def test_end_before_start_is_rejected(self):
        start = timezone.now() + timedelta(days=10)
        res = self.create(start_datetime=start.isoformat(),
                          end_datetime=(start - timedelta(hours=5)).isoformat())
        self.assertEqual(res.status_code, 400)
        self.assertIn('end_datetime', res.data)
        self.assertEqual(Event.objects.count(), 0)

    def test_end_equal_to_start_is_rejected(self):
        start = (timezone.now() + timedelta(days=10)).isoformat()
        res = self.create(start_datetime=start, end_datetime=start)
        self.assertEqual(res.status_code, 400)

    def test_registration_must_close_before_the_event_starts(self):
        start = timezone.now() + timedelta(days=10)
        res = self.create(start_datetime=start.isoformat(),
                          end_datetime=(start + timedelta(hours=2)).isoformat(),
                          registration_deadline=(start + timedelta(hours=1)).isoformat())
        self.assertEqual(res.status_code, 400)
        self.assertIn('registration_deadline', res.data)

    def test_editing_only_the_end_is_checked_against_the_saved_start(self):
        event = Event.objects.get(pk=self.create().data['id'])
        bad = (event.start_datetime - timedelta(hours=1)).isoformat()
        res = self.as_admin().patch(reverse('event-detail', args=[event.id]),
                                    {'end_datetime': bad}, format='multipart')
        self.assertEqual(res.status_code, 400, res.data)
        event.refresh_from_db()
        self.assertGreater(event.end_datetime, event.start_datetime)

    def test_editing_other_fields_still_works(self):
        event = Event.objects.get(pk=self.create().data['id'])
        res = self.as_admin().patch(reverse('event-detail', args=[event.id]),
                                    {'venue': 'Hall B'}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
