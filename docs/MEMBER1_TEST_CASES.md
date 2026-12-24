# Member 1: test cases and demo data

Covers every Member 1 item in *Modules.pdf*: Authentication (M1-01 to M1-13), Student Management (M1-14 to M1-25), Academic Structure (M1-26 to M1-32) and the Student Dashboard (M1-33 to M1-39).

## How to run

```powershell
cd backend
python manage.py test --settings=config.test_settings      # all 609 tests, about 2 seconds
python manage.py test accounts students academics dashboard --settings=config.test_settings
```

The tests use a throw-away in-memory database (`config/test_settings.py`), so they never touch the shared PostgreSQL data and can never send a real email. Test names start with the requirement ID, for example `test_m1_22_ids_are_generated_in_sequence`, so you can run one requirement with `-k m1_22`.

## Demo data

```powershell
python manage.py seed_demo_data            # add it (safe to run twice)
python manage.py seed_demo_data --remove   # take it out again
```

It only adds records and never edits existing ones. Everything it creates is recognisable: usernames start with `demo.`, student IDs with `DEMO`, subject codes with `DEMO-`. All demo accounts use the password `DemoPass#2026`.

| Added | What |
|---|---|
| Departments | Information Technology, Commerce (CS, Mechanical and MCA already existed) |
| Academic years / semesters | 2025-26 (past, not current) with semesters 1 and 2; semester 3 in 2026-27 |
| Courses / sections | B.Tech Information Technology (A, B), B.Com (A) |
| Students | 15 placed across B.Tech, B.Tech IT and B.Com; `demo.unassigned` (no class yet, for Enrollment); `demo.archived1`, `demo.archived2` (archived) |
| Account states | `demo.suspended`, `demo.deactivated`; faculty `demo.faculty1`, `demo.faculty2`, plus `demo.faculty3` (login only, no faculty record) |
| Dashboard data | 4 subjects, a Monday to Saturday timetable and 10 weeks of attendance (150 sessions, 750 records) for B.Tech section A, where `student1` and `asha.menon` sit |

After seeding: 20 active students, 2 archived, 33 users, 5 departments, 4 courses, 6 sections. `student1` shows 83.3% attendance over 150 classes, with real classes on the timetable.

## Requirement coverage

"Auto" = covered by the automated tests above. "Manual" = needs a person in the browser (checklist further down).

| ID | Requirement | Auto | What the tests check |
|---|---|---|---|
| M1-01 | User Login | 5 | all three roles log in; role returned for routing; wrong password, unknown user and blank credentials rejected |
| M1-02 | User Logout | 10 | logout revokes the refresh token on the server: it stops working, logging out twice is harmless, other sessions and users are unaffected, junk or access tokens are rejected |
| M1-03 | User Registration | 10 | admin creates faculty; new account logs in; password never returned; non-admins refused; duplicate username or email (any case), weak password and bad email rejected |
| M1-04 | JWT Authentication | 5 | access and refresh tokens issued; token unlocks protected routes; refresh works; garbage token rejected; `last_login` recorded |
| M1-05 | Role Management | 4 | only ADMIN, FACULTY and STUDENT exist; ADMIN and STUDENT can't be created through the user API; role required |
| M1-06 | Role-Based Access | 7 | students blocked from admin and faculty modules; faculty read-only on academics; only admins archive; `student/me` is student-only; anonymous gets 401 everywhere |
| M1-07 | Password Hashing | 1 | stored value is a salted hash, not the password |
| M1-08 | Forgot Password | 6 | known email gets a link; unknown email gets the identical answer (no account probing); case-insensitive; suspended accounts get no link; rate limit (5 per hour) |
| M1-09 | Reset Password | 6 | link verifies; tampered or bad token rejected; new password works and old one stops; a link works once; weak password rejected |
| M1-10 | Profile Management | 2 | each user sees only their own profile; no password in the response |
| M1-11 | Update Profile | 6 | name and email editable; role, status and username can't be changed; email stays unique; blank first name and bad email rejected |
| M1-12 | Account Status | 10 | suspend, deactivate and reactivate; login refused with the reason; `is_active` follows status; admin can't change their own status; admin-only; existing tokens stop working |
| M1-13 | Change Password | 7 | changes password; old one stops working; wrong current, same password and weak password rejected; login required |
| M1-14 | Add Student | 10 | account and record created together; new student can log in; admin and faculty can add, students can't; required fields; duplicates; a failed registration leaves no orphan account |
| M1-15 | Student Registration | 9 | personal and academic details stored; date of birth in the past; year 1 to 8; section must match course and semester; section fills in course and semester |
| M1-16 | View Students | 6 | pagination without repeats; empty list; archived hidden by default; students can't list |
| M1-17 | Student Details | 3 | complete profile; 404 for unknown ID; students can't open others' profiles |
| M1-18 | Update Student | 11 | edit personal and account details; unique email and ID; consistency rules on edit; username and password not editable; delete refused (405) |
| M1-19 | Delete/Deactivate | 10 | archive hides the record and switches off the account; nothing deleted; double archive refused; restore reverses it; admin-only; archived students skipped by enrollment |
| M1-20 | Search Students | 8 | by first or last name, email, student ID, course, department; case-insensitive; partial; no match gives empty |
| M1-21 | Filter Students | 10 | by department, course, year, semester, section; filters combine with each other and with search; junk values ignored; dropdown options |
| M1-22 | Student ID Generation | 8 | `SC<year><0001>` sequence; preview doesn't reserve; unique; custom ID accepted; clash rejected; archived IDs not reused; sequence continues past hand-typed numbers |
| M1-23 | Student Profile | 3 | student sees their own; no record gives 404; read-only |
| M1-24 | Bulk Import (CSV) | 23 | template download; valid rows imported; generated passwords work; dry run creates nothing; invalid rows skipped and listed; bad, duplicate and unknown values flagged; wrong columns, empty, non-UTF-8, over 1 MB, `;` separators; permissions |
| M1-25 | Student Enrollment | 14 | assign by IDs or by filters; section brings course and semester; only the fields sent change; mismatched course or semester refused; archived skipped; permissions |
| M1-26 | Add Department | 9 | create; name required; duplicate name or code (any case); head must be faculty; admin-only |
| M1-27 | Edit Department | 6 | edit; rename shows up on student profiles; duplicate name refused; faculty can't edit; no delete |
| M1-28 | View Departments | 6 | admin and faculty list; student counts; search; stable ordering across pages (see finding 3) |
| M1-29 | Manage Courses | 9 | create; unique name and code; duration 1 to 8; filters; student counts; rename flows to students; can't delete a course that has students |
| M1-30 | Manage Semesters | 9 | create; number 1 to 12 and unique per year; dates inside the year; filter by year; section count |
| M1-31 | Manage Sections | 10 | create; unique per course and semester (any case); capacity above 0; filters; student counts; database constraint |
| M1-32 | Academic Year | 9 | create; end after start; no overlap; only one current year (also enforced by the database); can't shrink past its semesters |
| M1-33 | Profile Summary | 3 | own data only; student with no placement still loads |
| M1-34 | Attendance Summary | 8 | late counts as attended; the spec's 40/32/80% example; no classes gives 0% not an error; subject and month filters; own records only |
| M1-35 | Today's Timetable | 8 | only the requested day and the student's own section; ordered by time; includes subject, faculty, room and times; empty day; invalid day; Sunday handling (finding 2) |
| M1-36 to 38 | Assignments, Notices, Events panels | 4 | the feeds respond for students and need login. The dashboard still shows **sample data** for these three panels |
| M1-39 | Academic Overview | 2 | semester, year, dates, course duration; follows enrollment changes |

