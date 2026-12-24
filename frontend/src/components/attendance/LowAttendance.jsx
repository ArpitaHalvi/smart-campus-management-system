import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Loader2, Search } from "lucide-react";
import api from "../../services/api";
import PageHeader from "../admin/PageHeader";
import Select from "../ui/Select";
import { useAttendanceBase } from "./useAttendanceBase";
import { useSearchInput } from "../../hooks/useSearchInput";

const asList = (res) => (Array.isArray(res.data) ? res.data : (res.data.results ?? []));

/**
 * Students whose attendance is below the minimum, lowest first, with how many
 * classes in a row each needs to attend to get back above it. Faculty see
 * only the students in their own sessions; admins see everyone.
 */
function LowAttendance() {
  const base = useAttendanceBase();
  const [subject, setSubject] = useState("");
  const [section, setSection] = useState("");
  const [threshold, setThreshold] = useState("");
  const [options, setOptions] = useState({ subjects: [], sections: [] });
  const [result, setResult] = useState({ key: null, data: null, failed: false });
  const search = useSearchInput();

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.get("/subjects/", { params: { page_size: 100 } }),
      api.get("/academics/sections/", { params: { page_size: 200 } }),
    ])
      .then(([subs, secs]) => !cancelled && setOptions({ subjects: asList(subs), sections: asList(secs) }))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const query = search.query;
  const requestKey = JSON.stringify([subject, section, threshold, query]);
  const loading = result.key !== requestKey;

  useEffect(() => {
    let cancelled = false;
    api
      .get("/attendance/reports/low/", {
        params: {
          subject: subject || undefined,
          section: section || undefined,
          threshold: threshold || undefined,
          search: query || undefined,
        },
      })
      .then((res) => !cancelled && setResult({ key: requestKey, data: res.data, failed: false }))
      .catch((err) => !cancelled && setResult({ key: requestKey, data: null, failed: err.response?.data ?? true }));
    return () => {
      cancelled = true;
    };
  }, [subject, section, threshold, query, requestKey]);

  const data = result.data;
  const invalid = result.failed && typeof result.failed === "object";

  return (
    <>
      <Link
        to={base.basePath}
        className="mb-4 inline-flex items-center gap-2 rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline"
      >
        <ArrowLeft size={16} aria-hidden="true" /> Back to sessions
      </Link>
      <PageHeader
        title="Low attendance"
        description={
          data
            ? `Students below ${data.threshold}%, lowest first.`
            : "Students whose attendance is under the minimum, lowest first."
        }
      />

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative w-full sm:w-64">
          <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-muted" />
          <input
            type="search"
            aria-label="Search students"
            placeholder="Search by name or student ID"
            value={search.value}
            onChange={(e) => search.update(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search.flush()}
            className="h-10 w-full rounded-lg border border-line-strong bg-surface pr-3 pl-9 text-sm hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>
        <Select
          label="Subject"
          value={subject}
          onChange={setSubject}
          placeholder="All subjects"
          options={options.subjects.map((s) => ({ value: String(s.id), label: `${s.name} (${s.code})` }))}
          className="w-52"
        />
        <Select
          label="Section"
          value={section}
          onChange={setSection}
          placeholder="All sections"
          options={options.sections.map((s) => ({ value: String(s.id), label: `${s.course_name ?? ""} ${s.name}`.trim() }))}
          className="w-44"
        />
        <label className="flex items-center gap-2 text-sm text-ink-secondary">
          Minimum %
          <input
            type="number"
            min="1"
            max="100"
            inputMode="numeric"
            placeholder="75"
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
            className="tnum h-10 w-20 rounded-lg border border-line-strong bg-surface px-3 text-sm text-ink hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </label>
        {loading && (
          <span role="status" className="delayed-in inline-flex items-center gap-2 text-sm text-ink-secondary">
            <Loader2 size={16} className="animate-spin" aria-hidden="true" /> Loading…
          </span>
        )}
      </div>

      <section aria-busy={loading} className="mt-3 overflow-hidden rounded-xl border border-line bg-surface">
        {invalid ? (
          <p role="alert" className="p-5 text-danger">
            {Object.values(result.failed).flat().join(" ")}
          </p>
        ) : result.failed ? (
          <p role="alert" className="p-5 text-danger">
            Couldn't load the report. Check that the backend is running.
          </p>
        ) : data === null ? (
          <div className="space-y-px p-3" aria-busy="true">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skeleton h-14 rounded-md" />
            ))}
          </div>
        ) : data.count === 0 ? (
          <div className="px-6 py-12 text-center">
            <p className="font-medium">Nobody is below {data.threshold}%</p>
            <p className="mt-1 text-ink-secondary">
              {data.students_checked} {data.students_checked === 1 ? "student" : "students"} checked.
            </p>
          </div>
        ) : (
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-line text-sm text-ink-secondary">
                <th scope="col" className="h-10 px-4 font-medium">Student</th>
                <th scope="col" className="hidden h-10 px-3 font-medium sm:table-cell">Section</th>
                <th scope="col" className="h-10 px-3 text-right font-medium">Attended</th>
                <th scope="col" className="h-10 px-3 text-right font-medium">Attendance</th>
                <th scope="col" className="hidden h-10 px-4 text-right font-medium md:table-cell">To recover</th>
              </tr>
            </thead>
            <tbody>
              {data.students.map((s) => (
                <tr key={s.student_id} className="border-b border-line last:border-b-0 hover:bg-background">
                  <td className="max-w-0 px-4 py-2.5">
                    <p className="truncate text-[0.9375rem] font-medium">{s.name}</p>
                    <p className="truncate text-sm text-ink-secondary">{s.enrollment_number}</p>
                  </td>
                  <td className="hidden px-3 text-[0.9375rem] sm:table-cell">{s.section ?? "—"}</td>
                  <td className="tnum px-3 text-right text-[0.9375rem] text-ink-secondary">
                    {s.attended}/{s.total_sessions}
                  </td>
                  <td className="tnum px-3 text-right text-[0.9375rem] font-semibold text-danger">
                    {s.attendance_percentage}%
                  </td>
                  <td className="tnum hidden px-4 text-right text-sm text-ink-secondary md:table-cell">
                    {s.classes_to_recover != null ? `${s.classes_to_recover} in a row` : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {data && data.count > 0 && (
        <p className="tnum mt-3 text-sm text-ink-secondary">
          {data.count} of {data.students_checked} students below {data.threshold}%.
        </p>
      )}
    </>
  );
}

export default LowAttendance;
