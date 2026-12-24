# Member 2: test cases and demo data

Covers every Member 2 item in *Modules.pdf*: Faculty Management (M2-01 to M2-12), Subject Management (M2-13 to M2-19), Attendance Management (M2-20 to M2-39) and Timetable Management (M2-40 to M2-53).

## How to run

```powershell
cd backend
python manage.py test --settings=config.test_settings                       # everything (all members), about 5 seconds
python manage.py test faculty subjects attendance timetable --settings=config.test_settings   # Member 2 only
```

The tests use a throw-away in-memory database, so they never touch the shared PostgreSQL data. Test names start with the requirement ID, for example `test_m2_38_a_duplicate_session_is_rejected`, so `-k m2_38` runs one requirement.

No test is marked as an expected failure any more: every Member 2 requirement in the PDF now has working code and tests (the ones that were missing are listed under "Gaps closed in this round" at the end).

## Demo data

```powershell
python manage.py seed_demo_data            # add it (safe to run twice)
python manage.py seed_demo_data --remove   # take it out again
```

It only adds records and never edits existing ones; everything it creates is recognisable (`demo.` usernames, `F9xx` faculty IDs, `DEMO-` subject codes). Demo accounts use the password `DemoPass#2026`. The Member 2 part of it:

| Added | What |
|---|---|
| Faculty | `F901` Neha Kapoor (Computer Science), `F902` Suresh Iyer (Information Technology); logins `demo.faculty1`, `demo.faculty2`. `demo.faculty3` has a login but no faculty record, for testing "Add faculty" |
| Subjects | B.Tech section A: Data Structures, Database Systems, Operating Systems, Engineering Mathematics (`DEMO-CS101`, `102`, `103`, `DEMO-MA101`). B.Tech IT section A: Computer Networks, Software Engineering (`DEMO-IT101`, `102`) |
| Allocations | every demo subject is allocated to its faculty member |
| Timetable | B.Tech A: Monday to Saturday, 2 to 3 classes a day (15 entries). B.Tech IT A: Monday, Wednesday and Friday (4 entries). No faculty, room or section clashes |
| Attendance | B.Tech A: 10 weeks (150 sessions, 750 records). B.Tech IT A: 6 weeks (24 sessions, 96 records). `demo.student06` is deliberately low (about 62%) so low-attendance views have someone to show |
| Corrections | 3 absences corrected to present, with reasons, so the correction history has entries |

Totals now: 3 faculty, 7 subjects, 7 allocations, 19 timetable entries, 174 sessions, 846 attendance records, 3 corrections. Log in as `demo.faculty1` to see the B.Tech A classes and `demo.faculty2` for the IT classes.

## Requirement coverage

"Auto" = number of automated tests.

