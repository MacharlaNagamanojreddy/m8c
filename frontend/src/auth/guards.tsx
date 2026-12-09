import { Navigate, Outlet, useLocation } from "react-router";

import { useAuth } from "../hooks/useAuth";
import NotFoundPage from "../pages/NotFoundPage";

function FullPageSpinner() {
  return (
    <div className="flex min-h-dvh items-center justify-center" role="status" aria-label="Loading">
      <span className="size-6 animate-spin rounded-full border-2 border-gray-300 border-t-brand-600" />
    </div>
  );
}

/** Routes inside require a signed-in user; others go to /login and come back after. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageSpinner />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}

/** Login and register are only for signed-out visitors. */
export function GuestOnly() {
  const { status } = useAuth();
  if (status === "loading") return <FullPageSpinner />;
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <Outlet />;
}

/** Admin-only routes: everyone else sees the normal not-found page, not a hint that the page exists. */
export function RequireAdmin() {
  const { user } = useAuth();
  if (user?.role !== "admin") return <NotFoundPage />;
  return <Outlet />;
}
