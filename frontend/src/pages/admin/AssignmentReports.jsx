import { useState } from "react";
import { format } from "date-fns";
import PageHeader from "../../components/admin/PageHeader";
import {
  DataTable, ErrorNote, ExportButtons, FilterBar, Pager, ReportDate, ReportSearch, ReportSelect,
  StatCards,
} from "./ReportKit";
import { useFilterOptions, useReport } from "./reportApi";

const PAGE_SIZE = 25;
const EMPTY = { search: "", department: "", semester: "", subject: "", faculty: "", date_from: "", date_to: "", published: "true" };
const when = (value) => (value ? format(new Date(value), "d MMM yyyy, HH:mm") : "—");

function AssignmentReports() {
  const [filters, setFilters] = useState(EMPTY);
  const [view, setView] = useState("assignments");
  const [page, setPage] = useState(1);
  const [exportError, setExportError] = useState("");
  const options = useFilterOptions(["departments", "semesters", "subjects", "faculty"]);

  const { data, failed, loading } = useReport("/reports/assignments/", { ...filters, page, page_size: PAGE_SIZE });
  const set = (key) => (value) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };
  const o = data?.overview;

  return (
    <>
      <PageHeader
        title="Assignment reports"
        description="Submission, late and evaluation status for every published assignment, with subject and faculty filters."
        actions={<ExportButtons path="/reports/assignments/export/" params={{ ...filters, report: view === "late" ? "late" : "assignments" }} filename={view === "late" ? "late-submissions" : "assignment-report"} disabled={!data} onError={setExportError} />}
      />

      <FilterBar>
        <ReportSearch label="Search" value={filters.search} onChange={set("search")} placeholder="Title or subject" />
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
        <ReportSelect label="Faculty" value={filters.faculty} onChange={set("faculty")}>
          <option value="">All faculty</option>
          {options.faculty.map((item) => (
            <option key={item.id} value={item.id}>{[item.first_name, item.last_name].filter(Boolean).join(" ") || item.username}</option>
          ))}
        </ReportSelect>
        <ReportSelect label="Show" value={filters.published} onChange={set("published")}>
          <option value="true">Published</option>
          <option value="all">Published and drafts</option>
        </ReportSelect>
        <ReportDate label="Due from" value={filters.date_from} onChange={set("date_from")} />
        <ReportDate label="Due to" value={filters.date_to} onChange={set("date_to")} />
        <button type="button" onClick={() => { setFilters(EMPTY); setPage(1); }} className="h-10 rounded-lg px-3 text-sm font-medium text-primary hover:bg-primary/5">Clear filters</button>
      </FilterBar>

      <ErrorNote>{failed && "Couldn't load the assignment report. Check the filters and try again."}</ErrorNote>
      <ErrorNote>{exportError}</ErrorNote>

      <StatCards items={[
        ["Assignments", o?.assignments],
        ["Expected submissions", o?.expected_submissions, "Students in each class"],
        ["Submitted", o?.submitted, o && `${o.on_time} on time · ${o.late} late`],
        ["Not submitted", o?.pending],
        ["Evaluated", o?.evaluated],
        ["Awaiting evaluation", o?.awaiting_evaluation],
      ]} />

      <div role="tablist" aria-label="Report view" className="print:hidden mt-5 flex gap-2">
        {[["assignments", "Assignments"], ["late", `Late submissions${data ? ` (${data.late_submissions.length})` : ""}`]].map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={view === id} onClick={() => setView(id)}
            className={`h-9 rounded-lg px-4 text-sm font-medium ${view === id ? "bg-primary text-white" : "border border-line-strong hover:bg-surface-secondary"}`}>
            {label}
          </button>
        ))}
      </div>

      <section className="mt-3 rounded-xl border border-line bg-surface">
        {view === "assignments" ? (
          <>
            <DataTable
              loading={loading}
              rows={data?.assignments.results}
              rowKey={(row) => row.id}
              empty="No assignments match these filters."
              columns={[
                ["Assignment", (r) => <><p className="font-medium">{r.title}</p><p className="text-ink-secondary">{r.subject || "—"} · {r.faculty || "—"}</p></>],
                ["Class", (r) => r.class],
                ["Due", (r) => when(r.deadline)],
                ["Students", (r) => r.students, true],
                ["Submitted", (r) => r.submitted, true],
                ["Late", (r) => r.late, true],
                ["Pending", (r) => r.pending, true],
                ["Evaluated", (r) => r.evaluated, true],
                ["Avg marks", (r) => (r.average_marks ?? "—"), true],
              ]}
            />
            <Pager page={page} pageSize={PAGE_SIZE} count={data?.assignments.count} loading={loading} onPage={setPage} noun="assignment" />
          </>
        ) : (
          <DataTable
            loading={loading}
            rows={data?.late_submissions}
            empty="No late submissions for these filters."
            columns={[
              ["Student", (r) => <><p className="font-medium">{r.student}</p><p className="text-ink-secondary">{r.enrollment_number}</p></>],
              ["Assignment", (r) => r.assignment],
              ["Submitted", (r) => when(r.submitted_at)],
              ["Late by", (r) => `${r.hours_late} h`, true],
              ["Status", (r) => r.status],
            ]}
          />
        )}
      </section>
    </>
  );
}

export default AssignmentReports;
