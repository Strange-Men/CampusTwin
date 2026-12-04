import { useCanWrite } from "../state/auth";
import { useState } from "react";
import { Alert, Button, Empty, Select, Space, Spin, Table, Tag } from "antd";
import {
  ApiError,
  loadSnapshot,
  post,
  type EnergyAnomaly,
  type EnergyComparison,
  type EnergyData,
} from "../api/client";
import { useCampus } from "../state/campus";
import { useResource } from "../hooks/useResource";
import { formatTime } from "../time";
import { BusinessChart } from "./BusinessChart";

const display = (value: number | null) =>
  value === null
    ? "—"
    : value.toLocaleString("zh-CN", { maximumFractionDigits: 2 });

export function EnergyCenter() {
  const canWrite = useCanWrite();
  const { snapshot, selectedId, select, focus, update } = useCampus();
  const [hours, setHours] = useState(24);
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState("");
  const end = snapshot ? new Date(snapshot.overview.simulated_at) : null;
  end?.setUTCMinutes(0, 0, 0);
  const params = end
    ? new URLSearchParams({
        start: new Date(end.getTime() - hours * 3600000).toISOString(),
        end: end.toISOString(),
        ...(selectedId ? { building_id: selectedId } : {}),
      })
    : null;
  const { data, error, loading } = useResource<EnergyData>(
    params ? "/energy?" + params.toString() : null,
    snapshot
      ? snapshot.overview.simulated_at + "-" + snapshot.overview.sample_revision
      : "",
  );
  const scenario = async (mode: string) => {
    setPending(true);
    setActionError("");
    try {
      await post("/demo/scenarios/D03", {
        operation_id: crypto.randomUUID(),
        mode,
      });
      update(await loadSnapshot());
      select("bld-library");
      focus();
    } catch (e) {
      setActionError(
        e instanceof ApiError
          ? e.message + "（" + e.requestId + "）"
          : String(e),
      );
    } finally {
      setPending(false);
    }
  };
  if (!snapshot) return null;
  const choose = (id: string | null) => {
    select(id);
    if (id) focus();
  };
  return (
    <section className="business-panel panel" aria-label="能耗管理中心">
      <div className="business-heading">
        <div>
          <h2>水电能耗分析</h2>
          <p>小时用量 · 基线阈值 &gt; 1.5 倍 · 模拟数据</p>
        </div>
        <Space wrap>
          <Button
            type="primary"
            loading={pending}
            disabled={!canWrite}
            onClick={() => void scenario("trigger")}
          >
            模拟能耗异常 D03
          </Button>
          <Button
            disabled={!canWrite || pending}
            onClick={() => void scenario("recover")}
          >
            恢复图书馆能耗
          </Button>
        </Space>
      </div>
      <Space wrap className="filter-row">
        <Select
          virtual={false}
          aria-label="能耗建筑筛选"
          value={selectedId || "all"}
          onChange={(v) => choose(v === "all" ? null : v)}
          style={{ width: 180 }}
          options={[
            { value: "all", label: "全校建筑" },
            ...snapshot.buildings.map((b) => ({ value: b.id, label: b.name })),
          ]}
        />
        <Select
          virtual={false}
          aria-label="能耗时间范围"
          value={hours}
          onChange={setHours}
          style={{ width: 150 }}
          options={[6, 12, 24].map((h) => ({
            value: h,
            label: "最近 " + h + " 小时",
          }))}
        />
        {data && (
          <span>
            {formatTime(data.start)} — {formatTime(data.end)}（区间结束时间）
          </span>
        )}
      </Space>
      {(error || actionError) && (
        <Alert type="error" showIcon title={error || actionError} />
      )}
      {loading && (
        <div className="business-loading">
          <Spin />
          <span>正在读取小时用量…</span>
        </div>
      )}
      {data && (
        <div
          data-testid="energy-results"
          data-building-id={data.building_id || "all"}
        >
          <div className="metric-cards">
            <div>
              <span>已采集电量</span>
              <strong data-testid="energy-electricity">
                {display(data.electricity_kwh)} <small>kWh</small>
              </strong>
              <small>
                有效小时 {data.electricity_samples}/{data.expected_samples}
              </small>
            </div>
            <div>
              <span>已采集用水量</span>
              <strong>
                {display(data.water_m3)} <small>m³</small>
              </strong>
              <small>
                有效小时 {data.water_samples}/{data.expected_samples}
              </small>
            </div>
            <div>
              <span>异常小时区间</span>
              <strong data-testid="energy-anomaly-count">
                {data.anomalies.length}
              </strong>
              <small>水电分别判定，保留异常历史</small>
            </div>
            <div>
              <span>数据覆盖</span>
              <Tag
                color={
                  data.electricity_samples === data.expected_samples &&
                  data.water_samples === data.expected_samples
                    ? "green"
                    : "orange"
                }
              >
                {data.electricity_samples === data.expected_samples &&
                data.water_samples === data.expected_samples
                  ? "完整"
                  : "存在缺失"}
              </Tag>
              <small>缺失显示为空，真实0保留</small>
            </div>
          </div>
          <div className="energy-grid">
            <div>
              <h3>水电小时趋势与参考基线</h3>
              {data.electricity_samples + data.water_samples === 0 ? (
                <Empty description="所选时段无有效能耗记录" />
              ) : (
                <BusinessChart
                  label="水电小时用量趋势：电量kWh，用水m³"
                  option={{
                    color: ["#69cfff", "#4fd6b4", "#8193ac", "#759e94"],
                    tooltip: { trigger: "axis" },
                    legend: { textStyle: { color: "#a8bacb" }, top: 4 },
                    grid: { left: 58, right: 58, top: 50, bottom: 42 },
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
                      axisLabel: { color: "#91a8bf" },
                    },
                    yAxis: [
                      {
                        type: "value",
                        name: "kWh",
                        axisLabel: { color: "#69cfff" },
                        splitLine: { lineStyle: { color: "#24364b" } },
                      },
                      {
                        type: "value",
                        name: "m³",
                        axisLabel: { color: "#4fd6b4" },
                        splitLine: { show: false },
                      },
                    ],
                    series: [
                      {
                        type: "line",
                        name: "用电 kWh",
                        data: data.points.map((p) => p.electricity_kwh),
                        showSymbol: true,
                        connectNulls: false,
                      },
                      {
                        type: "line",
                        name: "用水 m³",
                        yAxisIndex: 1,
                        data: data.points.map((p) => p.water_m3),
                        connectNulls: false,
                      },
                      {
                        type: "line",
                        name: "电量基线",
                        data: data.points.map(
                          (p) => p.electricity_baseline_kwh,
                        ),
                        symbol: "none",
                        lineStyle: { type: "dashed" },
                      },
                      {
                        type: "line",
                        name: "水量基线",
                        yAxisIndex: 1,
                        data: data.points.map((p) => p.water_baseline_m3),
                        symbol: "none",
                        lineStyle: { type: "dashed" },
                      },
                    ],
                  }}
                />
              )}
              <p className="panel-caption">{data.baseline_method}</p>
            </div>
            <div>
              <h3>同期建筑对比</h3>
              <Table<EnergyComparison>
                size="small"
                rowKey="building_id"
                pagination={false}
                dataSource={data.comparison}
                rowClassName={(r) =>
                  r.building_id === selectedId ? "selected-row" : ""
                }
                columns={[
                  {
                    title: "建筑",
                    dataIndex: "building_name",
                    render: (name, r) => (
                      <Button type="link" onClick={() => choose(r.building_id)}>
                        {name}
                      </Button>
                    ),
                  },
                  {
                    title: "电量 kWh",
                    dataIndex: "electricity_kwh",
                    render: display,
                  },
                  { title: "水量 m³", dataIndex: "water_m3", render: display },
                  {
                    title: "有效电/水小时",
                    render: (_, r) =>
                      r.electricity_samples +
                      "/" +
                      r.water_samples +
                      "（应有" +
                      r.expected_intervals +
                      "）",
                  },
                ]}
              />
            </div>
          </div>
          <h3>异常记录与节能建议</h3>
          <Table<EnergyAnomaly>
            rowKey="id"
            size="small"
            pagination={{ pageSize: 5, hideOnSinglePage: true }}
            dataSource={[...data.anomalies].reverse()}
            locale={{ emptyText: "所选有效区间无已识别异常" }}
            columns={[
              { title: "建筑", dataIndex: "building_name" },
              {
                title: "区间结束 · 北京",
                dataIndex: "timestamp",
                render: formatTime,
              },
              {
                title: "类别",
                dataIndex: "kind",
                render: (k) => (k === "electricity" ? "用电" : "用水"),
              },
              {
                title: "实际 / 基线",
                render: (_, a) =>
                  display(a.value) +
                  " / " +
                  display(a.baseline_value) +
                  " " +
                  a.unit,
              },
              {
                title: "基线倍数",
                dataIndex: "ratio",
                render: (r: number | null) =>
                  r === null ? "基线为0" : r.toFixed(2) + " 倍",
              },
              {
                title: "统一样本",
                dataIndex: "telemetry_id",
                render: (id) => "#" + id,
              },
            ]}
          />
          <ul className="recommendations">
            {data.suggestions.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