| ID | Requirement | Auto | What the tests check |
|---|---|---|---|
| M2-01 | Add Faculty | 10 | admin creates a record linked to a faculty login; non-admins refused; the account must be an active FACULTY account; one record per account; unique employee ID; required fields |
| M2-02 | Faculty Registration | 3 | qualification, specialization, phone and joining date stored; optional details can be left out; bad date rejected |
| M2-03 | View Faculty | 5 | admin and faculty list; students refused; pagination without repeats; defined order; page size for dropdowns |
| M2-04 | Faculty Profile | 3 | user and department details, no password; faculty can open profiles, students can't; 404 for unknown |
| M2-05 | Update Faculty | 6 | edit details and department; unique ID kept; admin-only; no delete; blank designation refused |
| M2-06 | Deactivate Faculty | 11 | deactivate and reactivate; an inactive faculty member can't be allocated, timetabled or start sessions; **the login is switched off too** (and restored on reactivation, unless an admin suspended it separately) |
| M2-07 | Search Faculty | 5 | by name, employee ID or email; case-insensitive and partial; no match gives empty |
| M2-08 | Filter Faculty | 4 | by department and designation; filters combine with each other and with search |
| M2-09 | Faculty ID Generation | 12 | blank ID gets the next free `F001`, `F002` ...; keeps counting past typed numbers; IDs in other styles (`101`) don't confuse it; typed IDs are uppercased and unique ignoring case; preview endpoint doesn't reserve |
| M2-10 | Faculty Subject Allocation | 8 | assign, duplicate pair refused, inactive subject or faculty refused, remove, filter by faculty or subject, permissions |
| M2-11 | Class Allocation | 2 | a faculty member is assigned to a class (department, semester, section) through the subject; the workload shows the resulting class list |
| M2-12 | Faculty Workload | 11 | `GET /api/faculty/<id>/workload/`: subjects, classes, periods and hours a week, periods by day, class and subject lists; inactive subjects not counted; admin sees anyone, faculty only themselves |
| M2-13 | Add Subject | 6 | create; admin-only; required fields; unknown department, semester or section refused |
| M2-14 | Edit Subject | 5 | edit; code unique but can stay the same; admin-only; blank name refused |
| M2-15 | Delete/Deactivate Subject | 6 | deactivate and reactivate instead of delete; an inactive subject can't be allocated, timetabled or given attendance |
| M2-16 | View Subjects | 7 | admin and faculty list, students refused; search by name or code; pagination; defined order; detail |
| M2-17 | Subject Code | 4 | unique (also in the database), required, at most 20 characters |
| M2-18 | Subject Allocation (to dept, semester, section) | 12 | details shown; filters; move to another section; **a subject's department, semester and section must agree** (checked on create and edit, never blocks deactivating older rows) |
| M2-19 | Faculty Mapping | 5 | mapping listed per subject and per faculty; the PDF's own example (Computer Science, semester 3, section A, DBMS, F001); attendance and timetable both enforce the mapping |
| M2-20 | Create Attendance Session | 11 | admin and faculty create; faculty only for themselves; required fields; subject must match the section; faculty must be allocated; defaults for admins |
| M2-21 | Select Class | 2 | sessions filter by section; the department, semester and section pickers' data exists |
| M2-22 | Select Subject | 2 | sessions filter by subject; subject choices narrow to the class |
| M2-23 | Load Students | 6 | the section's active students in ID order; other sections and archived students left out; existing marks shown; faculty can only load their own sessions |
| M2-24 | Mark Present | 5 | saved; faculty own sessions only; students refused; invalid status refused |
| M2-25 | Mark Absent | 1 | saved |
| M2-26 | Mark Late | 2 | saved; an unmarked status defaults to absent |
| M2-27 | Save Attendance | 11 | all-or-nothing; no duplicate students; can't save twice; other-section and archived students refused; bad requests explained; single-record save |
| M2-28 | Update Attendance | 8 | correction needs a reason; same status needs none; permissions; records can't be deleted |
| M2-29 | View Attendance | 7 | records by session, student and status; details shown; faculty see their own only; students refused; defined order |
| M2-30 | Student Attendance History | 7 | own history only, newest first with subject and date; admin and faculty name the student; permissions |
| M2-31 | Calculate Attendance | 5 | attended over held; late counts as attended; the PDF's example (40 held, 32 attended, 80%); no classes gives 0%; percentage is computed, never typed in |
| M2-32 | Subject-wise Attendance | 7 | per-subject percentage for a student; class report per student and in total; section narrowing; permissions |
| M2-33 | Monthly Attendance | 7 | totals, per-student and per-day breakdown; empty month; filters; month and year validated |
| M2-34 | Attendance Warnings | 17 | `GET /api/attendance/reports/low/`: students below the threshold (default 75, adjustable), lowest first, with "classes to recover"; filters by subject, section, semester, month and search; every report also carries `below_threshold` |
| M2-35 | Attendance Search | 6 | records searchable by enrollment number or name; case-insensitive and partial; combines with filters; faculty only within their own sessions |
| M2-36 | Attendance Filtering | 5 | sessions and records filter by subject, date, semester and section, and the filters combine |
| M2-37 | Attendance Report | 1 | class-wise (subject report with section) and student-wise reports both exist |
| M2-38 | Duplicate Session Validation | 4 | same subject, section, date and period refused (API and database); another period, subject or day allowed |
| M2-39 | Correction History | 6 | every change logged newest first with who, why and when; filter to one record; faculty see their own; students refused |
| M2-40 | Create Timetable | 2 | a whole Monday to Saturday week can be built for a section |
| M2-41 | Add Timetable Entry | 8 | create; admin-only; required fields; Monday to Saturday only; end after start; subject must match the section |
| M2-42 | Edit Timetable | 4 | edit room and time; an entry doesn't clash with itself; edits validated like new entries; admin-only |
| M2-43 | Delete Timetable Entry | 4 | delete; admin-only; the slot can be reused; no PUT |
| M2-44 | Assign Faculty | 3 | faculty must be allocated to the subject; inactive faculty refused |
| M2-45 | Assign Subject | 2 | inactive subject refused; one subject per entry |
| M2-46 | Assign Classroom | 1 | room stored and required |
| M2-47 | View Student Timetable | 8 | the student's own section only, whole week; can't peek at other sections; no section, no record or archived gives nothing; can't open other sections' entries |
| M2-48 | View Faculty Timetable | 3 | only their own classes; can't filter to see colleagues; no faculty record gives nothing |
| M2-49 | Daily Timetable | 3 | `?day=` filter (any case); empty day; invalid day refused |
| M2-50 | Weekly Timetable | 8 | every day returned with what a grid needs; **Monday first** (not alphabetical), times in order within a day; admin filters by section, faculty and day |
| M2-51 | Faculty Conflict Detection | 1 | a faculty member can't teach two sections at once, even with a different room |
| M2-52 | Room Conflict Detection | 3 | same room can't be used twice at once, across sections, ignoring case |
| M2-53 | Section Conflict Detection | 1 | a section can't have two classes at once (plus overlap, containment and back-to-back cases) |

