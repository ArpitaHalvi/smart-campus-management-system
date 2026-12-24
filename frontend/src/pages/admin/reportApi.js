import { useEffect, useState } from "react";
import api from "../../services/api";

/** Drop empty / "all" filter values before sending them to the API. */
export function cleanParams(filters) {
  return Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== "" && value !== "all" && value != null));
}

/** Download a report as CSV or PDF from `path` with the current filters. */
export async function downloadReport(path, params, format, filename) {
  const response = await api.get(path, {
    params: { ...cleanParams(params), export_format: format },
    responseType: "blob",
  });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${filename}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Load a report whenever its filters change; ignores answers to stale requests. */
export function useReport(path, params) {
  const key = JSON.stringify(params);
  const [state, setState] = useState({ key: null, data: null, failed: false });
  useEffect(() => {
    let cancelled = false;
    api
      .get(path, { params: cleanParams(params) })
      .then((response) => !cancelled && setState({ key, data: response.data, failed: false }))
      .catch(() => !cancelled && setState((current) => ({ key, data: current.data, failed: true })));
    return () => {
      cancelled = true;
    };
    // `key` stands in for `params`, which is a new object every render
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key]);
  return { data: state.data, failed: state.failed, loading: state.key !== key };
}

/** Departments, semesters, subjects and faculty for the filter drop-downs. */
export function useFilterOptions(want = ["departments", "semesters"]) {
  const [options, setOptions] = useState({ departments: [], semesters: [], subjects: [], faculty: [] });
  useEffect(() => {
    let cancelled = false;
    const calls = {
      departments: () => api.get("/academics/departments/", { params: { page_size: 200 } }),
      semesters: () => api.get("/academics/semesters/", { params: { page_size: 200 } }),
      subjects: () => api.get("/subjects/", { params: { page_size: 200 } }),
      faculty: () => api.get("/auth/users/", { params: { role: "FACULTY", page_size: 200 } }),
    };
    Promise.all(want.map((name) => calls[name]().then((response) => [name, response.data.results ?? response.data])))
      .then((entries) => !cancelled && setOptions((current) => ({ ...current, ...Object.fromEntries(entries) })))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return options;
}
