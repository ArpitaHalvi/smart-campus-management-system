import { useEffect, useMemo, useState } from "react";
import { format, parseISO } from "date-fns";
import api from "../../services/api";
import PageHeader from "../admin/PageHeader";
import Select from "../ui/Select";
import Panel, { Empty } from "../student-dashboard/Panel";
import { attendanceStanding } from "../student-dashboard/liveData";

const STATUS = {
  PRESENT: { label: "Present", tone: "bg-success/10 text-success" },
  LATE: { label: "Late", tone: "bg-warning/10 text-warning" },
  ABSENT: { label: "Absent", tone: "bg-danger/10 text-danger" },
};

const PAGE = 20;
const classes = (n) => `${n} ${n === 1 ? "class" : "classes"}`;
const attended = (r) => r.status === "PRESENT" || r.status === "LATE";

/** A bar whose fill is the true ratio, with a tick at the minimum. */
function Bar({ percent, threshold, warn }) {
  return (
    <div className="relative h-2 rounded-full bg-surface-secondary" role="img" aria-label={`${Math.round(percent)} percent`}>
      <div
        className={`absolute inset-y-0 left-0 rounded-full ${warn ? "bg-warning" : "bg-primary"}`}
        style={{ width: `${Math.min(percent, 100)}%` }}
      />
      <span aria-hidden="true" className="absolute -top-0.5 -bottom-0.5 w-px bg-ink" style={{ left: `${threshold}%` }} />
    </div>
  );
}

/** Totals for a list of records, as { attended, held, percent }. */
function tally(records) {
  const held = records.length;
  const got = records.filter(attended).length;
  return { attended: got, held, percent: held ? (got / held) * 100 : 0 };
}

/**
 * The student's own attendance: where they stand against the minimum, how each
 * subject and each month looks, and every class they were marked for.
 * Students never mark attendance; faculty do. This is a read-only view.
 */
