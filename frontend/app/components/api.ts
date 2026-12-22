const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type Bus = { bus_id: string; capacity: number };
export type Student = { student_id: string; name: string; pickup_stop_id: string };
export type Stop = {
  stop_id: string;
  name: string;
  latitude: number;
  longitude: number;
  assigned_bus_id?: string | null;
};
export type Depot = {
  school_id: string;
  name: string;
  latitude: number;
  longitude: number;
  simulated: boolean;
};
export type DashboardStats = {
  total_available_buses: number;
  total_students: number;
  total_pickup_stops: number;
  total_estimated_distance_km: number | null;
  assigned_stops: number;
  unassigned_stops: number;
};
export type StopVisit = Stop & { sequence: number; student_count: number };
export type BusRoute = {
  bus_id: string;
  capacity: number;
  assigned_students: number;
  remaining_seats: number;
  capacity_utilisation_percent: number;
  distance_km: number;
  stops: StopVisit[];
  path: { latitude: number; longitude: number }[];
};
export type RoutePlan = {
  route_id: string;
  plan_type: "baseline" | "optimised";
  baseline_route_id: string | null;
  inputs_current: boolean;
  plan_status: "feasible" | "infeasible";
  solver_status: string;
  created_at: string;
  input_fingerprint: string;
  distance_method: "Haversine straight-line estimate";
  total_estimated_distance_km: number;
  bus_routes: BusRoute[];
  unassigned_stops: { stop_id: string; name: string; student_count: number; reason: string }[];
  validation: { valid: boolean; violations: string[] };
  approved: boolean;
  approved_by: string | null;
  approved_at: string | null;
  approval_history: { coordinator_name: string; approved_at: string }[];
};
export type RouteComparisonData = {
  baseline: RoutePlan | null;
  optimised: RoutePlan | null;
  estimated_distance_reduction_km: number | null;
  estimated_distance_reduction_percent: number | null;
};
export type CSVImportResult = {
  total_rows: number;
  inserted_rows: number;
  rejected_rows: number;
  errors: { row: number; student_id: string | null; message: string }[];
};

async function request(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") message = payload.detail;
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new Error(message);
  }
  return response;
}

function jsonBody(body: unknown): RequestInit {
  return {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

async function get<T>(path: string): Promise<T> {
  return request(path).then((response) => response.json() as Promise<T>);
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  return request(path, {
    method: "POST",
    ...(body === undefined ? {} : jsonBody(body)),
  }).then((response) => response.json() as Promise<T>);
}

async function put<T>(path: string, body: unknown): Promise<T> {
  return request(path, {
    method: "PUT",
    ...jsonBody(body),
  }).then((response) => response.json() as Promise<T>);
}

async function remove(path: string): Promise<void> {
  await request(path, { method: "DELETE" });
}

export const api = {
  getDashboardStats: () => get<DashboardStats>("/dashboard/stats"),
  getBuses: () => get<Bus[]>("/buses"),
  createBus: (bus: Bus) => post<Bus>("/buses", bus),
  updateBus: (busId: string, changes: Partial<Bus>) => put<Bus>(`/buses/${encodeURIComponent(busId)}`, changes),
  deleteBus: (busId: string) => remove(`/buses/${encodeURIComponent(busId)}`),
  getStudents: () => get<Student[]>("/students"),
  createStudent: (student: Student) => post<Student>("/students", student),
  updateStudent: (studentId: string, changes: Partial<Student>) => put<Student>(`/students/${encodeURIComponent(studentId)}`, changes),
  deleteStudent: (studentId: string) => remove(`/students/${encodeURIComponent(studentId)}`),
  getStops: () => get<Stop[]>("/stops"),
  createStop: (stop: Stop) => post<Stop>("/stops", stop),
  updateStop: (stopId: string, changes: Partial<Stop>) => put<Stop>(`/stops/${encodeURIComponent(stopId)}`, changes),
  deleteStop: (stopId: string) => remove(`/stops/${encodeURIComponent(stopId)}`),
  getSchool: () => get<Depot>("/school"),
  updateSchool: (depot: Pick<Depot, "name" | "latitude" | "longitude">) => put<Depot>("/school", depot),
  seedScenario: (scenario: "standard" | "capacity_shortage", seed = 9) =>
    post<{ seed: number; scenario: string; simulated: true; buses_seeded: number; students_seeded: number; stops_seeded: number; bus_capacities: number[] }>(
      "/scenarios/seed",
      { seed, scenario },
    ),
  importStudents: async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request("/imports/students", { method: "POST", body })
      .then((response) => response.json() as Promise<CSVImportResult>);
  },
  generateBaseline: () => post<RoutePlan>("/routes/baseline"),
  optimiseRoutes: () => post<RoutePlan>("/routes/optimise"),
  compareRoutes: () => get<RouteComparisonData>("/routes/compare"),
  getRouteHistory: () => get<RoutePlan[]>("/routes/history"),
  approveRoute: (routeId: string, coordinatorName: string) =>
    post<RoutePlan>(`/routes/${encodeURIComponent(routeId)}/approve`, { coordinator_name: coordinatorName }),
  exportRoute: (routeId: string, format: "csv" | "json") =>
    request(`/routes/${encodeURIComponent(routeId)}/export?format=${format}`),
};
