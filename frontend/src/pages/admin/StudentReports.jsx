import { useEffect, useState } from "react";
import { Download, Printer, Search } from "lucide-react";
import api from "../../services/api";
import PageHeader from "../../components/admin/PageHeader";

const PAGE_SIZE = 25;

function StudentReports() {
  const [filters, setFilters] = useState({
    search: "",
    department: "",
    semester: "",
    section: "",
    account_status: "all",
    record: "all",
  });
  const [options, setOptions] = useState({ departments: [], semesters: [], sections: [] });
  const [report, setReport] = useState(null);
  const [page, setPage] = useState(1);
  const [loadedKey, setLoadedKey] = useState(null);
  const [failed, setFailed] = useState(false);
  const [exporting, setExporting] = useState(false);
  const requestKey = JSON.stringify([filters, page]);
  const loading = loadedKey !== requestKey;

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.get("/students/filter-options/"),
      api.get("/academics/semesters/", { params: { page_size: 200 } }),
    ])
      .then(([studentOptions, semesterResponse]) => {
        if (cancelled) return;
        setOptions({
          departments: studentOptions.data.departments,
          sections: studentOptions.data.sections,
          semesters: semesterResponse.data.results,
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .get("/reports/students/", {
        params: {
          ...Object.fromEntries(Object.entries(filters).filter(([, value]) => value && value !== "all")),
          page,
          page_size: PAGE_SIZE,
        },
      })
      .then((response) => {
        if (cancelled) return;
        setReport(response.data);
        setFailed(false);
        setLoadedKey(requestKey);
      })
      .catch(() => {
        if (cancelled) return;
        setFailed(true);
        setLoadedKey(requestKey);
      });
    return () => {
      cancelled = true;
    };
  }, [filters, page, requestKey]);

  const updateFilter = (key, value) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };

  const exportCsv = async () => {
    setExporting(true);
    try {
      const response = await api.get("/reports/students/export/", {
        params: Object.fromEntries(Object.entries(filters).filter(([, value]) => value && value !== "all")),
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "student-report.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch {
      setFailed(true);
    } finally {
      setExporting(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil((report?.count ?? 0) / PAGE_SIZE));

  return (
    <>
      <PageHeader
        title="Student reports"
        description="Search and filter student enrollment and account status."
        actions={
          <div className="print:hidden flex gap-2">
            <button type="button" onClick={() => window.print()} className="inline-flex h-10 items-center gap-2 rounded-lg border border-line-strong px-4 text-sm font-medium hover:bg-surface-secondary">
              <Printer size={16} aria-hidden="true" /> Print / Save PDF
            </button>
            <button
              type="button"
              onClick={exportCsv}
              disabled={exporting || !report?.count}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-white hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Download size={16} aria-hidden="true" />
              {exporting ? "Preparing CSV…" : "Export CSV"}
            </button>
          </div>
        }
      />

      <section aria-label="Report filters" className="print:hidden mt-5 flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4">
        <label className="relative min-w-56 flex-1 text-sm text-ink-secondary">
          Search students
          <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-9 left-3 text-ink-muted" />
          <input
            type="search"
            value={filters.search}
            onChange={(event) => updateFilter("search", event.target.value)}
            placeholder="Name, student ID, email"
            className="mt-1 h-10 w-full rounded-lg border border-line-strong bg-surface pr-3 pl-9 text-ink"
          />
        </label>
        <ReportSelect label="Department" value={filters.department} onChange={(value) => updateFilter("department", value)}>
          <option value="">All departments</option>
          {options.departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}
        </ReportSelect>
        <ReportSelect label="Semester" value={filters.semester} onChange={(value) => updateFilter("semester", value)}>
          <option value="">All semesters</option>
          {options.semesters.map((semester) => (
            <option key={semester.id} value={semester.id}>
              Semester {semester.number} · {semester.academic_year_name}
            </option>
          ))}
        </ReportSelect>
        <ReportSelect label="Section" value={filters.section} onChange={(value) => updateFilter("section", value)}>
          <option value="">All sections</option>
          {options.sections.map((section) => <option key={section} value={section}>{section}</option>)}
        </ReportSelect>
        <ReportSelect label="Account" value={filters.account_status} onChange={(value) => updateFilter("account_status", value)}>
          <option value="all">All accounts</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="suspended">Suspended</option>
        </ReportSelect>
        <ReportSelect label="Record" value={filters.record} onChange={(value) => updateFilter("record", value)}>
          <option value="all">All records</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </ReportSelect>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Admitted from
          <input type="date" value={filters.date_from} onChange={(event) => updateFilter("date_from", event.target.value)} className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink" />
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Admitted to
          <input type="date" value={filters.date_to} onChange={(event) => updateFilter("date_to", event.target.value)} className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink" />
        </label>
      </section>

      {failed && (
        <p role="alert" className="mt-4 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger">
          Couldn't load the student report. Please try again.
        </p>
      )}

      <section aria-busy={loading} className="mt-4 overflow-x-auto rounded-xl border border-line bg-surface">
        <table className="w-full min-w-[850px] text-left">
          <thead>
            <tr className="border-b border-line text-sm text-ink-secondary">
              <th className="h-11 px-4 font-medium">Student</th>
              <th className="px-3 font-medium">Student ID</th>
              <th className="px-3 font-medium">Department</th>
              <th className="px-3 font-medium">Semester</th>
              <th className="px-3 font-medium">Section</th>
              <th className="px-3 font-medium">Account</th>
              <th className="px-4 font-medium">Record</th>
              <th className="px-4 font-medium">Admission</th>
            </tr>
          </thead>
          <tbody>
            {report?.results.map((student) => (
              <tr key={student.id} className="border-b border-line last:border-0">
                <td className="px-4 py-3">
                  <p className="font-medium">{[student.first_name, student.last_name].filter(Boolean).join(" ")}</p>
                  <p className="text-sm text-ink-secondary">{student.email}</p>
                </td>
                <td className="px-3 text-sm">{student.enrollment_number}</td>
                <td className="px-3 text-sm">{student.department_name || "—"}</td>
                <td className="px-3 text-sm">{student.semester_number ? `${student.semester_number} · ${student.academic_year}` : "—"}</td>
                <td className="px-3 text-sm">{student.section_name || "—"}</td>
                <td className="px-3 text-sm">{student.account_status}</td>
                <td className="px-4 text-sm">{student.record_status}</td>
                <td className="px-4 text-sm">{student.admission_date || "—"}</td>
              </tr>
            ))}
            {!loading && report?.results.length === 0 && (
              <tr><td colSpan={8} className="px-4 py-12 text-center text-ink-secondary">No students match these filters.</td></tr>
            )}
            {loading && (
              <tr><td colSpan={8} className="px-4 py-12 text-center text-ink-secondary">Loading report…</td></tr>
            )}
          </tbody>
        </table>
        <div className="print:hidden flex items-center justify-between border-t border-line px-4 py-3 text-sm">
          <p className="text-ink-secondary">{report ? `${report.count} student${report.count === 1 ? "" : "s"}` : " "}</p>
          <div className="flex items-center gap-3">
            <button type="button" disabled={page <= 1 || loading} onClick={() => setPage((current) => current - 1)} className="rounded-md border border-line-strong px-3 py-1.5 disabled:opacity-40">Previous</button>
            <span>Page {page} of {totalPages}</span>
            <button type="button" disabled={page >= totalPages || loading} onClick={() => setPage((current) => current + 1)} className="rounded-md border border-line-strong px-3 py-1.5 disabled:opacity-40">Next</button>
          </div>
        </div>
      </section>
    </>
  );
}

function ReportSelect({ label, value, onChange, children }) {
  return (
    <label className="grid gap-1 text-sm text-ink-secondary">
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)} className="h-10 min-w-36 rounded-lg border border-line-strong bg-surface px-3 text-ink">
        {children}
      </select>
    </label>
  );
}

export default StudentReports;
