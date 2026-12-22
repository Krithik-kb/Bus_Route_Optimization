"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  ArrowRight, BusIcon, CircleAlert, FileUp, MapPin, Plus, RouteIcon,
  Sparkles, UsersIcon,
} from "./Icons";
import {
  api,
  type Bus,
  type CSVImportResult,
  type Depot,
  type RouteComparisonData,
  type RoutePlan,
  type Stop,
  type Student,
} from "./api";
import type { ModuleKey } from "./modules";

const RouteMap = dynamic(() => import("./RouteMap"), {
  ssr: false,
  loading: () => <div className="map-placeholder">Loading interactive map…</div>,
});
const routeColors = ["#4d82ee", "#49a17e", "#e88e43", "#8370d2", "#d76e83", "#3b9eb1"];

function messageOf(reason: unknown): string {
  return reason instanceof Error ? reason.message : "The request failed.";
}

function PageIntro({ eyebrow, description, action }: { eyebrow: string; description: string; action?: ReactNode }) {
  return (
    <div className="module-intro">
      <div><p className="eyebrow">{eyebrow}</p><p className="module-description">{description}</p></div>
      {action}
    </div>
  );
}

function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <div className={error ? "api-error module-notice" : "demo-banner module-notice"} role={error ? "alert" : "status"}>
    {!error && <CircleAlert aria-hidden="true" />}<span>{children}</span>
  </div>;
}

function Panel({ title, description, children, className = "" }: {
  title: string; description?: string; children: ReactNode; className?: string;
}) {
  return (
    <section className={`card module-panel ${className}`}>
      <div className="card-header"><div><h2>{title}</h2>{description && <p>{description}</p>}</div></div>
      {children}
    </section>
  );
}

