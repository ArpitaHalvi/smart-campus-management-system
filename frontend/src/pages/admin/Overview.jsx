import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatDistanceToNow } from "date-fns";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../../services/api";
import PageHeader, { AddButtons } from "../../components/admin/PageHeader";
import { ROLE_LABEL, fullName } from "../../components/admin/labels";

const ROLE_ROWS = { FACULTY: "Faculty", STUDENT: "Students", ADMIN: "Admins" };

/** A count that drills into the matching filtered list; zero stays plain. */
function Count({ value, role, status }) {
  if (!value) return <span className="text-ink-muted">0</span>;
  const q = new URLSearchParams();
  if (role) q.set("role", role);
  if (status) q.set("status", status);
  return (
    <Link
      to={`/admin/users?${q}`}
      className="rounded-sm font-medium underline-offset-4 hover:text-primary hover:underline"
    >
      {value}
    </Link>
  );
}

function Overview() {
  const [stats, setStats] = useState(null);
  const [waiting, setWaiting] = useState(null);
  const [failed, setFailed] = useState(false);
  const [dashboard, setDashboard] = useState(null);
  const [dashboardFailed, setDashboardFailed] = useState(false);
  const [filters, setFilters] = useState({
    date_from: "",
    date_to: "",
    department: "",
    semester: "",
  });

  useEffect(() => {
    let cancelled = false;
    api
      .get("/dashboard/", { params: Object.fromEntries(Object.entries(filters).filter(([, value]) => value)) })
      .then((response) => {
        if (cancelled) return;
        setDashboard(response.data);
        setDashboardFailed(false);
      })
      .catch(() => !cancelled && setDashboardFailed(true));
    return () => {
      cancelled = true;
    };
  }, [filters]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.get("/auth/users/stats/"),
      api.get("/auth/users/", { params: { status: "never" } }),
    ])
      .then(([s, w]) => {
        if (cancelled) return;
        setStats(s.data);
        setWaiting(w.data.results.slice(0, 6));
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <PageHeader
        title="Overview"
        description="College activity, student enrollment, and account status."
        actions={<AddButtons />}
      />

      <section aria-label="Dashboard filters" className="mt-5 flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4">
        <label className="grid gap-1 text-sm text-ink-secondary">
          From
          <input
            type="date"
            value={filters.date_from}
            onChange={(event) => setFilters((current) => ({ ...current, date_from: event.target.value }))}
            className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink"
          />
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          To
          <input
            type="date"
            value={filters.date_to}
            onChange={(event) => setFilters((current) => ({ ...current, date_to: event.target.value }))}
            className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink"
          />
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Department
          <select
            value={filters.department}
            onChange={(event) => setFilters((current) => ({ ...current, department: event.target.value }))}
            className="h-10 min-w-44 rounded-lg border border-line-strong bg-surface px-3 text-ink"
          >
            <option value="">All departments</option>
            {dashboard?.filters.departments.map((department) => (
              <option key={department.id} value={department.id}>{department.name}</option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Semester
          <select
            value={filters.semester}
            onChange={(event) => setFilters((current) => ({ ...current, semester: event.target.value }))}
            className="h-10 min-w-44 rounded-lg border border-line-strong bg-surface px-3 text-ink"
          >
            <option value="">All semesters</option>
            {dashboard?.filters.semesters.map((semester) => (
              <option key={semester.id} value={semester.id}>
                Semester {semester.number} · {semester.academic_year__name}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => setFilters({ date_from: "", date_to: "", department: "", semester: "" })}
          className="h-10 cursor-pointer rounded-lg px-3 text-sm font-medium text-primary hover:bg-primary/5"
        >
          Clear filters
        </button>
      </section>

      {dashboardFailed && (
        <p role="alert" className="mt-4 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger">
          Couldn't load dashboard analytics. Check that the backend is running.
        </p>
      )}

      <section aria-label="Dashboard statistics" className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Total students", "total_students"],
          ["Total faculty", "total_faculty"],
          ["Departments", "total_departments"],
          ["Active subjects", "total_subjects"],
          ["Active students", "active_students"],
          ["Active faculty", "active_faculty"],
          ["Today's classes", "todays_classes"],
          ["Today's attendance", "todays_attendance"],
          ["Pending assignments", "pending_assignments"],
          ["Upcoming events", "upcoming_events"],
          ["Active notices", "active_notices"],
        ].map(([label, key]) => {
          const value = dashboard?.stats[key];
          const empty = value === null || value === undefined;
          const detail = dashboard?.stats.todays_attendance_detail;
          return (
            <article key={key} className="rounded-xl border border-line bg-surface p-4">
              <h2 className="text-sm font-medium text-ink-secondary">{label}</h2>
              <p className="mt-2 text-2xl font-semibold">
                {empty ? "—" : key === "todays_attendance" ? `${value}%` : value}
              </p>
              {key === "todays_attendance" && dashboard && (
                <p className="mt-1 text-xs text-ink-muted">
                  {detail.total
                    ? `${detail.present} present · ${detail.late} late · ${detail.absent} absent`
                    : "No attendance marked today"}
                </p>
              )}
            </article>
          );
        })}
      </section>

      <section aria-label="Dashboard charts" className="mt-4 grid gap-4 lg:grid-cols-2">
        <ChartCard title="Student distribution by department">
          {dashboard?.student_distribution.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dashboard.student_distribution} margin={{ top: 8, right: 12, left: -20, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="department" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="students" name="Students" fill="#1f5c4b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Enrollment trends">
          {dashboard?.enrollment_trends.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dashboard.enrollment_trends} margin={{ top: 8, right: 12, left: -20, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="students" name="Enrolled" stroke="#1f5c4b" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Faculty distribution by department">
          {dashboard?.faculty_distribution.length ? (
            <BarsChart data={dashboard.faculty_distribution} xKey="department" bars={[["faculty", "Faculty", "#1f5c4b"]]} integers />
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Attendance trend">
          {dashboard?.attendance_trends.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dashboard.attendance_trends} margin={{ top: 8, right: 12, left: -20, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(value) => `${value}%`} />
                <Line type="monotone" dataKey="percentage" name="Attendance" stroke="#1f5c4b" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Attendance by department">
          {dashboard?.department_attendance.length ? (
            <BarsChart data={dashboard.department_attendance} xKey="department" bars={[["percentage", "Attendance %", "#1f5c4b"]]} percent />
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Assignment status">
          {dashboard?.assignment_status.some((row) => row.count) ? (
            <BarsChart data={dashboard.assignment_status} xKey="status" bars={[["count", "Submissions", "#1f5c4b"]]} integers />
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
        <ChartCard title="Event participation">
          {dashboard?.event_participation.length ? (
            <BarsChart
              data={dashboard.event_participation} xKey="event" integers
              bars={[["registered", "Registered", "#1f5c4b"], ["attended", "Attended", "#c58a1a"]]}
            />
          ) : <ChartEmpty loading={!dashboard} />}
        </ChartCard>
      </section>

      {dashboard?.recent_activities.length > 0 && (
        <section className="mt-4 rounded-xl border border-line bg-surface p-4">
          <h2 className="font-semibold">Recent activity</h2>
          <ul className="mt-2 divide-y divide-line">
            {dashboard.recent_activities.map((activity) => (
              <li key={activity.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
                <span className="font-medium">{activity.title} <span className="font-normal text-ink-secondary">· {activity.detail}</span></span>
                <time className="text-ink-muted">{formatDistanceToNow(new Date(activity.created_at), { addSuffix: true })}</time>
              </li>
            ))}
          </ul>
        </section>
      )}

      {failed && (
        <p
          role="alert"
          className="mt-5 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger"
        >
          Couldn't load the dashboard. Check that the backend is running.
        </p>
      )}

      <div className="mt-5 grid items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        {/* Register: role by account state */}
        <section
          aria-labelledby="register-h"
          className="overflow-hidden rounded-xl border border-line bg-surface"
        >
          <h2 id="register-h" className="px-4 pt-4 pb-3 font-semibold">
            Register
          </h2>
          <table className="w-full text-left text-[0.9375rem]">
            <thead>
              <tr className="border-y border-line text-sm text-ink-secondary">
                <th scope="col" className="h-10 px-4 font-medium">Role</th>
                <th scope="col" className="h-10 px-3 text-right font-medium">People</th>
                <th scope="col" className="h-10 px-3 text-right font-medium">Suspended</th>
                <th scope="col" className="h-10 px-3 text-right font-medium">Deactivated</th>
                <th scope="col" className="h-10 px-4 text-right font-medium">Not signed in</th>
              </tr>
            </thead>
            <tbody>
              {stats
                ? stats.by_role.map((r) => (
                    <tr key={r.role} className="border-b border-line">
                      <th scope="row" className="h-11 px-4 font-normal">
                        {ROLE_ROWS[r.role]}
                      </th>
                      <td className="px-3 text-right">
                        <Count value={r.total} role={r.role} />
                      </td>
                      <td className="px-3 text-right">
                        <Count value={r.suspended} role={r.role} status="suspended" />
                      </td>
                      <td className="px-3 text-right">
                        <Count value={r.inactive} role={r.role} status="inactive" />
                      </td>
                      <td className="px-4 text-right">
                        <Count value={r.never_signed_in} role={r.role} status="never" />
                      </td>
                    </tr>
                  ))
                : [0, 1, 2].map((i) => (
                    <tr key={i} className="border-b border-line">
                      <td colSpan={5} className="px-4 py-2">
                        <div className="skeleton h-8 rounded-md" />
                      </td>
                    </tr>
                  ))}
            </tbody>
            {stats && (
              <tfoot>
                <tr className="bg-background font-medium">
                  <th scope="row" className="h-11 px-4 text-left font-medium">
                    Everyone
                  </th>
                  <td className="px-3 text-right">{stats.total}</td>
                  <td className="px-3 text-right">{stats.suspended}</td>
                  <td className="px-3 text-right">{stats.inactive}</td>
                  <td className="px-4 text-right">{stats.never_signed_in}</td>
                </tr>
              </tfoot>
            )}
          </table>
        </section>

        {/* Accounts handed out but not used yet */}
        <section
          aria-labelledby="waiting-h"
          className="rounded-xl border border-line bg-surface p-4"
        >
          <h2 id="waiting-h" className="font-semibold">
            Waiting to sign in
          </h2>
          <p className="mt-1 text-sm text-ink-secondary">
            Accounts created but never used. Worth a nudge.
          </p>

          {waiting === null ? (
            <div className="mt-4 space-y-2">
              {[0, 1, 2].map((i) => (
                <div key={i} className="skeleton h-11 rounded-md" />
              ))}
            </div>
          ) : waiting.length === 0 ? (
            <p className="mt-5 text-ink-secondary">
              Everyone with an account has signed in at least once.
            </p>
          ) : (
            <>
              <ul className="mt-3 divide-y divide-line">
                {waiting.map((u) => (
                  <li
                    key={u.id}
                    className="flex items-baseline justify-between gap-4 py-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[0.9375rem] font-medium">
                        {fullName(u)}
                      </p>
                      <p className="truncate text-sm text-ink-secondary">
                        {ROLE_LABEL[u.role]}
                      </p>
                    </div>
                    <p className="shrink-0 text-sm text-ink-muted">
                      {formatDistanceToNow(new Date(u.date_joined), {
                        addSuffix: true,
                      })}
                    </p>
                  </li>
                ))}
              </ul>
              <Link
                to="/admin/users?status=never"
                className="mt-3 inline-block rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline"
              >
                See all {stats?.never_signed_in ?? ""}
              </Link>
            </>
          )}
        </section>
      </div>
    </>
  );
}

function ChartCard({ title, children }) {
  return (
    <section className="rounded-xl border border-line bg-surface p-4">
      <h2 className="font-semibold">{title}</h2>
      <div className="mt-3 h-64">{children}</div>
    </section>
  );
}

function BarsChart({ data, xKey, bars, integers = false, percent = false }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 12, left: -20, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey={xKey} tick={{ fontSize: 12 }} />
        <YAxis allowDecimals={!integers} domain={percent ? [0, 100] : undefined} tick={{ fontSize: 12 }} />
        <Tooltip formatter={percent ? (value) => `${value}%` : undefined} />
        {bars.map(([key, name, fill]) => <Bar key={key} dataKey={key} name={name} fill={fill} radius={[4, 4, 0, 0]} />)}
      </BarChart>
    </ResponsiveContainer>
  );
}

function ChartEmpty({ loading }) {
  return (
    <div className="flex h-full items-center justify-center rounded-lg bg-background px-5 text-center text-sm text-ink-secondary">
      {loading ? "Loading chart…" : "No data for these filters."}
    </div>
  );
}

export default Overview;