## Manual UI checklist (browser)

Start both servers, then sign in with the demo accounts.

| # | Steps | Expected |
|---|---|---|
| 1 | Admin: Faculty, open the list, search `Kapoor`, filter by department | list narrows; counts match |
| 2 | Admin: add a faculty member using `demo.faculty3` | saved; appears in the list |
| 3 | Admin: open a faculty profile, edit the designation, deactivate | changes show; the member disappears from allocation pickers |
| 4 | Admin: Subjects, add one, edit it, deactivate it | listed; inactive subject marked |
| 5 | Admin: allocate a subject to a faculty member twice | the second attempt is refused with a message |
| 6 | Admin: Timetable, add a class that overlaps an existing one (same section, then same faculty, then same room) | each is refused with its own message |
| 7 | Faculty (`demo.faculty1`): open the marking screen for B.Tech A, Data Structures, today | the 3 students load with nothing pre-marked |
| 8 | Mark present, absent and late, save, then reopen the same class | the saved marks load; saving again is refused |
| 9 | Admin: open the marking screen and start a session | works for a subject with one allocated faculty member |
| 10 | Correct an absence without a reason, then with one | refused, then saved; the correction appears in the history |
| 11 | Open session list, filter by subject and date | list narrows |
| 12 | Faculty: open their timetable (daily and weekly) | only their classes, Monday to Saturday |
| 13 | Student (`student1`): open the timetable | the whole B.Tech A week |
| 14 | Admin: view the Subject report for `DEMO-IT101` | `demo.student06` is the lowest, about 58% |
| 15 | Narrow the browser to phone width | no horizontal scroll on the attendance and timetable pages |
| 16 | Student (`student1`): open **Attendance** in the menu | overall %, warning if below 75, by subject, by month and every class; filters work |
| 17 | Faculty or admin: Attendance, then **Low attendance** | lowest students first; change the minimum %, subject, section; search by name or ID |
| 18 | Admin: open a faculty profile | a Workload card with subjects, classes, periods and hours |
| 19 | Admin: add a faculty member leaving Employee ID blank | the next `F0xx` ID is assigned |
| 20 | Admin: deactivate a faculty member, then try to sign in as them | sign-in is refused with a "deactivated" message |

## Who marks attendance

Faculty and admins mark it; students never mark their own. A student's job is only to read it: the new **Attendance** page (student menu) shows their overall percentage against the minimum, each subject, each month and every class they were marked for. The dashboard keeps its attendance summary panels.

## Findings

Fixed in the first round: a second faculty record for one account no longer crashes with a 500 (it answers 400); the faculty, subject and allocation lists now have a defined order; admins can start attendance sessions.

### Gaps closed in this round

1. **Deactivating faculty now switches off their login** (M2-06), like archiving a student does, and reactivating restores it unless an admin suspended the account separately.
2. **Subjects are checked against their section** (M2-18): the section's semester and the course's department must match the subject's. Older records are not blocked from being deactivated or renamed.
3. **Faculty IDs are generated** (M2-09) when left blank (`F001`, `F002` ...).
4. **Faculty workload** (M2-12) and class allocation (M2-11): new endpoint and a Workload card on the faculty profile.
5. **Low-attendance warnings** (M2-34): new report endpoint and page, plus a `below_threshold` flag on every attendance report. The threshold is 75 by default and can be set with `ATTENDANCE_THRESHOLD`.
6. **Attendance search** (M2-35) and a **semester filter** (M2-36).
7. **The weekly timetable comes back Monday first** instead of alphabetically.
8. **Logout revokes the refresh token on the server** (M1-02). This needs one database step: `python manage.py migrate` (adds the token-blacklist tables). It has already been run on the shared database; teammates using the same database don't need to repeat it.

### Also fixed on the way

9. **The attendance marking screen could crash** when a faculty member opened it: it returned early before some of its hooks ran, which makes React throw "rendered more hooks than during the previous render" once the faculty profile finished loading. It also tried to create a session before the faculty profile had loaded. Both are fixed.
10. **The student Attendance page didn't exist**, so students had no way to see their history, subject-wise or monthly attendance. Added.

### Still open

Nothing from this round. The attendance screens still have a few unused-variable lint notes, which don't affect how they work.
