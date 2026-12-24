import { Link } from "react-router-dom";
import { ArrowRight, ClipboardList } from "lucide-react";
import PageHeader from "../../components/admin/PageHeader";

const reports = [
  {
    title: "Student reports",
    description: "Search and filter student enrollment, academic placement, and account status. CSV export available.",
    to: "/admin/reports/students",
    status: "Available",
  },
  {
    title: "Faculty reports",
    description: "Faculty directory, account status, department-head assignments, and CSV export.",
    to: "/admin/reports/faculty",
    status: "Available",
  },
  {
    title: "Attendance reports",
    description: "Institution, student, subject, department, monthly, and low-attendance reports with date filters and export.",
    status: "Waiting for attendance APIs",
  },
  {
    title: "Assignment reports",
    description: "Assignment overview, submissions, late work, evaluations, and subject/faculty filters.",
    status: "Waiting for assignment APIs",
  },
  {
    title: "Event reports",
    description: "Event registrations, participants, event comparisons, and participation trends.",
    status: "Waiting for event APIs",
  },
];

function ReportsHome() {
  return (
    <>
      <PageHeader title="Reports" description="Browse administrative reports and exports." />
      <section aria-label="Available reports" className="mt-5 grid gap-4 md:grid-cols-2">
        {reports.map((report) => {
          const content = (
            <>
              <div className="flex items-start justify-between gap-4">
                <ClipboardList size={20} aria-hidden="true" className="mt-0.5 shrink-0 text-primary" />
                <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${report.to ? "bg-success/10 text-success" : "bg-surface-secondary text-ink-secondary"}`}>
                  {report.status}
                </span>
              </div>
              <h2 className="mt-4 font-semibold">{report.title}</h2>
              <p className="mt-1 text-sm leading-6 text-ink-secondary">{report.description}</p>
              {report.to ? (
                <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-primary">
                  Open report <ArrowRight size={15} aria-hidden="true" />
                </span>
              ) : (
                <p className="mt-4 text-xs text-ink-muted">
                  This project currently has no data models or API endpoints for this report area.
                </p>
              )}
            </>
          );
          return report.to ? (
            <Link key={report.title} to={report.to} className="rounded-xl border border-line bg-surface p-5 transition-colors hover:border-primary/40 hover:bg-surface-secondary">
              {content}
            </Link>
          ) : (
            <article key={report.title} className="rounded-xl border border-line bg-surface p-5">
              {content}
            </article>
          );
        })}
      </section>
    </>
  );
}

export default ReportsHome;
