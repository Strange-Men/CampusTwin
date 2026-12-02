export interface Building {
  id: string;
  campus_id: string;
  name: string;
  category: string;
  description: string;
  floors: number;
  capacity: number;
  x: number;
  z: number;
  width: number;
  depth: number;
  height: number;
  occupancy: number;
  status: "normal" | "warning" | "critical" | "offline";
  updated_at: string;
}

export interface Overview {
  campus_name: string;
  building_count: number;
  device_count: number;
  occupancy: number;
  open_alerts: number;
  electricity_kwh: number;
  water_m3: number;
  source: "simulator";
  simulated_at: string;
}

export interface AlertAction {
  id: number;
  action: "acknowledge" | "resolve" | "comment";
  note: string;
  actor: string;
  created_at: string;
}
export interface CampusAlert {
  id: string;
  object_id: string;
  object_name: string;
  building_id: string;
  rule_code: string;
  rule_version: string;
  severity: "warning" | "critical";
  status: "open" | "acknowledged" | "resolved";
  condition_active: boolean;
  message: string;
  suggestion: string;
  trigger_sample_id: number | null;
  created_at: string;
  last_seen_at: string;
  resolved_at: string | null;
  actions: AlertAction[];
}
export interface Simulator {
  seed: number;
  clock: string;
  paused: boolean;
  step_index: number;
  source: "simulator";
}
export interface DemoResult {
  operation_id: string;
  operation: string;
  simulator: Simulator;
  sample_ids: number[];
  alert_ids: string[];
}
export interface Snapshot {
  buildings: Building[];
  overview: Overview;
  alerts: CampusAlert[];
  simulator: Simulator;
}
export interface Envelope<T> {
  data: T;
  request_id: string;
}

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public requestId: string,
  ) {
    super(message);
  }
}

export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { signal });
}

async function request<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    ...options,
    headers: { Accept: "application/json", ...options.headers },
  });
  const body = await response.json();
  if (!response.ok)
    throw new ApiError(
      body.error?.code || "HTTP_ERROR",
      body.error?.message || "请求失败",
      body.request_id || "",
    );
  return (body as Envelope<T>).data;
}

export async function post<T>(path: string, data: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function loadSnapshot(signal?: AbortSignal): Promise<Snapshot> {
  return get<Snapshot>("/snapshot", signal);
}
