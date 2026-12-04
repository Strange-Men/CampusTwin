import { apiUrl } from "./base";
import { timedController } from "./timeout";
import { useAuth } from "../state/auth";
import { useActivity } from "../state/activity";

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
  electricity_kwh: number | null;
  water_m3: number | null;
  source: "simulator";
  simulated_at: string;
  energy_start: string;
  energy_end: string;
  sample_revision: number;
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
  trigger_event_id: string | null;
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
  devices: DeviceInfo[];
  navigation: NavigationGraph;
  emergencies: EmergencyEvent[];
  simulation_runs: SimulationRun[];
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
  if (useActivity.getState().suspended)
    throw new ApiError(
      "CONNECTION_SUSPENDED",
      "数据连接已暂停，请先恢复连接",
      "",
    );
  const timed = options.signal ? null : timedController();
  const signal = options.signal || timed!.controller.signal;
  const unsubscribe = timed
    ? useActivity.subscribe((state) => {
        if (state.suspended) timed.controller.abort();
      })
    : () => {};
  try {
    const session = useAuth.getState().session;
    const token =
      session && Date.parse(session.expires_at) > Date.now()
        ? session.token
        : null;
    const url = apiUrl(path);
    let response: Response;
    try {
      response = await fetch(url, {
        ...options,
        signal,
        headers: {
          Accept: "application/json",
          ...((options.method === "POST" || path === "/auth/session") && token
            ? { Authorization: "Bearer " + token }
            : {}),
          ...options.headers,
        },
      });
    } catch (error) {
      if (
        signal.reason instanceof DOMException &&
        signal.reason.name === "TimeoutError"
      )
        throw new ApiError("REQUEST_TIMEOUT", signal.reason.message, "");
      if (error instanceof Error && error.name === "AbortError") throw error;
      throw new ApiError(
        "NETWORK_UNAVAILABLE",
        "无法连接数据服务，请检查 API 是否运行",
        "",
      );
    }
    const body = await response.json().catch((error: unknown) => {
      if (
        signal.reason instanceof DOMException &&
        signal.reason.name === "TimeoutError"
      )
        throw new ApiError("REQUEST_TIMEOUT", signal.reason.message, "");
      if (error instanceof Error && error.name === "AbortError") throw error;
      throw new ApiError(
        "INVALID_RESPONSE",
        "数据服务响应不可用，请稍后重试",
        "",
      );
    });
    if (!response.ok) {
      if (response.status === 401) useAuth.getState().setSession(null);
      throw new ApiError(
        body.error?.code || "HTTP_ERROR",
        body.error?.message || "请求失败",
        body.request_id || "",
      );
    }
    return (body as Envelope<T>).data;
  } finally {
    timed?.finish();
    unsubscribe();
  }
}

export async function post<T>(path: string, data: unknown): Promise<T> {
  const reset =
    path === "/simulator/actions" &&
    typeof data === "object" &&
    data !== null &&
    "action" in data &&
    data.action === "reset";
  return request<T>(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(reset ? { "X-Campus-Confirm": "reset" } : {}),
    },
    body: JSON.stringify(data),
  });
}

export function loadSnapshot(signal?: AbortSignal): Promise<Snapshot> {
  return get<Snapshot>("/snapshot", signal);
}

export interface TelemetrySample {
  id: number;
  object_id: string;
  source: string;
  metric: string;
  value: number;
  unit: string;
  timestamp: string;
  quality: "good" | "suspect" | "bad";
}
export interface DeviceInfo {
  id: string;
  building_id: string;
  building_name: string;
  name: string;
  kind: string;
  status: "normal" | "fault" | "offline" | "maintenance";
  metric: string;
  value: number | null;
  unit: string;
  timestamp: string | null;
  quality: "good" | null;
  source: string;
  suggestion: string;
  rule_version: string;
  threshold: number;
}
export interface DeviceDetail {
  device: DeviceInfo;
  samples: TelemetrySample[];
}
export interface EnergyPoint {
  timestamp: string;
  electricity_kwh: number | null;
  water_m3: number | null;
  electricity_baseline_kwh: number | null;
  water_baseline_m3: number | null;
  electricity_samples: number;
  water_samples: number;
  expected_buildings: number;
}
export interface EnergyComparison {
  building_id: string;
  building_name: string;
  electricity_kwh: number | null;
  water_m3: number | null;
  electricity_samples: number;
  water_samples: number;
  expected_intervals: number;
}
export interface EnergyAnomaly {
  id: number;
  building_id: string;
  building_name: string;
  kind: "electricity" | "water";
  value: number;
  baseline_value: number;
  ratio: number | null;
  unit: string;
  timestamp: string;
  telemetry_id: number;
  suggestion: string;
}
export interface EnergyData {
  source: "simulator";
  interval: "hour";
  start: string;
  end: string;
  building_id: string | null;
  electricity_kwh: number | null;
  water_m3: number | null;
  electricity_samples: number;
  water_samples: number;
  expected_samples: number;
  points: EnergyPoint[];
  comparison: EnergyComparison[];
  anomalies: EnergyAnomaly[];
  suggestions: string[];
  baseline_method: string;
}

export interface NavigationNode {
  id: string;
  campus_id: string;
  building_id: string | null;
  name: string;
  x: number;
  z: number;
  is_exit: boolean;
}
export interface NavigationEdge {
  id: string;
  from_node_id: string;
  to_node_id: string;
  distance: number;
  accessible: boolean;
}
export interface NavigationGraph {
  nodes: NavigationNode[];
  edges: NavigationEdge[];
  version: string;
  unit: "m";
  source: "simulator";
}
export interface RiskCircle {
  event_id: string;
  building_id: string;
  x: number;
  z: number;
  radius: number;
}
export interface RoutePoint {
  node_id: string;
  x: number;
  z: number;
}
export interface RouteResult {
  start_node_id: string;
  exit_node_id: string;
  requested_blocked_edge_ids: string[];
  outcome: "reachable" | "unreachable";
  reason: string;
  message: string;
  distance_m: number | null;
  node_ids: string[];
  points: RoutePoint[];
  blocked_node_ids: string[];
  blocked_edge_ids: string[];
  visited_nodes: number;
  hazards: RiskCircle[];
  recommendations: string[];
  assumptions: string[];
  algorithm: string;
  graph_version: string;
}
export interface EmergencyEvent {
  id: string;
  building_id: string;
  building_name: string;
  x: number;
  z: number;
  kind: "fire";
  status: "active" | "closed";
  risk_radius: number;
  created_at: string;
  closed_at: string | null;
  alert_id: string | null;
  source: "simulator";
}
export interface SimulationRun {
  id: string;
  event_id: string;
  seed: number;
  status: "completed" | "failed";
  created_at: string;
  result: RouteResult;
}
export interface EmergencyBundle {
  event: EmergencyEvent;
  run: SimulationRun;
  alert_ids: string[];
}

export interface GuideStop {
  order: number;
  building: Building;
  node_id: string;
}
export interface GuideLeg {
  from_node_id: string;
  target_node_id: string;
  outcome: "reachable" | "unreachable";
  reason: string;
  distance_m: number | null;
  points: RoutePoint[];
}
export interface GuidePlan {
  source: "simulator";
  simulated_at: string;
  stops: GuideStop[];
  legs: GuideLeg[];
  distance_m: number | null;
  blocked_legs: number;
  assumptions: string[];
}
