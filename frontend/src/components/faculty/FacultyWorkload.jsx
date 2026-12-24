import { useEffect, useState } from "react";
import api from "../../services/api";

const DAYS = [
  ["MONDAY", "Mon"],
  ["TUESDAY", "Tue"],
  ["WEDNESDAY", "Wed"],
  ["THURSDAY", "Thu"],
  ["FRIDAY", "Fri"],
  ["SATURDAY", "Sat"],
];

function Stat({ label, value, hint }) {
  return (
    <div className="rounded-lg bg-background px-4 py-3">
      <dt className="text-sm text-ink-secondary">{label}</dt>
      <dd className="tnum mt-0.5 text-2xl font-semibold tracking-[-0.02em]">{value}</dd>
      {hint && <p className="text-xs text-ink-muted">{hint}</p>}
    </div>
  );
}

/**
 * A faculty member's teaching load: subjects and classes they are assigned,
 * and how many periods and hours that is across the week.
 */
function FacultyWorkload({ facultyId }) {
  const [load, setLoad] = useState(null); // null = loading
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .get(`/faculty/${facultyId}/workload/`)
      .then((res) => !cancelled && setLoad(res.data))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [facultyId]);

  const busiest = load ? Math.max(1, ...Object.values(load.periods_by_day)) : 1;

  return (
    <section className="mt-4 rounded-xl border border-line bg-surface p-6" aria-labelledby="workload-title">
      <h2 id="workload-title" className="text-[0.9375rem] font-semibold">
        Workload
      </h2>

      {failed ? (
        <p role="alert" className="mt-3 text-sm text-danger">
          Couldn't load the workload.
        </p>
      ) : load === null ? (
        <div className="skeleton mt-4 h-28 rounded-lg" aria-busy="true" aria-label="Loading workload" />
      ) : (
        <>
          <dl className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Subjects" value={load.subjects} />
            <Stat label="Classes" value={load.classes} hint="Sections taught" />
            <Stat label="Periods a week" value={load.periods_per_week} />
            <Stat label="Hours a week" value={load.hours_per_week} />
          </dl>

          {load.periods_per_week > 0 && (
            <div className="mt-6">
              <h3 className="text-sm font-semibold">Periods by day</h3>
              <ul className="mt-2 grid grid-cols-6 gap-2" aria-label="Periods by day">
                {DAYS.map(([key, short]) => {
                  const n = load.periods_by_day[key] ?? 0;
                  return (
                    <li key={key} className="text-center">
                      <div className="flex h-20 items-end justify-center rounded-md bg-background">
                        <div
                          className="w-6 rounded-t bg-primary"
                          style={{ height: `${(n / busiest) * 100}%`, minHeight: n ? "4px" : 0 }}
                          title={`${n} ${n === 1 ? "period" : "periods"}`}
                        />
                      </div>
                      <p className="tnum mt-1 text-sm font-medium">{n}</p>
                      <p className="text-xs text-ink-muted">{short}</p>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          <div className="mt-6 grid gap-6 sm:grid-cols-2">
            <div>
              <h3 className="text-sm font-semibold">Classes</h3>
              {load.class_list.length === 0 ? (
                <p className="mt-2 text-sm text-ink-secondary">No classes assigned yet.</p>
              ) : (
                <ul className="mt-2 divide-y divide-line">
                  {load.class_list.map((c) => (
                    <li key={c.section_id} className="py-2.5">
                      <p className="text-[0.9375rem] font-medium">
                        {c.course} · Section {c.section}
                      </p>
                      <p className="text-sm text-ink-secondary">
                        Semester {c.semester} · {c.subjects.join(", ")}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="text-sm font-semibold">Subjects</h3>
              {load.subject_list.length === 0 ? (
                <p className="mt-2 text-sm text-ink-secondary">No subjects assigned yet.</p>
              ) : (
                <ul className="mt-2 divide-y divide-line">
                  {load.subject_list.map((s) => (
                    <li key={s.id} className="flex items-baseline justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate text-[0.9375rem] font-medium">{s.name}</p>
                        <p className="text-sm text-ink-secondary">
                          {s.code} · {s.department}
                        </p>
                      </div>
                      {!s.is_active && <span className="shrink-0 text-xs text-warning">Inactive</span>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}

export default FacultyWorkload;
