import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Loader2, Search, Plus, TriangleAlert } from "lucide-react";
import { format } from "date-fns";
import api from "../../services/api";
import { useSearchInput } from "../../hooks/useSearchInput";
import PageHeader from "../admin/PageHeader";
import Button from "../ui/Button";
import Select from "../ui/Select";
import { useAttendanceBase } from "./useAttendanceBase";

const PAGE_SIZE = 10;

function AttendanceSessionList() {
  const base = useAttendanceBase();
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject") ?? "";

  const setFilter = (key, fallback = "") => (value) =>
    setParams(
      (p) => {
        const next = new URLSearchParams(p);
        if (value && value !== fallback) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace: true },
    );

  // Available subjects for filtering
  const [options, setOptions] = useState({ subjects: [] });
  useEffect(() => {
    let cancelled = false;
    api
      .get("/subjects/", { params: { page_size: 200 } })
      .then((res) => {
        if (cancelled) return;
        const subs = Array.isArray(res.data) ? res.data : (res.data.results || res.data);
        setOptions({ subjects: Array.isArray(subs) ? subs : [] });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  // Pagination
  const filterKey = [subject].join("|");
  const [pageState, setPageState] = useState({ key: "", page: 1 });
  const page = pageState.key === filterKey ? pageState.page : 1;
  const goTo = (n) => setPageState({ key: filterKey, page: n });

  // Fetch sessions
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const requestKey = `${page}|${filterKey}`;
  const [loadedKey, setLoadedKey] = useState(null);
  const loading = !failed && data !== null && loadedKey !== requestKey;

  useEffect(() => {
    let cancelled = false;
    api
      .get("/attendance/sessions/", {
        params: {
          page,
          subject: subject || undefined,
        },
      })
      .then((res) => {
        if (cancelled) return;
        setData(res.data);
        setLoadedKey(requestKey);
        setFailed(false);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.response?.status === 404 && page > 1) {
          setPageState({ key: filterKey, page: 1 });
        } else {
          setFailed(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [page, subject, filterKey, requestKey]);

  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;
  const from = data?.count ? (page - 1) * PAGE_SIZE + 1 : 0;
  const to = data ? Math.min(page * PAGE_SIZE, data.count) : 0;
  const activeFilters = [subject].filter(Boolean).length;

  return (
    <>
      <PageHeader
        title="Attendance Sessions"
        description="View and manage attendance records."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button to={`${base.basePath}/low`} variant="secondary">
              <TriangleAlert size={16} aria-hidden="true" /> Low attendance
            </Button>
            <Button to={`${base.basePath}/mark`}>
              <Plus size={16} aria-hidden="true" /> Mark Attendance
            </Button>
          </div>
        }
      />

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Select
          label="Subject"
          value={subject}
          onChange={setFilter("subject")}
          placeholder="All subjects"
          options={options.subjects.map((s) => ({ value: String(s.id), label: `${s.name} (${s.code})` }))}
          className="w-52"
        />
        {loading && (
          <span role="status" className="delayed-in inline-flex items-center gap-2 text-sm text-ink-secondary">
            <Loader2 size={16} className="animate-spin" aria-hidden="true" /> Loading…
          </span>
        )}
      </div>

      <section aria-busy={loading} className="relative mt-3 overflow-hidden rounded-xl border border-line bg-surface">
        {loading && (
          <div aria-hidden="true" className="delayed-in absolute inset-0 z-10 flex items-start justify-center pt-1">
            <span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-4 py-2 text-sm font-medium shadow-[0_2px_8px_rgb(0_0_0/0.08)]">
              <Loader2 size={16} className="animate-spin" /> Loading
            </span>
          </div>
        )}
        <div className={`transition-opacity duration-200 ${loading ? "pointer-events-none opacity-40 delay-150 select-none" : ""}`}>
          {failed ? (
            <p role="alert" className="p-5 text-danger">Couldn't load attendance sessions. Check that the backend is running.</p>
          ) : data === null ? (
            <div className="space-y-px p-3" aria-busy="true">
              {[0, 1, 2, 3, 4].map((i) => (
                <div key={i} className="skeleton h-14 rounded-md" />
              ))}
            </div>
          ) : data.results.length === 0 ? (
            <div className="px-6 py-12 text-center">
              <p className="font-medium">No attendance sessions yet</p>
              <p className="mt-1 text-ink-secondary">Mark attendance to create your first session.</p>
            </div>
          ) : (
            <>
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-line text-sm text-ink-secondary">
                    <th scope="col" className="h-10 px-4 font-medium">
                      Subject
                    </th>
                    <th scope="col" className="hidden h-10 px-3 font-medium sm:table-cell">
                      Date
                    </th>
                    <th scope="col" className="hidden h-10 px-3 font-medium md:table-cell">
                      Faculty
                    </th>
                    <th scope="col" className="hidden h-10 px-3 font-medium lg:table-cell">
                      Section
                    </th>
                    <th scope="col" className="h-10 px-4 text-right font-medium">
                      <span className="sr-only">Open</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((session) => (
                    <tr key={session.id} className="border-b border-line last:border-b-0 hover:bg-background">
                      <td className="max-w-0 px-4 py-2.5">
                        <Link to={`${base.basePath}/${session.id}`} className="block rounded-sm focus-visible:outline-offset-4">
                          <p className="truncate text-[0.9375rem] font-medium">
                            {session.subject_details?.name}
                            {session.session_number > 1 && <span className="text-sm text-ink-muted"> (S{session.session_number})</span>}
                          </p>
                          <p className="truncate text-sm text-ink-secondary">{session.subject_details?.code}</p>
                        </Link>
                      </td>
                      <td className="hidden px-3 text-[0.9375rem] sm:table-cell">
                        {format(new Date(session.attendance_date), "d MMM yyyy")}
                      </td>
                      <td className="hidden px-3 text-[0.9375rem] md:table-cell">
                        {session.faculty_details?.user_details?.first_name} {session.faculty_details?.user_details?.last_name}
                      </td>
                      <td className="hidden px-3 text-[0.9375rem] lg:table-cell">{session.section_details?.name}</td>
                      <td className="px-4 py-2.5 text-right whitespace-nowrap">
                        <Link
                          to={`${base.basePath}/${session.id}`}
                          aria-label={`View ${session.subject_details?.name}`}
                          className="inline-flex h-8 items-center rounded-md border border-line-strong px-3 text-sm font-medium text-ink-secondary hover:bg-surface-secondary hover:text-ink"
                        >
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="flex items-center justify-between px-4 py-2.5">
                <p className="tnum text-sm text-ink-secondary">
                  {from}–{to} of {data.count}
                </p>
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => goTo(page - 1)}
                    disabled={page <= 1}
                    aria-label="Previous page"
                    className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-md border border-line-strong hover:bg-surface-secondary disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
                  >
                    <ChevronLeft size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => goTo(page + 1)}
                    disabled={page >= totalPages}
                    aria-label="Next page"
                    className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-md border border-line-strong hover:bg-surface-secondary disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </section>
    </>
  );
}

export default AttendanceSessionList;
