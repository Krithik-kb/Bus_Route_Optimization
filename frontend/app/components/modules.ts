import {
  BusIcon,
  ClipboardCheck,
  FileChartColumn,
  GitCompareArrows,
  GridIcon,
  MapPin,
  RouteIcon,
  Settings,
  UsersIcon,
  type LucideIcon,
} from "./Icons";

export type ModuleKey =
  | "dashboard"
  | "bus-management"
  | "student-management"
  | "pickup-stops"
  | "route-planner"
  | "route-comparison"
  | "approvals-versions"
  | "reports"
  | "settings";

export const modules: { key: ModuleKey; label: string; href: string; icon: LucideIcon }[] = [
  { key: "dashboard", label: "Dashboard", href: "/", icon: GridIcon },
  { key: "bus-management", label: "Bus Management", href: "/bus-management", icon: BusIcon },
  { key: "student-management", label: "Student Management", href: "/student-management", icon: UsersIcon },
  { key: "pickup-stops", label: "Pickup Stops", href: "/pickup-stops", icon: MapPin },
  { key: "route-planner", label: "Route Planner", href: "/route-planner", icon: RouteIcon },
  { key: "route-comparison", label: "Route Comparison", href: "/route-comparison", icon: GitCompareArrows },
  { key: "approvals-versions", label: "Approvals & Versions", href: "/approvals-versions", icon: ClipboardCheck },
  { key: "reports", label: "Reports", href: "/reports", icon: FileChartColumn },
  { key: "settings", label: "Settings", href: "/settings", icon: Settings },
];

export function isModuleKey(value: string): value is ModuleKey {
  return modules.some((module) => module.key === value);
}
