import {
  Bot,
  CheckSquare,
  History,
  LayoutDashboard,
  Settings,
  ShieldCheck,
  UserCog,
  Workflow,
  Wrench,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Milestone that delivers the page; shown on its placeholder until then. */
  milestone: number;
  description: string;
  /** Shown (and routable) only for administrators. */
  adminOnly?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  {
    to: "/",
    label: "Dashboard",
    icon: LayoutDashboard,
    milestone: 9,
    description: "Workflow totals, pending approvals and recent executions.",
  },
  {
    to: "/workspace",
    label: "Agent Workspace",
    icon: Bot,
    milestone: 9,
    description: "Describe a business task, review the agent's plan and follow its execution step by step.",
  },
  {
    to: "/workflows",
    label: "Workflows",
    icon: Workflow,
    milestone: 3,
    description: "Create workflows and open their execution details and event timeline.",
  },
  {
    to: "/approvals",
    label: "Approval Center",
    icon: ShieldCheck,
    milestone: 7,
    description: "Review actions the agent proposes and approve or reject them before anything executes.",
  },
  {
    to: "/tasks",
    label: "Tasks",
    icon: CheckSquare,
    milestone: 3,
    description: "Tasks extracted by the agent and approved by you, with priorities and deadlines.",
  },
  {
    to: "/history",
    label: "Execution History",
    icon: History,
    milestone: 9,
    description: "Every workflow run, tool call and approval decision, with its audit trail.",
  },
  {
    to: "/tools",
    label: "Tools",
    icon: Wrench,
    milestone: 4,
    description: "The registered tools, their input schemas and which ones require approval.",
  },
  {
    to: "/settings",
    label: "Settings",
    icon: Settings,
    milestone: 9,
    description: "Profile, integrations and model configuration.",
  },
  {
    to: "/admin",
    label: "Admin",
    icon: UserCog,
    milestone: 9,
    description: "Manage accounts and read the audit trail.",
    adminOnly: true,
  },
];
