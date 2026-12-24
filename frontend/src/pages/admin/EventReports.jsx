import { useState } from "react";
import { format } from "date-fns";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import PageHeader from "../../components/admin/PageHeader";
import {
  DataTable, ErrorNote, ExportButtons, FilterBar, Pager, ReportDate, ReportSearch, ReportSelect,
  StatCards,
} from "./ReportKit";
import { useFilterOptions, useReport } from "./reportApi";

const PAGE_SIZE = 25;
const EMPTY = { search: "", status: "", department: "", date_from: "", date_to: "" };
const when = (value) => (value ? format(new Date(value), "d MMM yyyy, HH:mm") : "—");

function EventReports() {
  const [filters, setFilters] = useState(EMPTY);
  const [selected, setSelected] = useState(null); // event whose participants are shown
  const [page, setPage] = useState(1);
  const [exportError, setExportError] = useState("");
  const options = useFilterOptions(["departments"]);

  const params = { ...filters, event: selected?.id ?? "", page, page_size: PAGE_SIZE };
  const { data, failed, loading } = useReport("/reports/events/", params);
  const set = (key) => (value) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setSelected(null);
    setPage(1);
  };
  const o = data?.overview;
  const exportParams = selected ? { event: selected.id, report: "participants" } : { ...filters, report: "events" };

  return (
    <>
      <PageHeader
        title="Event reports"
        description="Registrations, attendance and participation for campus events. Pick an event to see who registered."
        actions={<ExportButtons path="/reports/events/export/" params={exportParams} filename={selected ? `event-${selected.id}-participants` : "event-report"} disabled={!data} onError={setExportError} />}
      />

      <FilterBar>
        <ReportSearch label="Search" value={filters.search} onChange={set("search")} placeholder="Title or venue" />
        <ReportSelect label="Status" value={filters.status} onChange={set("status")}>
          <option value="">Any status</option>
          <option value="UPCOMING">Upcoming</option>
          <option value="ONGOING">Ongoing</option>
          <option value="COMPLETED">Completed</option>
          <option value="CANCELLED">Cancelled</option>
        </ReportSelect>
        <ReportSelect label="Department" value={filters.department} onChange={set("department")}>
          <option value="">All departments</option>
          {options.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </ReportSelect>
        <ReportDate label="From" value={filters.date_from} onChange={set("date_from")} />
        <ReportDate label="To" value={filters.date_to} onChange={set("date_to")} />
        <button type="button" onClick={() => { setFilters(EMPTY); setSelected(null); setPage(1); }} className="h-10 rounded-lg px-3 text-sm font-medium text-primary hover:bg-primary/5">Clear filters</button>
      </FilterBar>

      <ErrorNote>{failed && "Couldn't load the event report. Check the filters and try again."}</ErrorNote>
      <ErrorNote>{exportError}</ErrorNote>

      <StatCards items={[
        ["Events", o?.events, o && `${o.by_status.UPCOMING} upcoming · ${o.by_status.COMPLETED} completed`],
        ["Registrations", o?.registrations],
        ["Cancellations", o?.cancellations],
        ["Attended", o?.attended],
      ]} />

      {data?.participation_trend?.length > 0 && !selected && (
        <section className="mt-4 rounded-xl border border-line bg-surface p-4">
          <h2 className="font-semibold">Registrations by month</h2>
          <div className="mt-3 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.participation_trend} margin={{ top: 8, right: 12, left: -20, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="registrations" name="Registrations" fill="#1f5c4b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {selected ? (
        <section className="mt-4 rounded-xl border border-line bg-surface">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
            <h2 className="font-semibold">Participants · {selected.title}</h2>
            <button type="button" onClick={() => { setSelected(null); setPage(1); }} className="rounded-lg px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary/5">Back to all events</button>
          </div>
          <DataTable
            loading={loading}
            rows={data?.participants}
            empty="Nobody has registered for this event."
            columns={[
              ["Student", (r) => <><p className="font-medium">{r.student}</p><p className="text-ink-secondary">{r.enrollment_number}</p></>],
              ["Department", (r) => r.department || "—"],
              ["Registered", (r) => when(r.registered_at)],
              ["Status", (r) => r.status],
            ]}
          />
        </section>
      ) : (
        <section className="mt-4 rounded-xl border border-line bg-surface">
          <DataTable
            loading={loading}
            rows={data?.events.results}
            rowKey={(row) => row.id}
            empty="No events match these filters."
            columns={[
              ["Event", (r) => <><p className="font-medium">{r.title}</p><p className="text-ink-secondary">{r.venue} · {r.organizer || "—"}</p></>],
              ["When", (r) => when(r.start_datetime)],
              ["Status", (r) => r.status],
              ["Registered", (r) => (r.max_participants ? `${r.registered} / ${r.max_participants}` : r.registered), true],
              ["Cancelled", (r) => r.cancelled, true],
              ["Attended", (r) => r.attended, true],
              ["", (r) => (
                <button type="button" onClick={() => { setSelected(r); setPage(1); }} className="rounded-md border border-line-strong px-3 py-1 text-sm hover:bg-surface-secondary">Participants</button>
              ), true],
            ]}
          />
          <Pager page={page} pageSize={PAGE_SIZE} count={data?.events.count} loading={loading} onPage={setPage} noun="event" />
        </section>
      )}
    </>
  );
}

export default EventReports;
