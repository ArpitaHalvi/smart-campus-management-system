"""
Replace legacy notices with properly targeted ones.

    python manage.py seed_notices --list            # show what exists
    python manage.py seed_notices --purge-legacy    # delete notices with no audience rows
    python manage.py seed_notices                   # create the sample notices (idempotent)
    python manage.py seed_notices --purge-legacy --dry-run

A "legacy" notice is one with no audience rows; the visibility rules treat those
as "everyone", which is why they are the ones worth removing.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from academics.models import Department, Section, Semester
from notices.models import Notice, NoticeAudience

SAMPLES = [
    ('Welcome to the new academic session', 'GENERAL', 'ALL', True,
     'Classes begin as per the published timetable. Please check your dashboard daily.'),
    ('Mid-term examination schedule', 'EXAMINATION', 'SEMESTER', False,
     'Mid-term examinations start next month. The detailed datesheet is on the notice board.'),
    ('Department meeting - faculty only', 'ADMINISTRATIVE', 'FACULTY_ALL', False,
     'All faculty members are requested to attend the department meeting on Friday.'),
    ('Section assignment submission reminder', 'ACADEMIC', 'SECTION', False,
     'Please submit pending assignments before their deadlines to avoid late marking.'),
    ('Department seminar series', 'EVENTS', 'DEPARTMENT', False,
     'A guest seminar series is planned for the department this term.'),
]


class Command(BaseCommand):
    help = 'List, purge legacy (audience-less) notices, and seed targeted sample notices.'

    def add_arguments(self, parser):
        parser.add_argument('--list', action='store_true', help='Only list notices and exit.')
        parser.add_argument('--purge-legacy', action='store_true',
                            help='Delete notices that have no audience rows.')
        parser.add_argument('--no-seed', action='store_true', help='Do not create sample notices.')
        parser.add_argument('--dry-run', action='store_true', help='Show changes without saving.')

    def handle(self, *args, **opts):
        legacy = Notice.objects.filter(audiences__isnull=True)
        if opts['list']:
            for n in Notice.objects.all().order_by('id'):
                kinds = ', '.join(n.audiences.values_list('audience_type', flat=True)) or 'NONE (legacy)'
                self.stdout.write(f'#{n.id} {n.title[:60]!r} -> {kinds}')
            self.stdout.write(f'{Notice.objects.count()} notices, {legacy.count()} legacy.')
            return

        with transaction.atomic():
            if opts['purge_legacy']:
                self.stdout.write(f'Deleting {legacy.count()} legacy notice(s).')
                legacy.delete()
            if not opts['no_seed']:
                self._seed()
            if opts['dry_run']:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING('Dry run: nothing saved.'))

    def _seed(self):
        admin = User.objects.filter(role='ADMIN', is_active=True).order_by('id').first()
        if admin is None:
            raise CommandError('No active admin user exists to author the notices.')
        dept = Department.objects.order_by('id').first()
        semester = Semester.objects.order_by('id').first()
        section = Section.objects.order_by('id').first()
        now = timezone.now()
        made = 0
        for title, category, kind, pinned, body in SAMPLES:
            if Notice.objects.filter(title=title).exists():
                continue
            rows = []
            if kind == 'ALL':
                rows = [dict(audience_type='ALL')]
            elif kind == 'SEMESTER' and semester:
                rows = [dict(audience_type='SEMESTER', semester=semester)]
            elif kind == 'SECTION' and section:
                rows = [dict(audience_type='SECTION', section=section)]
            elif kind == 'DEPARTMENT' and dept:
                rows = [dict(audience_type='DEPARTMENT', department=dept)]
            elif kind == 'FACULTY_ALL':
                rows = [dict(audience_type='FACULTY', user=u)
                        for u in User.objects.filter(role='FACULTY', is_active=True)]
            if not rows:
                self.stdout.write(f'Skipped {title!r}: no target data available.')
                continue
            notice = Notice.objects.create(
                title=title, category=category, content=body, description=body[:120],
                is_published=True, published_at=now, is_pinned=pinned,
                expires_at=now + timedelta(days=60), created_by=admin)
            for row in rows:
                NoticeAudience.objects.create(notice=notice, **row)
            made += 1
        self.stdout.write(self.style.SUCCESS(f'Created {made} sample notice(s).'))
