import { useAuth } from "../context/AuthContext";

/** URL prefix of the signed-in user's area, so shared pages link within their own role's routes. */
export default function useBasePath() {
  const { user } = useAuth();
  if (user?.role === "ADMIN") return "/admin";
  if (user?.role === "STUDENT") return "/student";
  return "/faculty";
}
