import { useEffect, useState } from "react";
import { Download, Printer, Search } from "lucide-react";
import api from "../../services/api";
import PageHeader from "../../components/admin/PageHeader";

const PAGE_SIZE = 25;

function FacultyReports() {
  const [filters, setFilters] = useState({
    search: "",
    department: "",
    account_status: "all",
    date_from: "",
    date_to: "",
  });
  const [departments, setDepartments] = useState([]);
  const [report, setReport] = useState(null);
  const [page, setPage] = useState(1);
  const [loadedKey, setLoadedKey] = useState(null);
  const [failed, setFailed] = useState(false);
  const [exporting, setExporting] = useState(false);
  const requestKey = JSON.stringify([filters, page]);
  const loading = loadedKey !== requestKey;

  useEffect(() => {
    let cancelled = false;
    api.get("/students/filter-options/")
      .then((response) => !cancelled && setDepartments(response.data.departments))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    api.get("/reports/faculty/", {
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
      const response = await api.get("/reports/faculty/export/", {
        params: Object.fromEntries(Object.entries(filters).filter(([, value]) => value && value !== "all")),
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "faculty-report.csv";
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
        title="Faculty reports"
        description="Faculty directory, account status, and department head assignments."
        actions={
          <div className="print:hidden flex gap-2">
            <button type="button" onClick={() => window.print()} className="inline-flex h-10 items-center gap-2 rounded-lg border border-line-strong px-4 text-sm font-medium hover:bg-surface-secondary">
              <Printer size={16} aria-hidden="true" /> Print / Save PDF
            </button>
            <button type="button" onClick={exportCsv} disabled={exporting || !report?.count} className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-white hover:bg-primary-dark disabled:opacity-50">
              <Download size={16} aria-hidden="true" /> {exporting ? "Preparing…" : "Export CSV"}
            </button>
          </div>
        }
      />

      <p className="mt-4 rounded-lg border border-line bg-surface px-4 py-3 text-sm text-ink-secondary">
        Department assignments reflect department heads configured in Academics. The project does not yet store general faculty-to-department assignments, subjects, or teaching workloads.
      </p>

      <section aria-label="Faculty report filters" className="print:hidden mt-4 flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4">
        <label className="relative min-w-56 flex-1 text-sm text-ink-secondary">
          Search faculty
          <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-9 left-3 text-ink-muted" />
          <input type="search" value={filters.search} onChange={(event) => updateFilter("search", event.target.value)} placeholder="Name, username, email, department" className="mt-1 h-10 w-full rounded-lg border border-line-strong bg-surface pr-3 pl-9 text-ink" />
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Department head of
          <select value={filters.department} onChange={(event) => updateFilter("department", event.target.value)} className="h-10 min-w-44 rounded-lg border border-line-strong bg-surface px-3 text-ink">
            <option value="">All departments</option>
            {departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}
          </select>
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Account status
          <select value={filters.account_status} onChange={(event) => updateFilter("account_status", event.target.value)} className="h-10 min-w-36 rounded-lg border border-line-strong bg-surface px-3 text-ink">
            <option value="all">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="suspended">Suspended</option>
          </select>
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Joined from
          <input type="date" value={filters.date_from} onChange={(event) => updateFilter("date_from", event.target.value)} className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink" />
        </label>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Joined to
          <input type="date" value={filters.date_to} onChange={(event) => updateFilter("date_to", event.target.value)} className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink" />
        </label>
      </section>

      {failed && <p role="alert" className="mt-4 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger">Couldn't load the faculty report. Please try again.</p>}

      <section aria-busy={loading} className="mt-4 overflow-x-auto rounded-xl border border-line bg-surface">
        <table className="w-full min-w-[850px] text-left">
          <thead>
            <tr className="border-b border-line text-sm text-ink-secondary">
              <th className="h-11 px-4 font-medium">Faculty member</th>
              <th className="px-3 font-medium">Username</th>
              <th className="px-3 font-medium">Department head of</th>
              <th className="px-3 font-medium">Status</th>
              <th className="px-4 font-medium">Joined</th>
            </tr>
          </thead>
          <tbody>
            {report?.results.map((faculty) => (
              <tr key={faculty.id} className="border-b border-line last:border-0">
                <td className="px-4 py-3">
                  <p className="font-medium">{[faculty.first_name, faculty.last_name].filter(Boolean).join(" ") || faculty.username}</p>
                  <p className="text-sm text-ink-secondary">{faculty.email}</p>
                </td>
                <td className="px-3 text-sm">{faculty.username}</td>
                <td className="px-3 text-sm">{faculty.department_heads.length ? faculty.department_heads.join(", ") : "—"}</td>
                <td className="px-3 text-sm">{faculty.status}</td>
                <td className="px-4 text-sm">{new Date(faculty.date_joined).toLocaleDateString()}</td>
              </tr>
            ))}
            {!loading && report?.results.length === 0 && <tr><td colSpan={5} className="px-4 py-12 text-center text-ink-secondary">No faculty match these filters.</td></tr>}
            {loading && <tr><td colSpan={5} className="px-4 py-12 text-center text-ink-secondary">Loading report…</td></tr>}
          </tbody>
        </table>
        <div className="print:hidden flex items-center justify-between border-t border-line px-4 py-3 text-sm">
          <p className="text-ink-secondary">{report ? `${report.count} faculty member${report.count === 1 ? "" : "s"}` : " "}</p>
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

export default FacultyReports;
