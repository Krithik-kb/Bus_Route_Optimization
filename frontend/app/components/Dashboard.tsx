"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  ArrowRight, BusIcon, CircleAlert, FileUp, MapPin, Plus, RouteIcon,
  Sparkles, UsersIcon,
} from "./Icons";
import { api, type Bus, type DashboardStats, type Depot, type RoutePlan, type Stop } from "./api";

const RouteMap = dynamic(() => import("./RouteMap"), {
  ssr: false,
  loading: () => <div className="map-placeholder">Loading interactive map…</div>,
});
const routeColors = ["#4d82ee", "#49a17e", "#e88e43", "#8370d2", "#d76e83", "#3b9eb1"];

function StatCard({ icon, title, value, note, tone }: {
  icon: ReactNode; title: string; value: string; note: string; tone: string;
}) {
  return (
    <article className="stat-card">
      <div className={`stat-icon ${tone}`}>{icon}</div>
      <div className="stat-copy">
        <span>{title}</span>
        <strong>{value}</strong>
        <small>{note}</small>
      </div>
    </article>
  );
}

function PlanningStatus({ plan }: { plan: RoutePlan | null }) {
  const current = !plan
    ? "No route generated"
    : plan.plan_type === "baseline"
      ? "Baseline generated"
      : plan.plan_status === "infeasible"
        ? "Optimisation completed · infeasible"
        : plan.approved ? "Approved" : "Awaiting approval";
  const stages = [
    { title: "Baseline generated", reached: !!plan },
    { title: "Optimisation completed", reached: plan?.plan_type === "optimised" },
    { title: "Awaiting approval", reached: plan?.plan_type === "optimised" && plan.plan_status === "feasible" && !plan.approved },
    { title: "Approved", reached: !!plan?.approved },
  ];
  return (
    <section className="card planning-status-card">
      <div className="card-header"><div><h2>Route planning status</h2><p>Current state from the saved route plan</p></div></div>
      <div className="status-current">
        <span className={`status-indicator ${plan?.plan_status === "infeasible" ? "status-warning" : ""}`} />
        <div>
          <strong>{current}</strong>
          <small>{plan ? `${plan.plan_type} · ${plan.unassigned_stops.length} unassigned stops` : "No route plan has been saved."}</small>
        </div>
      </div>
      <div className="status-stages">
        {stages.map((stage) => <span key={stage.title} className={stage.reached ? "stage-reached" : ""}>
          <strong>{stage.title}</strong><small>{stage.reached ? "Reached" : "Not reached"}</small>
        </span>)}
      </div>
    </section>
  );
}

