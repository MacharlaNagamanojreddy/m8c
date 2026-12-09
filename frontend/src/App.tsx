import { Route, Routes } from "react-router";

import { GuestOnly, RequireAuth } from "./auth/guards";
import AppLayout from "./layouts/AppLayout";
import { NAV_ITEMS } from "./navigation";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import PlannedPage from "./pages/PlannedPage";
import RegisterPage from "./pages/RegisterPage";

export default function App() {
  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<DashboardPage />} />
          {NAV_ITEMS.filter((item) => item.to !== "/").map((item) => (
            <Route key={item.to} path={item.to.slice(1)} element={<PlannedPage item={item} />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
