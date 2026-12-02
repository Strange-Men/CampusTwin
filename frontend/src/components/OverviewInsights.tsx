import { Alert, Button, Empty, Tag } from "antd";
import { type EnergyData } from "../api/client";
import { useCampus } from "../state/campus";
import { useResource } from "../hooks/useResource";
import { OccupancyChart } from "./OccupancyChart";
import { BusinessChart } from "./BusinessChart";
import { formatTime } from "../time";

export function OverviewInsights({ onSafety }: { onSafety: () => void }) {
  const snapshot = useCampus((s) => s.snapshot);
  const { data, error } = useResource<EnergyData>(
    "/energy",
    snapshot
      ? snapshot.overview.simulated_at + "-" + snapshot.overview.sample_revision
      : "",
  );
  if (!snapshot) return null;
  const active = snapshot.alerts.filter((a) => a.status !== "resolved");
  return (
    <section className="overview-insights" aria-label="校园运行分析">
      <div className="panel-heading">
        <h2>运行健康态势</h2>
        <span>LIVE OPERATIONS</span>
      </div>
      <div className="health-summary">
        {[
          [
            "当前正常",
            snapshot.buildings.filter((b) => b.status === "normal").length,
            "#4fd6b4",
          ],
          [
            "风险建筑",
            snapshot.buildings.filter((b) =>
              ["critical", "warning"].includes(b.status),
            ).length,
            "#ffbd62",
          ],
          [
            "故障设备",
            snapshot.devices.filter((d) => d.status === "fault").length,
            "#ff617b",
          ],
        ].map(([label, value, color]) => (
          <div key={label}>
            <i style={{ background: color as string }} />
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="panel-heading subheading">
        <h2>空间使用率</h2>
        <span>人数 / 设计容量</span>
      </div>
      <OccupancyChart buildings={snapshot.buildings} />
      <div className="panel-heading subheading">
        <h2>校园用电趋势</h2>
        <span>最近24小时 · kWh</span>
      </div>
      {error && <Alert type="error" title={error} />}
      {data && (
        <BusinessChart
          label="总览校园小时用电趋势"
          option={{
            grid: { left: 42, right: 12, top: 20, bottom: 30 },
            tooltip: { trigger: "axis" },
            xAxis: {
              type: "category",
              data: data.points.map((p) =>
                new Date(p.timestamp).toLocaleTimeString("zh-CN", {
                  timeZone: "Asia/Shanghai",
                  hour: "2-digit",
                  minute: "2-digit",
                  hour12: false,
                }),
              ),
              axisLabel: { color: "#809db3", fontSize: 10, interval: 5 },
              axisLine: { lineStyle: { color: "#294657" } },
            },
            yAxis: {
              type: "value",
              axisLabel: { color: "#809db3", fontSize: 10 },
              splitLine: { lineStyle: { color: "#203848" } },
            },
            series: [
              {
                type: "line",
                data: data.points.map((p) => p.electricity_kwh),
                smooth: true,
                showSymbol: false,
                lineStyle: { color: "#63cfe0", width: 2 },
                areaStyle: { color: "#43b9d333" },
              },
            ],
          }}
        />
      )}
      <div className="panel-heading subheading">
        <h2>待处置告警</h2>
        <Button type="link" size="small" onClick={onSafety}>
          查看全部 →
        </Button>
      </div>
      {!active.length ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="暂无待处置告警"
        />
      ) : (
        <div className="alert-feed">
          {active.slice(0, 4).map((a) => (
            <button key={a.id} onClick={onSafety}>
              <Tag color={a.severity === "critical" ? "red" : "gold"}>
                {a.severity === "critical" ? "严重" : "预警"}
              </Tag>
              <div>
                <strong>{a.object_name}</strong>
                <p>{a.message}</p>
                <small>{formatTime(a.last_seen_at)}</small>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
