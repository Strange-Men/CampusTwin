import { useState } from "react";
import {
  Alert,
  Button,
  Drawer,
  Empty,
  Select,
  Space,
  Spin,
  Table,
  Tag,
} from "antd";
import {
  ApiError,
  loadSnapshot,
  post,
  type DeviceDetail,
  type DeviceInfo,
  type TelemetrySample,
} from "../api/client";
import { useCampus } from "../state/campus";
import { useResource } from "../hooks/useResource";
import { useEscape } from "../hooks/useEscape";
import { formatTime } from "../time";
import { BusinessChart } from "./BusinessChart";

const statusText = {
  normal: "正常",
  fault: "故障",
  offline: "离线",
  maintenance: "维护中",
};
const qualityText = { good: "有效", bad: "无效", suspect: "存疑" };

export function DeviceCenter({ onOpenSafety }: { onOpenSafety: () => void }) {
  const { snapshot, selectedId, select, focus, update } = useCampus();
  const [status, setStatus] = useState("all");
  const [deviceId, setDeviceId] = useState<string>();
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState("");
  const { data, error, loading } = useResource<DeviceDetail>(
    deviceId ? "/devices/" + deviceId : null,
    snapshot
      ? snapshot.overview.simulated_at + "-" + snapshot.overview.sample_revision
      : "",
  );
  useEscape(Boolean(deviceId), () => setDeviceId(undefined));
  const scenario = async (mode: string) => {
    setPending(true);
    setActionError("");
    try {
      await post("/demo/scenarios/D04", {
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
  const rows = snapshot.devices.filter(
    (d) =>
      (!selectedId || d.building_id === selectedId) &&
      (status === "all" || d.status === status),
  );
  const show = (d: DeviceInfo) => {
    setDeviceId(d.id);
    select(d.building_id);
    focus();
  };
  const history =
    data?.samples
      .filter((s) => s.quality === "good")
      .sort((a, b) => a.timestamp.localeCompare(b.timestamp)) || [];
  return (
    <section className="business-panel panel" aria-label="设备运维中心">
      <div className="business-heading">
        <div>
          <h2>设备台账与运行监测</h2>
          <p>使用后端规则阈值识别故障 · 当前状态来自最新有效采样</p>
        </div>
        <Space wrap>
          <Button
            type="primary"
            danger
            loading={pending}
            onClick={() => void scenario("trigger")}
          >
            模拟设备故障 D04
          </Button>
          <Button disabled={pending} onClick={() => void scenario("recover")}>
            恢复图书馆设备
          </Button>
        </Space>
      </div>
      {actionError && <Alert type="error" showIcon title={actionError} />}
      <Space wrap className="filter-row">
        <Select
          virtual={false}
          aria-label="设备建筑筛选"
          value={selectedId || "all"}
          onChange={(v) => select(v === "all" ? null : v)}
          style={{ width: 170 }}
          options={[
            { value: "all", label: "全校建筑" },
            ...snapshot.buildings.map((b) => ({ value: b.id, label: b.name })),
          ]}
        />
        <Select
          virtual={false}
          aria-label="设备状态筛选"
          value={status}
          onChange={setStatus}
          style={{ width: 140 }}
          options={[
            { value: "all", label: "全部状态" },
            ...Object.entries(statusText).map(([value, label]) => ({
              value,
              label,
            })),
          ]}
        />
        <span>{rows.length} 台监测设备 · 来源：模拟数据</span>
      </Space>
      <Table<DeviceInfo>
        size="small"
        rowKey="id"
        dataSource={rows}
        pagination={{ pageSize: 6, hideOnSinglePage: true }}
        locale={{
          emptyText: (
            <Empty
              description="筛选范围内无设备"
              image={Empty.PRESENTED_IMAGE_SIMPLE}
            />
          ),
        }}
        columns={[
          {
            title: "设备名称 / ID",
            render: (_, d) => (
              <div>
                <Button type="link" onClick={() => show(d)}>
                  {d.name}
                </Button>
                <small className="object-id">{d.id}</small>
              </div>
            ),
          },
          { title: "所属建筑", dataIndex: "building_name" },
          {
            title: "类型",
            dataIndex: "kind",
            render: (k) => (k === "temperature" ? "温度监测" : "配电功率"),
          },
          {
            title: "运行状态",
            dataIndex: "status",
            render: (s: DeviceInfo["status"]) => (
              <Tag
                color={
                  s === "fault" ? "red" : s === "normal" ? "green" : "default"
                }
              >
                {statusText[s]}
              </Tag>
            ),
          },
          {
            title: "当前有效值",
            render: (_, d) => (
              <strong>
                {d.value === null ? "—" : d.value.toFixed(2)} {d.unit}
              </strong>
            ),
          },
          {
            title: "采样时间 · 北京",
            dataIndex: "timestamp",
            render: (t) => (t ? formatTime(t) : "尚无有效采样"),
          },
          {
            title: "未关闭告警",
            render: (_, d) =>
              snapshot.alerts.filter(
                (a) => a.object_id === d.id && a.status !== "resolved",
              ).length,
          },
          {
            title: "操作",
            render: (_, d) => (
              <Button size="small" onClick={() => show(d)}>
                设备详情
              </Button>
            ),
          },
        ]}
      />
      <Drawer
        title="设备数字档案"
        open={Boolean(deviceId)}
        onClose={() => setDeviceId(undefined)}
        size={620}
      >
        {loading && <Spin />}
        {error && <Alert type="error" showIcon title={error} />}
        {data && (
          <div data-testid="device-detail" data-object-id={data.device.id}>
            <Tag color={data.device.status === "fault" ? "red" : "green"}>
              {statusText[data.device.status]}
            </Tag>
            <Tag>{data.device.building_name}</Tag>
            <h2>{data.device.name}</h2>
            <code>{data.device.id}</code>
            <div className="metric-cards device-metric">
              <div>
                <span>
                  {data.device.kind === "temperature" ? "温度" : "瞬时功率"}
                </span>
                <strong>
                  {data.device.value ?? "—"} <small>{data.device.unit}</small>
                </strong>
                <small>
                  {data.device.timestamp
                    ? formatTime(data.device.timestamp)
                    : "无有效采样"}
                </small>
              </div>
            </div>
            <Alert
              showIcon
              type={data.device.status === "fault" ? "warning" : "info"}
              title={"维护建议 · " + data.device.rule_version}
              description={data.device.suggestion}
            />
            <p>
              当前值来自最新 good
              采样；存疑、无效或更早记录仅存档，不覆盖当前设备状态。
            </p>
            <Button
              onClick={() => {
                setDeviceId(undefined);
                onOpenSafety();
              }}
            >
              前往安全预警处置关联告警
            </Button>
            <h3>历史运行曲线 · {data.device.unit}</h3>
            {history.length ? (
              <BusinessChart
                label={
                  data.device.name + "有效历史曲线，单位" + data.device.unit
                }
                option={{
                  color: ["#69cfff"],
                  tooltip: { trigger: "axis" },
                  grid: { left: 48, right: 20, top: 20, bottom: 40 },
                  xAxis: {
                    type: "category",
                    data: history.map((s) =>
                      new Date(s.timestamp).toLocaleTimeString("zh-CN", {
                        timeZone: "Asia/Shanghai",
                        hour12: false,
                      }),
                    ),
                    axisLabel: { color: "#91a8bf" },
                  },
                  yAxis: {
                    type: "value",
                    name: data.device.unit,
                    axisLabel: { color: "#91a8bf" },
                    splitLine: { lineStyle: { color: "#24364b" } },
                  },
                  series: [
                    {
                      type: "line",
                      name: data.device.unit,
                      data: history.map((s) => s.value),
                      connectNulls: false,
                      markLine: {
                        silent: true,
                        data: [
                          {
                            yAxis: data.device.threshold,
                          },
                        ],
                        lineStyle: { color: "#ff617b" },
                        label: {
                          formatter:
                            "阈值 " +
                            data.device.threshold +
                            " " +
                            data.device.unit,
                          position: "insideEndTop",
                          color: "#ff617b",
                        },
                        symbol: "none",
                      },
                    },
                  ],
                }}
              />
            ) : (
              <Empty description="暂无有效历史采样" />
            )}
            <h3>最近 48 条采样记录</h3>
            <Table<TelemetrySample>
              size="small"
              rowKey="id"
              dataSource={data.samples}
              pagination={{ pageSize: 6, hideOnSinglePage: true }}
              columns={[
                {
                  title: "时间 · 北京",
                  dataIndex: "timestamp",
                  render: formatTime,
                },
                { title: "数值", render: (_, s) => s.value + " " + s.unit },
                {
                  title: "质量",
                  dataIndex: "quality",
                  render: (q: TelemetrySample["quality"]) => (
                    <Tag
                      color={
                        q === "good" ? "green" : q === "bad" ? "red" : "orange"
                      }
                    >
                      {qualityText[q]}
                    </Tag>
                  ),
                },
                { title: "样本", dataIndex: "id", render: (id) => "#" + id },
              ]}
            />
          </div>
        )}
      </Drawer>
    </section>
  );
}
