import DashboardShell from "./DashboardShell";
import ModulePage from "./ModulePage";
import type { ModuleKey } from "./modules";

export default function ModuleEntry({ moduleKey }: {
  moduleKey: Exclude<ModuleKey, "dashboard">;
}) {
  return <DashboardShell><ModulePage moduleKey={moduleKey} /></DashboardShell>;
}
