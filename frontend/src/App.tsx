import { Route, Routes } from "react-router";

import { GuestOnly, RequireAuth } from "./auth/guards";
import AppLayout from "./layouts/AppLayout";
import { NAV_ITEMS } from "./navigation";
import DashboardPage from "./pages/DashboardPage";
import ApprovalsPage from "./pages/ApprovalsPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import PlannedPage from "./pages/PlannedPage";
import RegisterPage from "./pages/RegisterPage";
import TasksPage from "./pages/TasksPage";
import ToolsPage from "./pages/ToolsPage";
import WorkflowDetailPage from "./pages/WorkflowDetailPage";
import WorkflowsPage from "./pages/WorkflowsPage";
import HistoryPage from "./pages/HistoryPage";
import SettingsPage from "./pages/SettingsPage";
import WorkspacePage from "./pages/WorkspacePage";

// Pages delivered so far; the rest render a "not built yet" placeholder.
const BUILT = new Set(["/", "/tasks", "/tools", "/workflows", "/approvals", "/workspace", "/history", "/settings"]);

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
          <Route path="tasks" element={<TasksPage />} />
          <Route path="tools" element={<ToolsPage />} />
          <Route path="workflows" element={<WorkflowsPage />} />
          <Route path="workflows/:workflowId" element={<WorkflowDetailPage />} />
          <Route path="approvals" element={<ApprovalsPage />} />
          <Route path="workspace" element={<WorkspacePage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="settings" element={<SettingsPage />} />
          {NAV_ITEMS.filter((item) => !BUILT.has(item.to)).map((item) => (
            <Route key={item.to} path={item.to.slice(1)} element={<PlannedPage item={item} />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
