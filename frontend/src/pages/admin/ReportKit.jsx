import { useState } from "react";
import { Download, FileText } from "lucide-react";
import { downloadReport } from "./reportApi";

/** CSV and PDF buttons. `onError` is called with a message when a download fails. */
export function ExportButtons({ path, params, filename, disabled, onError }) {
  const [busy, setBusy] = useState(null);
  const run = async (format) => {
    setBusy(format);
    try {
      await downloadReport(path, params, format, filename);
    } catch {
      onError?.("Couldn't prepare the download. Please try again.");
    } finally {
      setBusy(null);
    }
  };
  const base = "inline-flex h-10 items-center gap-2 rounded-lg px-4 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50";
  return (
    <div className="print:hidden flex gap-2">
      <button type="button" onClick={() => run("pdf")} disabled={disabled || busy} className={`${base} border border-line-strong hover:bg-surface-secondary`}>
        <FileText size={16} aria-hidden="true" /> {busy === "pdf" ? "Preparing PDF…" : "Export PDF"}
      </button>
      <button type="button" onClick={() => run("csv")} disabled={disabled || busy} className={`${base} bg-primary text-white hover:bg-primary-dark`}>
        <Download size={16} aria-hidden="true" /> {busy === "csv" ? "Preparing CSV…" : "Export CSV"}
      </button>
    </div>
  );
}

export function ReportSelect({ label, value, onChange, children }) {
  return (
    <label className="grid gap-1 text-sm text-ink-secondary">
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)} className="h-10 min-w-36 rounded-lg border border-line-strong bg-surface px-3 text-ink">
        {children}
      </select>
    </label>
  );
}

export function ReportDate({ label, value, onChange }) {
  return (
    <label className="grid gap-1 text-sm text-ink-secondary">
      {label}
      <input type="date" value={value} onChange={(event) => onChange(event.target.value)} className="h-10 rounded-lg border border-line-strong bg-surface px-3 text-ink" />
    </label>
  );
}

export function ReportSearch({ label, value, onChange, placeholder }) {
  return (
    <label className="grid min-w-52 flex-1 gap-1 text-sm text-ink-secondary">
      {label}
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        className="h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-ink"
      />
    </label>
  );
}

export function FilterBar({ children }) {
  return (
    <section aria-label="Report filters" className="print:hidden mt-5 flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4">
      {children}
    </section>
  );
}

export function StatCards({ items }) {
  return (
    <section aria-label="Summary" className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {items.map(([label, value, hint]) => (
        <article key={label} className="rounded-xl border border-line bg-surface p-4">
          <h2 className="text-sm font-medium text-ink-secondary">{label}</h2>
          <p className="mt-2 text-2xl font-semibold">{value === null || value === undefined ? "—" : value}</p>
          {hint && <p className="mt-1 text-xs text-ink-muted">{hint}</p>}
        </article>
      ))}
    </section>
  );
}

export function ErrorNote({ children }) {
  if (!children) return null;
  return (
    <p role="alert" className="mt-4 rounded-lg bg-danger/10 px-4 py-3 text-sm font-medium text-danger">
      {children}
    </p>
  );
}

/** A plain table: columns are [header, render(row), alignRight?]. */
export function DataTable({ columns, rows, loading, empty, rowKey }) {
  return (
    <div aria-busy={loading} className="overflow-x-auto">
      <table className="w-full min-w-[700px] text-left">
        <thead>
          <tr className="border-b border-line text-sm text-ink-secondary">
            {columns.map(([header, , right], index) => (
              <th key={header} className={`h-11 font-medium ${index === 0 ? "px-4" : "px-3"} ${right ? "text-right" : ""}`}>{header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows?.map((row, rowIndex) => (
            <tr key={rowKey ? rowKey(row) : rowIndex} className="border-b border-line last:border-0">
              {columns.map(([header, render, right], index) => (
                <td key={header} className={`py-3 text-sm ${index === 0 ? "px-4" : "px-3"} ${right ? "text-right" : ""}`}>{render(row)}</td>
              ))}
            </tr>
          ))}
          {loading && (
            <tr><td colSpan={columns.length} className="px-4 py-12 text-center text-ink-secondary">Loading report…</td></tr>
          )}
          {!loading && rows?.length === 0 && (
            <tr><td colSpan={columns.length} className="px-4 py-12 text-center text-ink-secondary">{empty}</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ page, pageSize, count, loading, onPage, noun }) {
  const totalPages = Math.max(1, Math.ceil((count ?? 0) / pageSize));
  return (
    <div className="print:hidden flex items-center justify-between border-t border-line px-4 py-3 text-sm">
      <p className="text-ink-secondary">{count != null ? `${count} ${noun}${count === 1 ? "" : "s"}` : " "}</p>
      <div className="flex items-center gap-3">
        <button type="button" disabled={page <= 1 || loading} onClick={() => onPage(page - 1)} className="rounded-md border border-line-strong px-3 py-1.5 disabled:opacity-40">Previous</button>
        <span>Page {page} of {totalPages}</span>
        <button type="button" disabled={page >= totalPages || loading} onClick={() => onPage(page + 1)} className="rounded-md border border-line-strong px-3 py-1.5 disabled:opacity-40">Next</button>
      </div>
    </div>
  );
}

