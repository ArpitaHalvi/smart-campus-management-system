# Smart Campus API reference (modules M3 and M4 additions)

Interactive docs: `/api/docs/` (Swagger) and `/api/schema/` (OpenAPI) on the running backend.
All endpoints need `Authorization: Bearer <access token>` from `POST /api/auth/token/`.
Roles are `ADMIN`, `FACULTY`, `STUDENT`. Insufficient role returns **403**, never 500.

Assignments, notices and events accept `multipart/form-data` (the frontend sends `FormData`);
a plain JSON body to these write endpoints returns 415.

## Assignments `/api/assignments/`

| Method and path | Who | Notes |
|---|---|---|
| `GET assignments/` | all | Students see published assignments for their section. |
| `POST assignments/` | FACULTY | Requires `subject` (id). The subject must be active, in the same section and semester, and allocated to the faculty member. `attachment`: pdf/doc/docx, max 10 MB. |
| `GET/PATCH/DELETE assignments/{id}/` | creator / ADMIN | |
| `POST assignments/{id}/publish/`, `unpublish/` | creator / ADMIN | |
| `GET assignments/{id}/submissions/` | FACULTY, ADMIN | **Class-wide**: one row per active student in the section. Students who have not submitted appear with `id: null`, `status: "pending"`. |
| `GET assignments/{id}/submission_stats/` | FACULTY, ADMIN (students get 403) | `total, submitted, on_time, late, evaluated, awaiting_evaluation, pending`. |
| `GET assignments/{id}/download_attachment/` | audience | |
| `POST submissions/` | STUDENT | Late status is decided by `submitted_at > deadline`. |
| `PATCH submissions/{id}/` | STUDENT (own) | Resubmits the file; same rules as POST, clears any grade. Faculty PATCH is the same as `evaluate`. Others get 403. |
| `POST submissions/{id}/evaluate/` | assignment creator | `marks_obtained`, `feedback`, `feedback_visible`. |
| `GET submissions/my_submissions/` | STUDENT | |

Students never receive `marks_obtained` or `feedback` until the result is published (`feedback_visible`); they are returned as `null` / `""`.

## Notices `/api/notices/`

Create and update accept `audience_data`, a JSON list (a JSON string inside multipart):

```json
[{"audience_type": "ALL"},
 {"audience_type": "DEPARTMENT", "department": 1},
 {"audience_type": "SEMESTER", "semester": 2},
 {"audience_type": "SECTION", "section": 3},
 {"audience_type": "STUDENT", "user": 10}, {"audience_type": "FACULTY", "user": 4}]
```

Referenced departments, semesters, sections and users must exist; `expires_at` may not be in the past.
On update, supplying `audience_data` replaces all audiences. A notice with **no** audience rows is
visible to everyone (legacy behaviour); use the seeding command below to retire those.

Actions: `publish/`, `unpublish/`, `pin/`, `unpin/`, `active/`, `categories/`.

## Events `/api/events/`

| Path | Notes |
|---|---|
| `events/`, `events/{id}/` | Status (`UPCOMING/ONGOING/COMPLETED`) is recalculated from dates on read; `CANCELLED` is never overwritten. |
| `events/upcoming/`, `events/past/` | |
| `events/{id}/registrations/` | Organizer / ADMIN. |
| `events/{id}/registrations/export/?export_format=csv|pdf` | Organizer / ADMIN. |
| `events/{id}/registration_stats/` | |
| `registrations/` (POST) | Duplicate registration returns 400 "already registered" before the capacity check (403). |
| `registrations/{id}/cancel/`, `registrations/my_registrations/` | |

## Dashboard `GET /api/dashboard/` (ADMIN)

Optional filters: `department`, `semester`, `date`. Returns `stats` (`total_subjects`, `todays_classes`,
`todays_attendance` as a percentage, `todays_attendance_detail`, `pending_assignments`, `upcoming_events`,
`active_notices`, ...), `faculty_distribution`, `attendance_trends`, `department_attendance`,
`assignment_status`, `event_participation`, typed `recent_activities`, and `unavailable_metrics` (empty when
everything is computed).

## Reports `/api/reports/` (ADMIN only)

| Report | JSON | Export |
|---|---|---|
| Students | `students/` | `students/export/` |
| Faculty (adds employee id, department, designation, subjects, periods and hours per week) | `faculty/` | `faculty/export/` |
| Attendance (overall, departments, subjects, months, paginated students; `low`, `threshold`) | `attendance/` | `attendance/export/` |
| Assignments (department, subject, faculty, section, semester, date, search, published; late submissions) | `assignments/` | `assignments/export/` |
| Events (events, participants, trend) | `events/` | `events/export/` |

Every export takes `?export_format=csv` (default) or `?export_format=pdf` plus the same filters as the JSON
report. Do not use `?format=`, which Django REST framework reserves for renderer selection.
CSV cells beginning with `= + - @` are prefixed to prevent spreadsheet formula injection.

## Management commands

```
python manage.py seed_demo_data                # demo campus data
python manage.py seed_notices --list           # show notices and their audiences
python manage.py seed_notices --purge-legacy   # delete notices that have no audience
python manage.py seed_notices                  # create targeted sample notices (idempotent)
python manage.py seed_notices --dry-run        # preview, nothing saved
```

## Tests

```
cd backend
python manage.py test --settings=config.test_settings
cd ../frontend && npm run lint && npm run build
```

## Frontend routes added for ADMIN

`/admin/assignments`, `/admin/notices`, `/admin/events` (with detail, new, edit, registrations),
`/admin/reports`, `/admin/reports/{students,faculty,attendance,assignments,events}`.