function StudentAttendance() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [subject, setSubject] = useState("");
  const [month, setMonth] = useState("");
  const [shown, setShown] = useState(PAGE);

  useEffect(() => {
    let cancelled = false;
    api
      .get("/attendance/reports/student/")
      .then((res) => !cancelled && setData(res.data))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  const records = useMemo(() => data?.records ?? [], [data]);
  const threshold = data?.threshold ?? 75;

  const subjects = useMemo(() => {
    const by = new Map();
    for (const r of records) {
      const s = by.get(r.subject) ?? { id: r.subject, name: r.subject_name, records: [] };
      s.records.push(r);
      by.set(r.subject, s);
    }
    return [...by.values()]
      .map((s) => ({ ...s, ...tally(s.records), ...attendanceStanding(tally(s.records).attended, s.records.length, threshold) }))
      .sort((a, b) => a.percent - b.percent); // weakest first: that's where attention goes
  }, [records, threshold]);

  const months = useMemo(() => {
    const by = new Map();
    for (const r of records) {
      const key = r.attendance_date.slice(0, 7);
      by.set(key, [...(by.get(key) ?? []), r]);
    }
    return [...by.entries()].sort(([a], [b]) => b.localeCompare(a)).map(([key, list]) => ({ key, ...tally(list) }));
  }, [records]);

  const history = useMemo(
    () =>
      records.filter(
        (r) => (!subject || String(r.subject) === subject) && (!month || r.attendance_date.startsWith(month)),
      ),
    [records, subject, month],
  );

  const overall = data ? attendanceStanding(data.attended, data.total_sessions, threshold) : null;
  const filterChanged = (setter) => (value) => {
    setter(value);
    setShown(PAGE);
  };

  return (
    <>
      <PageHeader title="Attendance" description="How many classes you have attended, subject by subject and month by month." />

      {failed ? (
        <p role="alert" className="mt-5 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger">
          Couldn't load your attendance. Check that the backend is running.
        </p>
      ) : data === null ? (
        <div className="mt-6 space-y-4" aria-busy="true" aria-label="Loading attendance">
          <div className="skeleton h-44 rounded-xl" />
          <div className="skeleton h-64 rounded-xl" />
        </div>
      ) : data.total_sessions === 0 ? (
        <div className="mt-6 rounded-xl border border-line bg-surface p-5">
          <Empty title="No attendance yet" hint="It will appear here once your faculty marks the first class." />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <Panel title="Overall">
              <div className="mt-4 flex items-baseline gap-1">
                <span className="tnum text-4xl leading-none font-semibold tracking-[-0.03em]">
                  {data.attendance_percentage.toFixed(1)}
                </span>
                <span className="text-lg font-medium text-ink-secondary">%</span>
              </div>
              <p className="mt-2 text-[0.9375rem] text-ink-secondary">
                {data.below_threshold ? (
                  <span role="alert" className="font-medium text-danger">
                    Below the {threshold}% minimum. Attend the next {classes(overall.count)} in a row to recover.
                  </span>
                ) : (
                  <>
                    Above the {threshold}% minimum. You can miss{" "}
                    <span className="font-medium text-ink">{classes(overall.count)}</span> and stay above it.
                  </>
                )}
              </p>
              <div className="mt-4">
                <Bar percent={data.attendance_percentage} threshold={threshold} warn={data.below_threshold} />
                <div className="relative mt-1.5 h-4 text-xs text-ink-muted">
                  <span className="absolute left-0">0%</span>
                  <span className="absolute -translate-x-1/2" style={{ left: `${threshold}%` }}>
                    {threshold}% minimum
                  </span>
                  <span className="absolute right-0">100%</span>
                </div>
              </div>
              <dl className="tnum mt-4 grid grid-cols-3 divide-x divide-line border-t border-line pt-4 text-center">
                {[
                  ["Present", data.present],
                  ["Late", data.late],
                  ["Absent", data.absent],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-sm text-ink-secondary">{label}</dt>
                    <dd className="text-lg font-semibold">{value}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-xs text-ink-muted">
                Late counts as attended. {data.attended} of {data.total_sessions} classes.
              </p>
            </Panel>

            <Panel title="By month">
              <table className="mt-3 w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-ink-secondary">
                    <th scope="col" className="h-9 font-medium">Month</th>
                    <th scope="col" className="h-9 text-right font-medium">Attended</th>
                    <th scope="col" className="h-9 text-right font-medium">%</th>
                  </tr>
                </thead>
                <tbody>
                  {months.map((m) => (
                    <tr key={m.key} className="border-b border-line last:border-b-0">
                      <td className="py-2">{format(parseISO(`${m.key}-01`), "MMMM yyyy")}</td>
                      <td className="tnum py-2 text-right text-ink-secondary">
                        {m.attended}/{m.held}
                      </td>
                      <td className={`tnum py-2 text-right font-medium ${m.percent < threshold ? "text-warning" : ""}`}>
                        {Math.round(m.percent)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          </div>

          <div className="space-y-4 lg:col-span-7">
            <Panel title="By subject">
              <ul className="mt-2 divide-y divide-line">
                {subjects.map((s) => (
                  <li key={s.id} className="py-3">
                    <div className="flex items-baseline justify-between gap-3">
                      <p className="truncate text-[0.9375rem] font-medium">{s.name}</p>
                      <p className={`tnum shrink-0 text-[0.9375rem] font-semibold ${s.safe ? "" : "text-warning"}`}>
                        {Math.round(s.percent)}%
                      </p>
                    </div>
                    <div className="mt-1.5">
                      <Bar percent={s.percent} threshold={threshold} warn={!s.safe} />
                    </div>
                    <p className="tnum mt-1.5 flex justify-between text-sm">
                      <span className={s.safe ? "text-ink-secondary" : "font-medium text-warning"}>
                        {s.safe ? `Safe to miss ${s.count}` : `Attend next ${s.count}`}
                      </span>
                      <span className="text-xs text-ink-muted">
                        {s.attended}/{s.held}
                      </span>
                    </p>
                  </li>
                ))}
              </ul>
            </Panel>

            <Panel title="Every class">
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Select
                  label="Subject"
                  value={subject}
                  onChange={filterChanged(setSubject)}
                  placeholder="All subjects"
                  options={subjects.map((s) => ({ value: String(s.id), label: s.name }))}
                  className="w-48"
                />
                <Select
                  label="Month"
                  value={month}
                  onChange={filterChanged(setMonth)}
                  placeholder="All months"
                  options={months.map((m) => ({ value: m.key, label: format(parseISO(`${m.key}-01`), "MMMM yyyy") }))}
                  className="w-44"
                />
              </div>

              {history.length === 0 ? (
                <Empty title="No classes match" hint="Try another subject or month." />
              ) : (
                <>
                  <table className="mt-3 w-full text-left">
                    <thead>
                      <tr className="border-b border-line text-sm text-ink-secondary">
                        <th scope="col" className="h-9 font-medium">Date</th>
                        <th scope="col" className="h-9 font-medium">Subject</th>
                        <th scope="col" className="h-9 text-right font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.slice(0, shown).map((r) => (
                        <tr key={r.id} className="border-b border-line last:border-b-0">
                          <td className="tnum py-2.5 text-sm whitespace-nowrap">
                            {format(parseISO(r.attendance_date), "EEE d MMM yyyy")}
                          </td>
                          <td className="max-w-0 truncate py-2.5 pr-3 text-[0.9375rem]">
                            {r.subject_name}
                            {r.remarks && <span className="block truncate text-xs text-ink-muted">{r.remarks}</span>}
                          </td>
                          <td className="py-2.5 text-right">
                            <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS[r.status]?.tone}`}>
                              {STATUS[r.status]?.label ?? r.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="mt-3 flex items-center justify-between text-sm text-ink-secondary">
                    <p className="tnum">
                      Showing {Math.min(shown, history.length)} of {history.length}
                    </p>
                    {shown < history.length && (
                      <button
                        type="button"
                        onClick={() => setShown((n) => n + PAGE)}
                        className="cursor-pointer rounded-md border border-line-strong px-3 py-1.5 font-medium text-ink hover:bg-surface-secondary"
                      >
                        Show more
                      </button>
                    )}
                  </div>
                </>
              )}
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}

export default StudentAttendance;