## Manual UI checklist (browser)

Start both servers (`python manage.py runserver`, `npm run dev`), then sign in with the demo accounts.

| # | Steps | Expected |
|---|---|---|
| 1 | Sign in as `demo.student01` | lands on the student dashboard |
| 2 | Sign in as `demo.faculty1` | lands on the faculty area, not the admin one |
| 3 | Sign in as an admin | lands on the admin area |
| 4 | Open `/admin` while signed in as a student | redirected away |
| 5 | Sign in as `demo.suspended` | message says the account is suspended, with the reason |
| 6 | Sign in as `demo.deactivated` | message says it is deactivated |
| 7 | Sign out, then press the browser Back button | protected pages don't reappear |
| 8 | Forgot password with a real address, open the link, set a new password | can sign in with it; reusing the link fails |
| 9 | Profile page: change name, then change password | saved; new password works |
| 10 | Admin, Students: search `demo`, apply each filter, page through | lists update; counts match |
| 11 | Register a student with a blank ID | gets the next `SC<year>` number |
| 12 | Import the template CSV: preview, then confirm | rows listed, then created; passwords shown once |
| 13 | Archive `demo.student03`, then restore it | disappears from the list; reappears under archived, then active |
| 14 | Enroll `demo.unassigned` into a section | profile shows the new course, semester, section |
| 15 | Academics: add a department, course, semester, section and year | each appears in lists and in student dropdowns |
| 16 | As `student1`: open the dashboard | Attendance about 83%; Monday to Saturday shows classes, Sunday shows "No classes today" |
| 17 | Narrow the browser to phone width | no horizontal scroll on the dashboard or the lists |

## Findings from this round

1. **Logout now revokes the refresh token (M1-02, fixed).** It used to only clear the browser's tokens, so a copied refresh token kept working for a day. The new `POST /api/auth/logout/` revokes it (this needs `python manage.py migrate` once, already done on the shared database). The short-lived access token still runs out on its own after 30 minutes.
2. **The timetable API crashed whenever it had data (Member 2's code, fixed).** `timetable/serializers.py` asked `Section` for a `year` field that doesn't exist, so `/api/timetable/my/` returned a 500 as soon as one class existed. Fixed by removing that field (nothing in the frontend used it). It also silently broke the dashboard's classes panel. Related: the API rejects `day=SUNDAY`, so the dashboard now skips that request on Sundays.
3. **Department, course and section lists had no stable order (fixed).** Adding the student counts dropped the default ordering, so pages could repeat or skip rows. Fixed with an explicit `order_by` in `academics/views.py`.
4. **Assignments, notices and events panels are now connected to their real APIs** (merged from the `bhavesh` branch). No sample data remains on the dashboard.
5. **Events could be saved ending before they started (fixed).** The create form's serializer never checked the times. It now rejects an end before the start and a registration deadline after the start, and edits are checked against the saved times. Two existing events (IDs 3 and 4) still have bad times saved and need correcting by whoever owns them.
6. **Students saw every published notice (fixed).** Notices now respect their audience: everyone, or the student's own department, semester or section, or the student by name. Older notices with no audience set stay visible to everyone. Faculty see their own notices plus those for everyone or for them.
7. **Admins couldn't start an attendance session (fixed).** The marking screen sent no faculty for an admin and the API answered 400. It now uses the signed-in faculty member, or the subject's only allocated faculty member.
8. **Passwords in Modules.pdf.** The PDF contains working admin, faculty and student passwords. Treat the file as sensitive and don't commit it.