export default function Dashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [buses, setBuses] = useState<Bus[]>([]);
  const [stops, setStops] = useState<Stop[]>([]);
  const [depot, setDepot] = useState<Depot | null>(null);
  const [plans, setPlans] = useState<RoutePlan[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");

  const refresh = useCallback(async () => {
    const [nextStats, nextBuses, nextStops, nextPlans] = await Promise.all([
      api.getDashboardStats(),
      api.getBuses(),
      api.getStops(),
      api.getRouteHistory(),
    ]);
    setStats(nextStats);
    setBuses(nextBuses);
    setStops(nextStops);
    setPlans(nextPlans);
    try {
      setDepot(await api.getSchool());
    } catch (reason) {
      if (!(reason instanceof Error) || reason.message !== "School/depot location is not configured.") {
        throw reason;
      }
      setDepot(null);
    }
    setError("");
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.getDashboardStats(),
      api.getBuses(),
      api.getStops(),
      api.getRouteHistory(),
    ]).then(async ([nextStats, nextBuses, nextStops, nextPlans]) => {
      if (!active) return;
      setStats(nextStats);
      setBuses(nextBuses);
      setStops(nextStops);
      setPlans(nextPlans);
      try {
        const nextDepot = await api.getSchool();
        if (active) setDepot(nextDepot);
      } catch (reason) {
        if (reason instanceof Error && reason.message === "School/depot location is not configured.") {
          if (active) setDepot(null);
        } else {
          throw reason;
        }
      }
      if (active) setError("");
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : "Could not load dashboard data.");
    });
    return () => { active = false; };
  }, []);

  const latestPlan = plans.find((plan) => plan.inputs_current) ?? null;
  const assignedByBus = new Map((latestPlan?.bus_routes ?? []).map((route) => [route.bus_id, route]));
  async function runAction<T>(label: string, action: () => Promise<T>, success: (value: T) => string) {
    setBusy(label);
    setNotice("");
    setError("");
    try {
      const result = await action();
      setNotice(success(result));
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : `${label} failed.`);
    } finally {
      setBusy("");
    }
  };
  const onImport = async (file: File | undefined) => {
    if (!file) return;
    await runAction(
      "Import CSV",
      () => api.importStudents(file),
      (imported) => `Imported ${imported.inserted_rows} students; ${imported.rejected_rows} rows rejected. ${imported.errors.slice(0, 3).map((item) => `Row ${item.row}: ${item.message}`).join(" ")}`,
    );
  };
  const onSeed = (scenario: "standard" | "capacity_shortage") => runAction(
    "Seed scenario",
    () => api.seedScenario(scenario),
    (seeded) => {
      return `Seeded simulated ${seeded.scenario} data: ${seeded.buses_seeded} buses, ${seeded.students_seeded} students and ${seeded.stops_seeded} stops. Existing SIM-* records are refreshed; other records are left unchanged.`;
    },
  );
  const onGenerateBaseline = () => runAction(
    "Generate baseline",
    () => api.generateBaseline(),
    () => "Baseline route generated from the current API data.",
  );
  const onOptimise = () => runAction(
    "Optimise routes",
    () => api.optimiseRoutes(),
    () => "OR-Tools optimisation result saved.",
  );

  const totalDistance = stats?.total_estimated_distance_km;
  return (
    <>
      <div className="demo-banner">
        <CircleAlert aria-hidden="true" />
        <span><strong>Connected planning workspace</strong> — values below are loaded from the FastAPI backend. Seeded records are clearly identified as simulated.</span>
      </div>
      {error && <div className="api-error" role="alert">{error}</div>}

      <section className="stats-grid planning-stats" aria-label="Planning summary">
        <StatCard icon={<BusIcon />} title="Total available buses" value={stats ? String(stats.total_available_buses) : "—"} note="From bus records" tone="blue" />
        <StatCard icon={<UsersIcon />} title="Total students" value={stats ? String(stats.total_students) : "—"} note="From student records" tone="purple" />
        <StatCard icon={<MapPin />} title="Total pickup stops" value={stats ? String(stats.total_pickup_stops) : "—"} note="From pickup-stop records" tone="teal" />
        <StatCard icon={<RouteIcon />} title="Total estimated distance" value={totalDistance === null || totalDistance === undefined ? "— km" : `${totalDistance.toFixed(2)} km`} note="Haversine straight-line estimate" tone="orange" />
        <StatCard icon={<MapPin />} title="Assigned stops" value={stats ? String(stats.assigned_stops) : "—"} note={latestPlan ? "From latest saved plan" : "No route generated"} tone="blue" />
        <StatCard icon={<CircleAlert />} title="Unassigned stops" value={stats ? String(stats.unassigned_stops) : "—"} note={latestPlan ? "Check reasons in route plan" : "Awaiting route planning"} tone="orange" />
      </section>

      <section className="quick-actions card">
        <div className="quick-heading"><div><h2>Quick actions</h2><p>Prepare and plan from persisted workspace data</p></div><span className="demo-tag">API CONNECTED</span></div>
        <div className="quick-action-list">
          <label className="quick-action upload-action">
            <input type="file" accept=".csv,text/csv" disabled={!!busy} onChange={(event) => {
              const file = event.currentTarget.files?.[0];
              void onImport(file);
              event.currentTarget.value = "";
            }} />
            <FileUp /><span>{busy === "Import CSV" ? "Importing…" : "Import CSV"}</span>
          </label>
          <Link className="quick-action" href="/bus-management"><Plus /><span>Add Bus</span></Link>
          <Link className="quick-action" href="/student-management"><Plus /><span>Add Student</span></Link>
          <button className="quick-action" disabled={!!busy} onClick={() => void onGenerateBaseline()}>
            <RouteIcon /><span>{busy === "Generate baseline" ? "Generating…" : "Generate Baseline Routes"}</span>
          </button>
          <button className="quick-action" disabled={!!busy} onClick={() => void onOptimise()}>
            <Sparkles /><span>{busy === "Optimise routes" ? "Optimising…" : "Optimise Routes"}</span>
          </button>
          <button className="quick-action" disabled={!!busy} onClick={() => void onSeed("standard")}>
            <UsersIcon /><span>Load 150-Student Demo</span>
          </button>
          <button className="quick-action" disabled={!!busy} onClick={() => void onSeed("capacity_shortage")}>
            <CircleAlert /><span>Seed Capacity Shortage</span>
          </button>
        </div>
        {(notice || error) && <div className={error ? "action-feedback api-error" : "action-feedback"} role={error ? "alert" : "status"}>{error || notice}</div>}
      </section>

      <section className="planning-grid">
        <section className="card route-card">
          <div className="card-header">
            <div><h2>Planned route overview</h2><p>School/depot, pickup stops and saved route sequences</p></div>
            <span className="demo-tag">{latestPlan ? latestPlan.plan_type.toUpperCase() : "NO PLAN"}</span>
          </div>
          <div className="map-wrap" aria-label="Interactive map of the school depot and planned pickup routes">
            {depot
              ? <RouteMap depot={depot} stops={stops} plan={latestPlan} />
              : <div className="map-placeholder">Set the school/depot location or load the simulated scenario to show pickup locations on the map.</div>}
            <div className="map-note">{latestPlan
              ? `Haversine straight-line estimates · ${latestPlan.unassigned_stops.length} unassigned stops`
              : "No route generated. Stops are shown without proposed routes."}</div>
          </div>
          <div className="route-legend">
            {(latestPlan?.bus_routes ?? []).map((route, index) => (
              <span key={route.bus_id}><i style={{ backgroundColor: routeColors[index % routeColors.length] }} />{route.bus_id}</span>
            ))}
            <span><i className="unassigned-key" />Unassigned stop</span>
          </div>
        </section>

        <section className="card fleet-card">
          <div className="card-header">
            <div><h2>Bus capacity overview</h2><p>{buses.length} buses · {buses.reduce((sum, bus) => sum + bus.capacity, 0)} seats</p></div>
            <span className="demo-tag">API DATA</span>
          </div>
          <div className="capacity-table-wrap">
            <table className="capacity-table">
              <thead><tr><th>Bus ID</th><th>Seats</th><th>Assigned</th><th>Remaining</th><th>Utilisation</th></tr></thead>
              <tbody>{buses.map((bus, index) => {
                const route = assignedByBus.get(bus.bus_id);
                const assigned = route?.assigned_students ?? 0;
                const utilization = route?.capacity_utilisation_percent ?? 0;
                return <tr key={bus.bus_id}>
                  <td><span className="bus-id-mark" style={{ background: routeColors[index % routeColors.length] }} />{bus.bus_id}</td>
                  <td>{bus.capacity}</td><td>{assigned}</td>
                  <td>{route?.remaining_seats ?? bus.capacity}</td>
                  <td><div className="utilisation"><span>{utilization}%</span><i><b style={{ width: `${utilization}%` }} /></i></div></td>
                </tr>;
              })}</tbody>
            </table>
          </div>
          <div className="capacity-footnote">
            {latestPlan
              ? `Saved plan · ${latestPlan.plan_status}. ${latestPlan.unassigned_stops.length} stops unassigned.`
              : "No route generated; assigned students are zero until a plan is returned by the route engine."}
          </div>
        </section>
      </section>
      <PlanningStatus plan={latestPlan} />
      <div className="planning-help"><ArrowRight aria-hidden="true" /> Manage data in the module pages; route generation uses the saved bus, student, stop and depot records.</div>
    </>
  );
}
