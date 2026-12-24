import { format, startOfWeek, subWeeks, parseISO } from "date-fns";

/**
 * Turns what the backend returns (the student's attendance report and today's
 * timetable) into the shapes the dashboard panels draw.
 */

export const ATTENDANCE_MINIMUM = 75; // percent a student must keep
const WEEKS_SHOWN = 12;

/**
 * How many more classes can be missed and still stay at the minimum, or, if
 * already below it, how many in a row must be attended to get back.
 */
export function attendanceStanding(attended, held, minimum = ATTENDANCE_MINIMUM) {
  const m = minimum / 100;
  const percent = held ? (attended / held) * 100 : 0;
  if (percent >= minimum) {
    return { percent, safe: true, count: Math.max(0, Math.floor(attended / m - held)) };
  }
  return { percent, safe: false, count: Math.ceil((m * held - attended) / (1 - m)) };
}

const isAttended = (record) => record.status === "PRESENT" || record.status === "LATE";

/** From GET /attendance/reports/student/. Returns null when no class has been marked yet. */
export function buildAttendance(report, now = new Date()) {
  const records = report?.records ?? [];
  if (records.length === 0) return null;

  const bySubject = new Map();
  const byWeek = new Map();

  for (const r of records) {
    const present = isAttended(r) ? 1 : 0;

    const subject = bySubject.get(r.subject) ?? { name: r.subject_name, attended: 0, held: 0 };
    subject.attended += present;
    subject.held += 1;
    bySubject.set(r.subject, subject);

    const weekStart = startOfWeek(parseISO(r.attendance_date), { weekStartsOn: 1 });
    const week = byWeek.get(weekStart.getTime()) ?? { date: weekStart, attended: 0, held: 0 };
    week.attended += present;
    week.held += 1;
    byWeek.set(weekStart.getTime(), week);
  }

  const subjects = [...bySubject.values()]
    .map((s) => ({ ...s, ...attendanceStanding(s.attended, s.held) }))
    .sort((a, b) => a.percent - b.percent); // weakest first: that's where attention goes

  const earliest = subWeeks(startOfWeek(now, { weekStartsOn: 1 }), WEEKS_SHOWN - 1).getTime();
  const weekly = [...byWeek.values()]
    .filter((w) => w.date.getTime() >= earliest)
    .sort((a, b) => a.date - b.date)
    .map((w) => ({ date: w.date, value: Math.round((w.attended / w.held) * 100) }));

  const attended = report.attended;
  const held = report.total_sessions;

  return { attended, held, overall: attendanceStanding(attended, held), subjects, weekly };
}

const toMinutes = (hhmm) => {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
};

const facultyName = (u) => `${u.first_name} ${u.last_name}`.trim() || "Faculty";

/** From GET /timetable/my/?day=…, ordered by start time. Times arrive as "HH:MM:SS". */
export function buildTimetable(entries) {
  return entries
    .map((e) => {
      const start = e.start_time.slice(0, 5);
      const end = e.end_time.slice(0, 5);
      return {
        id: e.id,
        start,
        end,
        startMin: toMinutes(start),
        endMin: toMinutes(end),
        subject: e.subject_details.name,
        room: e.room,
        faculty: facultyName(e.faculty_details.user_details),
      };
    })
    .sort((a, b) => a.startMin - b.startMin);
}

// The timetable runs Monday to Saturday; the backend rejects SUNDAY, so there is nothing to ask for
const DAYS = [null, "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"];

/** The backend's name for the weekday of `date`, or null on a Sunday. */
export const dayName = (date) => DAYS[date.getDay()];

const rows = (res) => res.data.results ?? res.data;

/**
 * Assignments still open for this student, soonest deadline first.
 * `assignments` is GET /assignments/assignments/ (their section, published only);
 * `submissions` is GET /assignments/submissions/ (their own). Anything already
 * handed in is left out: this panel is about what still needs doing.
 */
export function buildAssignments(assignments, submissions, now = new Date()) {
  const handedIn = new Set(
    submissions.filter((s) => ["submitted", "late", "evaluated"].includes(s.status)).map((s) => s.assignment),
  );
  return assignments
    .filter((a) => !a.is_archived && !handedIn.has(a.id) && parseISO(a.deadline) >= now)
    .map((a) => ({
      id: a.id,
      title: a.title,
      course: a.subject_name || "General",
      due: parseISO(a.deadline),
      status: "Not submitted",
    }))
    .sort((a, b) => a.due - b.due);
}

/** From GET /notices/notices/ (already pinned first, then newest). */
export function buildNotices(notices) {
  return notices.map((n) => ({
    id: n.id,
    title: n.title,
    kind: n.category_display,
    from: n.created_by_name || "Administration",
    when: parseISO(n.published_at || n.created_at),
    pinned: n.is_pinned,
  }));
}

/** Events that haven't finished yet, soonest first. From GET /events/events/. */
export function buildEvents(events, now = new Date()) {
  return events
    // "not over yet" also counts a future start, since some events are saved with an end before their start
    .filter((e) => (parseISO(e.end_datetime) >= now || parseISO(e.start_datetime) >= now) && e.status !== "CANCELLED")
    .map((e) => {
      const start = parseISO(e.start_datetime);
      return { id: e.id, title: e.title, where: e.venue, date: start, time: format(start, "HH:mm") };
    })
    .sort((a, b) => a.date - b.date);
}

export { rows };
