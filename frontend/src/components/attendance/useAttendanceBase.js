import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import toast from "react-hot-toast";

/**
 * Returns the appropriate base URL for attendance routes based on user role,
 * and fetches the faculty ID for FACULTY users.
 * Admin: /admin/attendance
 * Faculty: /faculty/attendance
 */
export function useAttendanceBase() {
  const { user } = useAuth();
  const [facultyId, setFacultyId] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (user?.role !== "FACULTY") return;
    let cancelled = false;
    api
      .get("/faculty/", { params: { page_size: 200 } })
      .then((res) => {
        if (cancelled) return;
        const faculty = Array.isArray(res.data) ? res.data : res.data.results || [];
        const current = faculty.find((f) => f.user === user.id);
        if (current) {
          setFacultyId(current.id);
        } else {
          setFailed(true);
          toast.error("Faculty profile not found");
        }
      })
      .catch(() => {
        if (cancelled) return;
        setFailed(true);
        toast.error("Couldn't load faculty profile");
      });
    return () => {
      cancelled = true;
    };
  }, [user?.id, user?.role]);

  const basePath = user?.role === "ADMIN" ? "/admin/attendance" : "/faculty/attendance";

  return {
    basePath,
    facultyId,
    // Still looking up the faculty record (nothing found yet, and no failure)
    loading: user?.role === "FACULTY" && facultyId === null && !failed,
  };
}