function EmptyPlanningState({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty-state"><div className="empty-icon"><RouteIcon /></div><h3>{title}</h3><p>{children}</p></div>;
}

function LoadState({ loading, error, children }: { loading: boolean; error: string; children: ReactNode }) {
  if (loading) return <p className="module-footer-note">Loading records from the API…</p>;
  if (error) return <Notice error>{error}</Notice>;
  return children;
}

function PlanDetails({ plan }: { plan: RoutePlan }) {
  return (
    <div className="plan-result">
      <div className="plan-result-heading">
        <div><strong>{plan.plan_type === "baseline" ? "Baseline plan" : "Optimised plan"}</strong>
          <small>{plan.plan_status.toUpperCase()} · {plan.solver_status} · {new Date(plan.created_at).toLocaleString()}</small></div>
        <strong>{plan.total_estimated_distance_km.toFixed(2)} km</strong>
      </div>
      <p className="module-footer-note">Haversine straight-line distance estimate; road distance and travel time are not modelled. Independent validation: {plan.validation.valid ? "passed" : "failed"}.</p>
      {!plan.inputs_current && <Notice error>This version uses older planning inputs. Generate a new baseline before optimisation or approval.</Notice>}
      {plan.validation.violations.length > 0 && <ul className="error-list">{plan.validation.violations.map((item) => <li key={item}>{item}</li>)}</ul>}
      <div className="table-scroll"><table className="data-table">
        <thead><tr><th>Bus</th><th>Stops</th><th>Students</th><th>Seats left</th><th>Utilisation</th><th>Distance</th></tr></thead>
        <tbody>{plan.bus_routes.map((route, index) => <tr key={route.bus_id}>
          <td><span className="bus-id-mark" style={{ background: routeColors[index % routeColors.length] }} />{route.bus_id}</td>
          <td>{route.stops.length}</td><td>{route.assigned_students}</td><td>{route.remaining_seats}</td>
          <td>{route.capacity_utilisation_percent}%</td><td>{route.distance_km.toFixed(2)} km</td>
        </tr>)}</tbody>
      </table></div>
      <ol className="route-sequence-list">
        {plan.bus_routes.map((route, index) => <li key={route.bus_id}>
          <strong style={{ color: routeColors[index % routeColors.length] }}>{route.bus_id}</strong>
          {route.stops.length
            ? <span>{route.stops.map((stop) => `${stop.sequence}. ${stop.name} (${stop.student_count})`).join(" → ")}</span>
            : <span>No stops assigned.</span>}
        </li>)}
      </ol>
      {plan.unassigned_stops.length > 0 && <div className="unassigned-list">
        <strong>Unassigned stops ({plan.unassigned_stops.length})</strong>
        <ul>{plan.unassigned_stops.map((stop) => <li key={stop.stop_id}>
          {stop.name} · {stop.student_count} students — {stop.reason}
        </li>)}</ul>
      </div>}
    </div>
  );
}

export default function ModulePage({ moduleKey }: { moduleKey: Exclude<ModuleKey, "dashboard"> }) {
  switch (moduleKey) {
    case "bus-management": return <BusManagement />;
    case "student-management": return <StudentManagement />;
    case "pickup-stops": return <PickupStops />;
    case "route-planner": return <RoutePlanner />;
    case "route-comparison": return <RouteComparison />;
    case "approvals-versions": return <ApprovalsVersions />;
    case "reports": return <Reports />;
    case "settings": return <SettingsPage />;
  }
}

function BusManagement() {
  const [buses, setBuses] = useState<Bus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [busId, setBusId] = useState("");
  const [capacity, setCapacity] = useState("");
  const [saving, setSaving] = useState(false);

  const refresh = useCallback(async () => {
    try { setBuses(await api.getBuses()); setError(""); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    api.getBuses().then((items) => {
      if (active) { setBuses(items); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      if (editing) {
        await api.updateBus(editing, { capacity: Number(capacity) });
        setNotice(`${editing} updated.`);
      } else {
        await api.createBus({ bus_id: busId.trim(), capacity: Number(capacity) });
        setNotice(`${busId.trim()} created.`);
      }
      setEditing(null); setBusId(""); setCapacity("");
      await refresh();
    } catch (reason) { setError(messageOf(reason)); }
    finally { setSaving(false); }
  }

  async function remove(bus: Bus) {
    setError(""); setNotice("");
    try { await api.deleteBus(bus.bus_id); setNotice(`${bus.bus_id} deleted.`); await refresh(); }
    catch (reason) { setError(messageOf(reason)); }
  }

  function edit(bus: Bus) {
    setEditing(bus.bus_id); setBusId(bus.bus_id); setCapacity(String(bus.capacity)); setNotice("");
  }

  return (
    <>
      <PageIntro eyebrow="FLEET SETUP" description="Create and maintain available buses and verified seating capacity." action={
        <button className="primary-button" onClick={() => { setEditing(null); setBusId(""); setCapacity(""); }}>
          <Plus /> Add bus
        </button>
      } />
      <Notice>Bus records are saved to the backend and used as individual CVRP capacity constraints.</Notice>
      <form className="inline-form card" onSubmit={submit}>
        <label>Bus ID<input value={busId} onChange={(event) => setBusId(event.target.value)} required disabled={!!editing} placeholder="e.g. BUS-006" /></label>
        <label>Seating capacity<input value={capacity} onChange={(event) => setCapacity(event.target.value)} type="number" min="1" step="1" required placeholder="e.g. 40" /></label>
        <button className="primary-button" type="submit" disabled={saving}>{saving ? "Saving…" : editing ? "Save changes" : "Add bus"}</button>
        {editing && <button className="text-button" type="button" onClick={() => { setEditing(null); setBusId(""); setCapacity(""); }}>Cancel</button>}
      </form>
      {notice && <Notice>{notice}</Notice>}
      <Panel title={`Bus capacity overview · ${buses.length}`} description="Assigned capacity updates when a route plan is generated.">
        <LoadState loading={loading} error={error}>
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Bus ID</th><th>Capacity</th><th>Assigned students</th><th>Remaining seats</th><th>Utilisation</th><th>Actions</th></tr></thead>
            <tbody>{buses.map((bus) => <tr key={bus.bus_id}>
              <td><span className="bus-id-mark" style={{ background: "#4d82ee" }} />{bus.bus_id}</td>
              <td>{bus.capacity}</td><td>—</td><td>—</td><td>—</td>
              <td><button className="table-action" onClick={() => edit(bus)}>Edit</button><button className="table-action danger" onClick={() => void remove(bus)}>Delete</button></td>
            </tr>)}</tbody>
          </table>{buses.length === 0 && <EmptyPlanningState title="No buses yet">Add buses and their actual seating capacities before generating a plan.</EmptyPlanningState>}</div>
        </LoadState>
      </Panel>
    </>
  );
}

function StudentManagement() {
  const [students, setStudents] = useState<Student[]>([]);
  const [stops, setStops] = useState<Stop[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [studentId, setStudentId] = useState("");
  const [name, setName] = useState("");
  const [stopId, setStopId] = useState("");
  const [importResult, setImportResult] = useState<CSVImportResult | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [nextStudents, nextStops] = await Promise.all([api.getStudents(), api.getStops()]);
      setStudents(nextStudents); setStops(nextStops); setError("");
    } catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    Promise.all([api.getStudents(), api.getStops()]).then(([nextStudents, nextStops]) => {
      if (active) { setStudents(nextStudents); setStops(nextStops); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setNotice("");
    try {
      if (editing) {
        await api.updateStudent(editing, { name: name.trim(), pickup_stop_id: stopId });
        setNotice(`${editing} updated.`);
      } else {
        await api.createStudent({ student_id: studentId.trim(), name: name.trim(), pickup_stop_id: stopId });
        setNotice(`${studentId.trim()} created.`);
      }
      setEditing(null); setStudentId(""); setName(""); setStopId("");
      await refresh();
    } catch (reason) { setError(messageOf(reason)); }
  }

  async function remove(student: Student) {
    setError(""); setNotice("");
    try { await api.deleteStudent(student.student_id); setNotice(`${student.student_id} deleted.`); await refresh(); }
    catch (reason) { setError(messageOf(reason)); }
  }

  async function importCsv(file: File | undefined) {
    if (!file) return;
    setError(""); setNotice(""); setImportResult(null);
    try {
      const result = await api.importStudents(file);
      setImportResult(result);
      setNotice(`Imported ${result.inserted_rows} of ${result.total_rows} rows; ${result.rejected_rows} rejected.`);
      await refresh();
    } catch (reason) { setError(messageOf(reason)); }
  }

  return (
    <>
      <PageIntro eyebrow="STUDENT ROSTER" description="Manage student records and their required pickup-stop references." action={
        <label className="secondary-button upload-csv"><FileUp /> Import CSV<input type="file" accept=".csv,text/csv" onChange={(event) => { void importCsv(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} /></label>
      } />
      <Notice><strong>CSV format:</strong> student_id, name, pickup_stop_id. Each row is validated; invalid or duplicate rows are reported without blocking valid rows.</Notice>
      <form className="inline-form card" onSubmit={submit}>
        <label>Student ID<input value={studentId} onChange={(event) => setStudentId(event.target.value)} required disabled={!!editing} placeholder="e.g. STU-151" /></label>
        <label>Name<input value={name} onChange={(event) => setName(event.target.value)} required placeholder="Student name" /></label>
        <label>Pickup stop<select value={stopId} onChange={(event) => setStopId(event.target.value)} required>
          <option value="">Select a saved stop</option>{stops.map((stop) => <option key={stop.stop_id} value={stop.stop_id}>{stop.name} ({stop.stop_id})</option>)}
        </select></label>
        <button className="primary-button" type="submit" disabled={!stops.length}>{editing ? "Save changes" : "Add student"}</button>
        {editing && <button className="text-button" type="button" onClick={() => { setEditing(null); setStudentId(""); setName(""); setStopId(""); }}>Cancel</button>}
      </form>
      {notice && <Notice>{notice}</Notice>}
      {error && <Notice error>{error}</Notice>}
      {importResult && importResult.errors.length > 0 && <Panel title={`Rejected CSV rows · ${importResult.rejected_rows}`}>
        <ul className="error-list">{importResult.errors.map((item) => <li key={`${item.row}-${item.student_id ?? "row"}`}>Row {item.row}{item.student_id ? ` (${item.student_id})` : ""}: {item.message}</li>)}</ul>
      </Panel>}
      <Panel title={`Student register · ${students.length}`} description="Student counts contribute to pickup-stop demand for routing.">
        <LoadState loading={loading} error={error}>
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Student ID</th><th>Name</th><th>Pickup stop</th><th>Route assignment</th><th>Actions</th></tr></thead>
            <tbody>{students.map((student) => <tr key={student.student_id}>
              <td>{student.student_id}</td><td><span className="student-avatar"><UsersIcon /></span>{student.name}</td>
              <td>{stops.find((stop) => stop.stop_id === student.pickup_stop_id)?.name ?? student.pickup_stop_id}</td>
              <td><span className="pill pending">See route plan</span></td>
              <td><button className="table-action" onClick={() => { setEditing(student.student_id); setStudentId(student.student_id); setName(student.name); setStopId(student.pickup_stop_id); }}>Edit</button>
                <button className="table-action danger" onClick={() => void remove(student)}>Delete</button></td>
            </tr>)}</tbody>
          </table>{students.length === 0 && <EmptyPlanningState title="No students yet">Create a student or import a CSV containing valid pickup-stop IDs.</EmptyPlanningState>}</div>
        </LoadState>
      </Panel>
    </>
  );
}

function PickupStops() {
  const [stops, setStops] = useState<Stop[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [stopId, setStopId] = useState("");
  const [name, setName] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");

  const refresh = useCallback(async () => {
    try { setStops(await api.getStops()); setError(""); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    api.getStops().then((items) => {
      if (active) { setStops(items); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setNotice("");
    const coordinates = { latitude: Number(latitude), longitude: Number(longitude) };
    try {
      if (editing) {
        await api.updateStop(editing, { name: name.trim(), ...coordinates });
        setNotice(`${editing} updated.`);
      } else {
        await api.createStop({ stop_id: stopId.trim(), name: name.trim(), ...coordinates });
        setNotice(`${stopId.trim()} created.`);
      }
      setEditing(null); setStopId(""); setName(""); setLatitude(""); setLongitude("");
      await refresh();
    } catch (reason) { setError(messageOf(reason)); }
  }

  async function remove(stop: Stop) {
    setError(""); setNotice("");
    try { await api.deleteStop(stop.stop_id); setNotice(`${stop.stop_id} deleted.`); await refresh(); }
    catch (reason) { setError(messageOf(reason)); }
  }

  return (
    <>
      <PageIntro eyebrow="PICKUP LOCATIONS" description="Maintain geocoded pickup points used to calculate route distances." />
      <Notice>Coordinates must be valid latitude/longitude values. Distances are straight-line estimates, not road or walking distances.</Notice>
      <form className="inline-form card" onSubmit={submit}>
        <label>Stop ID<input value={stopId} onChange={(event) => setStopId(event.target.value)} required disabled={!!editing} placeholder="e.g. STOP-013" /></label>
        <label>Stop name<input value={name} onChange={(event) => setName(event.target.value)} required placeholder="Pickup stop name" /></label>
        <label>Latitude<input value={latitude} onChange={(event) => setLatitude(event.target.value)} type="number" min="-90" max="90" step="any" required /></label>
        <label>Longitude<input value={longitude} onChange={(event) => setLongitude(event.target.value)} type="number" min="-180" max="180" step="any" required /></label>
        <button className="primary-button" type="submit">{editing ? "Save changes" : "Add pickup stop"}</button>
        {editing && <button className="text-button" type="button" onClick={() => { setEditing(null); setStopId(""); setName(""); setLatitude(""); setLongitude(""); }}>Cancel</button>}
      </form>
      {notice && <Notice>{notice}</Notice>}
      {error && <Notice error>{error}</Notice>}
      <Panel title={`Pickup stop register · ${stops.length}`} description="Stop coordinates and student demand are used by baseline and CVRP route generation.">
        <LoadState loading={loading} error={error}>
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Stop ID</th><th>Pickup stop</th><th>Latitude</th><th>Longitude</th><th>Actions</th></tr></thead>
            <tbody>{stops.map((stop) => <tr key={stop.stop_id}>
              <td>{stop.stop_id}</td><td><MapPin className="table-icon" />{stop.name}</td>
              <td>{stop.latitude.toFixed(5)}</td><td>{stop.longitude.toFixed(5)}</td>
              <td><button className="table-action" onClick={() => { setEditing(stop.stop_id); setStopId(stop.stop_id); setName(stop.name); setLatitude(String(stop.latitude)); setLongitude(String(stop.longitude)); }}>Edit</button>
                <button className="table-action danger" onClick={() => void remove(stop)}>Delete</button></td>
            </tr>)}</tbody>
          </table>{stops.length === 0 && <EmptyPlanningState title="No pickup stops yet">Add coordinates or load a reproducible simulated scenario.</EmptyPlanningState>}</div>
        </LoadState>
      </Panel>
    </>
  );
}

function RoutePlanner() {
  const [comparison, setComparison] = useState<RouteComparisonData | null>(null);
  const [plan, setPlan] = useState<RoutePlan | null>(null);
  const [stops, setStops] = useState<Stop[]>([]);
  const [depot, setDepot] = useState<Depot | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [nextComparison, nextStops] = await Promise.all([api.compareRoutes(), api.getStops()]);
      setComparison(nextComparison); setStops(nextStops);
      setPlan(
        nextComparison.optimised?.inputs_current
          ? nextComparison.optimised
          : nextComparison.baseline?.inputs_current ? nextComparison.baseline : null,
      );
      try { setDepot(await api.getSchool()); }
      catch (reason) {
        if (!(reason instanceof Error) || reason.message !== "School/depot location is not configured.") throw reason;
        setDepot(null);
      }
      setError("");
    } catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    Promise.all([api.compareRoutes(), api.getStops()]).then(async ([nextComparison, nextStops]) => {
      if (!active) return;
      setComparison(nextComparison); setStops(nextStops);
      setPlan(nextComparison.optimised ?? nextComparison.baseline);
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
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function generate() {
    setBusy("baseline"); setError("");
    try { setPlan(await api.generateBaseline()); await refresh(); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setBusy(""); }
  }

  async function optimise() {
    setBusy("optimised"); setError("");
    try { setPlan(await api.optimiseRoutes()); await refresh(); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setBusy(""); }
  }

  return (
    <>
      <PageIntro eyebrow="ROUTE PLANNING" description="Generate a nearest-neighbour baseline, then solve the capacity-constrained CVRP with OR-Tools." />
      {error && <Notice error>{error}</Notice>}
      <section className="planner-actions-grid">
        <Panel title="Baseline routes" description="Greedy nearest-neighbour assignment; each stop is assigned or returned with a reason.">
          <div className="planner-action-body"><div className="step-icon blue"><RouteIcon /></div><p>Uses current saved buses, student pickup-stop demand, school/depot and stop coordinates.</p>
            <button className="primary-button" disabled={!!busy} onClick={() => void generate()}><RouteIcon />{busy === "baseline" ? "Generating…" : "Generate baseline routes"}</button></div>
        </Panel>
        <Panel title="Route optimisation" description="OR-Tools CVRP with a separate seating-capacity constraint for every bus.">
          <div className="planner-action-body"><div className="step-icon purple"><Sparkles /></div><p>Requires a baseline generated from the same unchanged input records. Infeasible stops remain explicit.</p>
            <button className="secondary-button" disabled={!!busy || !comparison?.baseline?.inputs_current} onClick={() => void optimise()}><Sparkles />{busy === "optimised" ? "Optimising…" : "Optimise routes"}</button></div>
        </Panel>
      </section>
      <Panel title="Planning status" description="Results and validation come from the persisted route planner response.">
        <LoadState loading={loading} error="">
          {plan
            ? <div className="status-current"><span className={`status-indicator ${plan.plan_status === "infeasible" ? "status-warning" : ""}`} /><div>
              <strong>{plan.plan_type === "baseline" ? "Baseline generated" : plan.plan_status === "feasible" ? plan.approved ? "Approved" : "Awaiting approval" : "Optimisation completed · infeasible"}</strong>
              <small>{plan.unassigned_stops.length} unassigned stops · independent validation {plan.validation.valid ? "passed" : "failed"}</small>
            </div></div>
            : <EmptyPlanningState title="No route generated">Add bus, student, pickup-stop and depot data before generating a route.</EmptyPlanningState>}
        </LoadState>
      </Panel>
      {plan && <Panel title="Route result" description={`${plan.total_estimated_distance_km.toFixed(2)} km · Haversine straight-line estimate`}>
        <PlanDetails plan={plan} />
      </Panel>}
      {plan && depot && <Panel title="Interactive route map" description="Proposed route lines, pickup sequence markers, depot and unassigned stops.">
        <div className="module-map-wrap"><RouteMap depot={depot} stops={stops} plan={plan} /></div>
      </Panel>}
      {!loading && plan && !depot && <Notice>Set the school/depot coordinates in Settings to display routes on the map.</Notice>}
    </>
  );
}

function RouteComparison() {
  const [comparison, setComparison] = useState<RouteComparisonData | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try { setComparison(await api.compareRoutes()); setError(""); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    api.compareRoutes().then((result) => {
      if (active) { setComparison(result); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  const plans = [comparison?.baseline, comparison?.optimised].filter((plan): plan is RoutePlan => plan !== null && plan !== undefined);
  return (
    <>
      <PageIntro eyebrow="ROUTE COMPARISON" description="Compare saved baseline and optimised plans on the same input snapshot." action={
        <button className="secondary-button" onClick={() => void refresh()}>Refresh comparison</button>
      } />
      {error && <Notice error>{error}</Notice>}
      <LoadState loading={loading} error="">
        {plans.length === 0
          ? <Notice>No route candidates exist yet. Generate a baseline first; no metrics are fabricated.</Notice>
          : <div className="compare-metrics">
            <div className="metric-placeholder"><span>Baseline distance</span><strong>{comparison?.baseline ? `${comparison.baseline.total_estimated_distance_km.toFixed(2)} km` : "—"}</strong><small>Straight-line estimate</small></div>
            <div className="metric-placeholder"><span>Optimised distance</span><strong>{comparison?.optimised ? `${comparison.optimised.total_estimated_distance_km.toFixed(2)} km` : "—"}</strong><small>Straight-line estimate</small></div>
            <div className="metric-placeholder"><span>Estimated reduction</span><strong>{comparison?.estimated_distance_reduction_km === null || comparison?.estimated_distance_reduction_km === undefined ? "—" : `${comparison.estimated_distance_reduction_km.toFixed(2)} km`}</strong><small>{comparison?.estimated_distance_reduction_percent === null || comparison?.estimated_distance_reduction_percent === undefined ? "No comparable distance" : `${comparison.estimated_distance_reduction_percent.toFixed(1)}%`}</small></div>
            <div className="metric-placeholder"><span>Unassigned stops</span><strong>{comparison?.optimised?.unassigned_stops.length ?? comparison?.baseline?.unassigned_stops.length ?? "—"}</strong><small>Latest available plan</small></div>
          </div>}
      </LoadState>
      {plans.some((plan) => !plan.inputs_current) && <Notice error>Some displayed versions were generated from older planning inputs; they remain available for history, but cannot be approved as current plans.</Notice>}
      <section className="planner-actions-grid">
        {plans.map((plan) => <Panel key={plan.route_id} title={`${plan.plan_type === "baseline" ? "Baseline" : "Optimised"} plan`} description={`${plan.plan_status} · ${plan.route_id.slice(0, 10)}`}>
          <PlanDetails plan={plan} />
        </Panel>)}
      </section>
      {plans.length > 0 && <p className="module-footer-note">Distances are Haversine straight-line estimates, not road distances. Capacity and stop-coverage checks are independently validated before saving.</p>}
    </>
  );
}

function ApprovalsVersions() {
  const [plans, setPlans] = useState<RoutePlan[]>([]);
  const [coordinator, setCoordinator] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    try { setPlans(await api.getRouteHistory()); setError(""); }
    catch (reason) { setError(messageOf(reason)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    let active = true;
    api.getRouteHistory().then((items) => {
      if (active) { setPlans(items); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);
  const optimisedPlan = plans.find((plan) => plan.plan_type === "optimised") ?? null;

  async function approve(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!optimisedPlan) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await api.approveRoute(optimisedPlan.route_id, coordinator.trim());
      setNotice("Route plan approved and saved to its version history.");
      setCoordinator("");
      await refresh();
    } catch (reason) { setError(messageOf(reason)); }
    finally { setBusy(false); }
  }

  return (
    <>
      <PageIntro eyebrow="GOVERNANCE" description="Coordinator approval applies to a specific saved route version; route history is retained." />
      {error && <Notice error>{error}</Notice>}{notice && <Notice>{notice}</Notice>}
      <Panel title="Coordinator approval" description="Only a feasible optimised plan with complete stop coverage can be approved.">
        <LoadState loading={loading} error="">
          {!optimisedPlan
            ? <EmptyPlanningState title="No optimised route">Generate and optimise a route before seeking approval.</EmptyPlanningState>
            : optimisedPlan.approved
              ? <div className="status-current"><span className="status-indicator" /><div>
                <strong>Approved by {optimisedPlan.approved_by}</strong>
                <small>{optimisedPlan.approved_at ? new Date(optimisedPlan.approved_at).toLocaleString() : ""} · version {optimisedPlan.route_id}</small>
              </div></div>
              : <><div className="status-current"><span className={`status-indicator ${optimisedPlan.plan_status === "infeasible" || !optimisedPlan.inputs_current ? "status-warning" : ""}`} /><div>
                <strong>{!optimisedPlan.inputs_current ? "Not approvable · inputs changed" : optimisedPlan.plan_status === "feasible" ? "Awaiting approval" : "Not approvable · infeasible plan"}</strong>
                <small>{optimisedPlan.unassigned_stops.length} unassigned stops · plan {optimisedPlan.route_id}</small>
              </div></div>
                <form className="inline-form" onSubmit={approve}>
                  <label>Coordinator name<input value={coordinator} onChange={(event) => setCoordinator(event.target.value)} required placeholder="Enter approver name" /></label>
                  <button className="primary-button" type="submit" disabled={busy || !optimisedPlan.inputs_current || optimisedPlan.plan_status !== "feasible" || optimisedPlan.unassigned_stops.length > 0}>{busy ? "Approving…" : "Approve this version"}</button>
                </form></>}
        </LoadState>
      </Panel>
      <Panel title={`Route version history · ${plans.length}`} description="Each baseline and optimisation result is stored as a separate version.">
        <LoadState loading={loading} error="">
          {plans.length === 0
            ? <EmptyPlanningState title="No saved versions">Versions appear after baseline or optimisation results are generated.</EmptyPlanningState>
            : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Version</th><th>Type</th><th>Status</th><th>Distance</th><th>Unassigned</th><th>Approval</th><th>Created</th></tr></thead>
              <tbody>{plans.map((plan) => <tr key={plan.route_id}>
                <td>{plan.route_id.slice(0, 10)}</td><td>{plan.plan_type}</td><td>{plan.plan_status}</td>
                <td>{plan.total_estimated_distance_km.toFixed(2)} km</td><td>{plan.unassigned_stops.length}</td>
                <td>{plan.approved ? `Approved · ${plan.approved_by}` : "Not approved"}</td>
                <td>{new Date(plan.created_at).toLocaleString()}</td>
              </tr>)}</tbody>
            </table></div>}
        </LoadState>
      </Panel>
    </>
  );
}

function Reports() {
  const [plans, setPlans] = useState<RoutePlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    api.getRouteHistory().then((items) => {
      if (active) { setPlans(items); setError(""); }
    }).catch((reason: unknown) => {
      if (active) setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);
  const plan = plans[0] ?? null;

  async function download(format: "csv" | "json") {
    if (!plan) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await api.exportRoute(plan.route_id, format);
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = `route-${plan.route_id}.${format}`;
      anchor.click(); URL.revokeObjectURL(url);
      setNotice(`${format.toUpperCase()} export downloaded for route version ${plan.route_id}.`);
    } catch (reason) { setError(messageOf(reason)); }
    finally { setBusy(false); }
  }

  return (
    <>
      <PageIntro eyebrow="PLANNING REPORTS" description="Export saved route versions and review actual planning metrics." action={
        <div className="button-group">
          <button className="secondary-button" disabled={loading} onClick={() => {
            setLoading(true);
            api.getRouteHistory().then(setPlans).catch((reason: unknown) => setError(messageOf(reason))).finally(() => setLoading(false));
          }}>Refresh</button>
          <button className="secondary-button" disabled={!plan || busy} onClick={() => void download("csv")}>Export CSV</button>
          <button className="secondary-button" disabled={!plan || busy} onClick={() => void download("json")}>Export JSON</button>
        </div>
      } />
      {error && <Notice error>{error}</Notice>}{notice && <Notice>{notice}</Notice>}
      <LoadState loading={loading} error="">
        {!plan
          ? <Notice>No saved route report exists yet. Generate a route to enable export.</Notice>
          : <>
            <div className="compare-metrics">
              <div className="metric-placeholder"><span>Estimated distance</span><strong>{plan.total_estimated_distance_km.toFixed(2)} km</strong><small>Haversine straight-line estimate</small></div>
              <div className="metric-placeholder"><span>Assigned stops</span><strong>{plan.bus_routes.reduce((sum, route) => sum + route.stops.length, 0)}</strong><small>From saved routes</small></div>
              <div className="metric-placeholder"><span>Students routed</span><strong>{plan.bus_routes.reduce((sum, route) => sum + route.assigned_students, 0)}</strong><small>Within bus capacities</small></div>
              <div className="metric-placeholder"><span>Unassigned stops</span><strong>{plan.unassigned_stops.length}</strong><small>{plan.plan_status}</small></div>
            </div>
            <Panel title="Current report" description={`${plan.plan_type} · ${plan.route_id} · ${new Date(plan.created_at).toLocaleString()}`}>
              <PlanDetails plan={plan} />
            </Panel>
          </>}
      </LoadState>
    </>
  );
}

function SettingsPage() {
  const [depot, setDepot] = useState<Depot | null>(null);
  const [name, setName] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    api.getSchool().then((next) => {
      if (active) {
        setDepot(next); setName(next.name); setLatitude(String(next.latitude));
        setLongitude(String(next.longitude)); setError("");
      }
    }).catch((reason: unknown) => {
      if (!active) return;
      if (reason instanceof Error && reason.message === "School/depot location is not configured.") {
        setDepot(null); setError("");
      } else setError(messageOf(reason));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(""); setNotice("");
    try {
      const saved = await api.updateSchool({ name: name.trim(), latitude: Number(latitude), longitude: Number(longitude) });
      setDepot(saved); setNotice("School/depot location saved.");
    } catch (reason) { setError(messageOf(reason)); }
    finally { setSaving(false); }
  }

  return (
    <>
      <PageIntro eyebrow="WORKSPACE SETTINGS" description="Configure the school/depot coordinate used as each bus route's start and end point." />
      {error && <Notice error>{error}</Notice>}{notice && <Notice>{notice}</Notice>}
      <section className="settings-grid">
        <Panel title="School & depot" description={depot?.simulated ? "This location belongs to the labelled simulated scenario." : "Required input for route generation."}>
          <form className="settings-form" onSubmit={save}>
            <label>School/depot name<input value={name} onChange={(event) => setName(event.target.value)} required placeholder="School or depot name" /></label>
            <label>Latitude<input value={latitude} onChange={(event) => setLatitude(event.target.value)} type="number" min="-90" max="90" step="any" required /></label>
            <label>Longitude<input value={longitude} onChange={(event) => setLongitude(event.target.value)} type="number" min="-180" max="180" step="any" required /></label>
            <button className="primary-button" type="submit" disabled={saving || loading}>{saving ? "Saving…" : depot ? "Save location" : "Configure location"}</button>
          </form>
          {!loading && <div className="settings-row"><div className="settings-icon"><MapPin /></div><div><strong>Current location</strong><small>{depot ? `${depot.latitude.toFixed(5)}, ${depot.longitude.toFixed(5)}${depot.simulated ? " · simulated" : ""}` : "Not configured"}</small></div></div>}
        </Panel>
        <Panel title="Planning inputs" description="Data used by the current route engine.">
          <div className="settings-row"><div className="settings-icon"><BusIcon /></div><div><strong>Bus capacities</strong><small>Individual capacity limits are enforced by OR-Tools CVRP.</small></div><span className="pill pending">API</span></div>
          <div className="settings-row"><div className="settings-icon"><UsersIcon /></div><div><strong>Student pickup assignments</strong><small>Each student&apos;s stop contributes one to that stop&apos;s demand.</small></div><span className="pill pending">API</span></div>
          <div className="settings-row"><div className="settings-icon"><RouteIcon /></div><div><strong>Distance method</strong><small>Haversine straight-line estimates; not road distances.</small></div><span className="pill pending">API</span></div>
        </Panel>
        <Panel title="Integrations" description="Connected planning services">
          <div className="integration-row"><span>FastAPI backend</span><strong>Configured via NEXT_PUBLIC_API_BASE_URL</strong></div>
          <div className="integration-row"><span>OR-Tools optimiser</span><strong>Backend service</strong></div>
          <div className="integration-row"><span>OpenStreetMap tiles</span><strong>Interactive map</strong></div>
        </Panel>
      </section>
      <div className="module-footer-note"><Link href="/route-planner">Open Route Planner <ArrowRight /></Link></div>
    </>
  );
}
