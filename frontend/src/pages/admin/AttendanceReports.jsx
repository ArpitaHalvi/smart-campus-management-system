import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import PageHeader from "../../components/admin/PageHeader";
import {
  DataTable, ErrorNote, ExportButtons, FilterBar, Pager, ReportDate, ReportSearch, ReportSelect,
  StatCards,
} from "./ReportKit";
import { useFilterOptions, useReport } from "./reportApi";

const PAGE_SIZE = 25;
const TABS = [
  ["students", "Students"],
  ["departments", "By department"],
  ["subjects", "By subject"],
  ["months", "By month"],
];
const EMPTY = { date_from: "", date_to: "", department: "", semester: "", subject: "", search: "", threshold: "" };

function AttendanceReports() {
  const [filters, setFilters] = useState(EMPTY);
  const [lowOnly, setLowOnly] = useState(false);
  const [tab, setTab] = useState("students");
  const [page, setPage] = useState(1);
  const [exportError, setExportError] = useState("");
  const options = useFilterOptions(["departments", "semesters", "subjects"]);

  const params = { ...filters, low: lowOnly ? "true" : "", page, page_size: PAGE_SIZE };
  const { data, failed, loading } = useReport("/reports/attendance/", params);
  const set = (key) => (value) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };
  const overall = data?.overall;
  const exportReport = lowOnly && tab === "students" ? "low" : tab;

  return (
    <>
      <PageHeader
        title="Attendance reports"
        description="Institution, department, subject, monthly and per-student attendance. Present and late both count as attended."
        actions={<ExportButtons path="/reports/attendance/export/" params={{ ...filters, report: exportReport }} filename={`attendance-${exportReport}`} disabled={!data} onError={setExportError} />}
      />

      <FilterBar>
        <ReportSearch label="Search students" value={filters.search} onChange={set("search")} placeholder="Name or student ID" />
        <ReportSelect label="Department" value={filters.department} onChange={set("department")}>
          <option value="">All departments</option>
          {options.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </ReportSelect>
        <ReportSelect label="Semester" value={filters.semester} onChange={set("semester")}>
          <option value="">All semesters</option>
          {options.semesters.map((item) => <option key={item.id} value={item.id}>Semester {item.number} · {item.academic_year_name}</option>)}
        </ReportSelect>
        <ReportSelect label="Subject" value={filters.subject} onChange={set("subject")}>
          <option value="">All subjects</option>
          {options.subjects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}
        </ReportSelect>
        <ReportDate label="From" value={filters.date_from} onChange={set("date_from")} />
        <ReportDate label="To" value={filters.date_to} onChange={set("date_to")} />
        <label className="grid gap-1 text-sm text-ink-secondary">
          Warning below (%)
          <input
            type="number" min="0" max="100" value={filters.threshold} placeholder={String(data?.threshold ?? 75)}
            onChange={(event) => set("threshold")(event.target.value)}
            className="h-10 w-28 rounded-lg border border-line-strong bg-surface px-3 text-ink"
          />
        </label>
        <button type="button" onClick={() => { setFilters(EMPTY); setLowOnly(false); setPage(1); }} className="h-10 rounded-lg px-3 text-sm font-medium text-primary hover:bg-primary/5">
          Clear filters
        </button>
      </FilterBar>

      <ErrorNote>{failed && "Couldn't load the attendance report. Check the filters and try again."}</ErrorNote>
      <ErrorNote>{exportError}</ErrorNote>

      <StatCards items={[
        ["Attendance", overall ? `${overall.attendance_percentage}%` : null, overall && `${overall.attended} of ${overall.total_records} marks`],
        ["Present / Late", overall && `${overall.present} / ${overall.late}`],
        ["Absent", overall?.absent],
        ["Below threshold", data?.low_attendance_count, data && `Students under ${data.threshold}%`],
      ]} />

      <div role="tablist" aria-label="Report view" className="print:hidden mt-5 flex flex-wrap gap-2">
        {TABS.map(([id, label]) => (
          <button
            key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
            className={`h-9 rounded-lg px-4 text-sm font-medium ${tab === id ? "bg-primary text-white" : "border border-line-strong hover:bg-surface-secondary"}`}
          >
            {label}
          </button>
        ))}
        {tab === "students" && (
          <label className="ml-auto flex items-center gap-2 text-sm text-ink-secondary">
            <input type="checkbox" checked={lowOnly} onChange={(event) => { setLowOnly(event.target.checked); setPage(1); }} />
            Only students below the threshold
          </label>
        )}
      </div>

      <section className="mt-3 rounded-xl border border-line bg-surface">
        {tab === "students" && (
          <>
            <DataTable
              loading={loading}
              rows={data?.students.results}
              rowKey={(row) => row.student_id}
              empty={lowOnly ? "No students are below the threshold." : "No attendance has been marked for these filters."}
              columns={[
                ["Student", (r) => <><p className="font-medium">{r.name || "—"}</p><p className="text-ink-secondary">{r.enrollment_number}</p></>],
                ["Department", (r) => r.department],
                ["Classes", (r) => r.total, true],
                ["Attended", (r) => r.attended, true],
                ["Absent", (r) => r.absent, true],
                ["Attendance", (r) => (
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${r.below_threshold ? "bg-danger/10 text-danger" : "bg-success/10 text-success"}`}>{r.percentage}%</span>
                ), true],
              ]}
            />
            <Pager page={page} pageSize={PAGE_SIZE} count={data?.students.count} loading={loading} onPage={setPage} noun="student" />
          </>
        )}
        {tab === "departments" && (
          <>
            <Chart data={data?.departments} xKey="department" />
            <DataTable loading={loading} rows={data?.departments} empty="No attendance has been marked for these filters." columns={[
              ["Department", (r) => r.department], ["Marks", (r) => r.total, true], ["Attended", (r) => r.attended, true], ["Attendance", (r) => `${r.percentage}%`, true],
            ]} />
          </>
        )}
        {tab === "subjects" && (
          <DataTable loading={loading} rows={data?.subjects} empty="No attendance has been marked for these filters." columns={[
            ["Subject", (r) => <>{r.code} · {r.name}</>], ["Marks", (r) => r.total, true], ["Attended", (r) => r.attended, true], ["Attendance", (r) => `${r.percentage}%`, true],
          ]} />
        )}
        {tab === "months" && (
          <>
            <Chart data={data?.months} xKey="month" line />
            <DataTable loading={loading} rows={data?.months} empty="No attendance has been marked for these filters." columns={[
              ["Month", (r) => r.month], ["Marks", (r) => r.total, true], ["Attended", (r) => r.attended, true], ["Attendance", (r) => `${r.percentage}%`, true],
            ]} />
          </>
        )}
      </section>
    </>
  );
}

function Chart({ data, xKey, line = false }) {
  if (!data?.length) return null;
  const common = { data, margin: { top: 12, right: 16, left: -16, bottom: 4 } };
  return (
    <div className="h-60 border-b border-line p-3">
      <ResponsiveContainer width="100%" height="100%">
        {line ? (
          <LineChart {...common}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey={xKey} tick={{ fontSize: 12 }} />
            <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
            <Tooltip formatter={(value) => `${value}%`} />
            <Line type="monotone" dataKey="percentage" name="Attendance" stroke="#1f5c4b" strokeWidth={2} />
          </LineChart>
        ) : (
          <BarChart {...common}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey={xKey} tick={{ fontSize: 12 }} />
            <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
            <Tooltip formatter={(value) => `${value}%`} />
            <Bar dataKey="percentage" name="Attendance" fill="#1f5c4b" radius={[4, 4, 0, 0]} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export default AttendanceReports;
