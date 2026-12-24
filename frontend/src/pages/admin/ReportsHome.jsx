import { Link } from "react-router-dom";
import { ArrowRight, ClipboardList } from "lucide-react";
import PageHeader from "../../components/admin/PageHeader";

const reports = [
  {
    title: "Student reports",
    description: "Search and filter student enrollment, academic placement, and account status. CSV and PDF export.",
    to: "/admin/reports/students",
  },
  {
    title: "Faculty reports",
    description: "Faculty directory with department, allocated subjects, weekly workload and account status. CSV and PDF export.",
    to: "/admin/reports/faculty",
  },
  {
    title: "Attendance reports",
    description: "Institution, department, subject, monthly and per-student attendance, low-attendance warnings, date filters and export.",
    to: "/admin/reports/attendance",
  },
  {
    title: "Assignment reports",
    description: "Submitted, pending, late and evaluated work for every assignment, with subject, faculty and date filters.",
    to: "/admin/reports/assignments",
  },
  {
    title: "Event reports",
    description: "Event registrations, cancellations, attendance, participant lists and participation trends.",
    to: "/admin/reports/events",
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
                <span className="rounded-full bg-success/10 px-2.5 py-1 text-xs font-medium text-success">Available</span>
              </div>
              <h2 className="mt-4 font-semibold">{report.title}</h2>
              <p className="mt-1 text-sm leading-6 text-ink-secondary">{report.description}</p>
              <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-primary">
                Open report <ArrowRight size={15} aria-hidden="true" />
              </span>
            </>
          );
          return (
            <Link key={report.title} to={report.to} className="rounded-xl border border-line bg-surface p-5 transition-colors hover:border-primary/40 hover:bg-surface-secondary">
              {content}
            </Link>
          );
        })}
      </section>
    </>
  );
}

export default ReportsHome;
