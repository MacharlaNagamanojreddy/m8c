import { Route, Routes } from "react-router";

import AppLayout from "./layouts/AppLayout";
import { NAV_ITEMS } from "./navigation";
import DashboardPage from "./pages/DashboardPage";
import NotFoundPage from "./pages/NotFoundPage";
import PlannedPage from "./pages/PlannedPage";

export default function App() {
  return (
    <Routes>
      {/* Login and Register (outside the shell) arrive with authentication in Milestone 2. */}
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        {NAV_ITEMS.filter((item) => item.to !== "/").map((item) => (
          <Route key={item.to} path={item.to.slice(1)} element={<PlannedPage item={item} />} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
