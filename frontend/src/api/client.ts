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

export interface Snapshot {
  buildings: Building[];
  overview: Overview;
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
  const response = await fetch(`/api/v1${path}`, {
    signal,
    headers: { Accept: "application/json" },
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

export async function loadSnapshot(signal?: AbortSignal): Promise<Snapshot> {
  const [buildings, overview] = await Promise.all([
    get<Building[]>("/buildings", signal),
    get<Overview>("/overview", signal),
  ]);
  return { buildings, overview };
}
