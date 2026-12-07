import { useCanWrite } from "../state/auth";
import { useRef, useState } from "react";
import {
  Alert,
  Button,
  Checkbox,
  Empty,
  InputNumber,
  Select,
  Space,
  Table,
  Tag,
} from "antd";
import { selectBlockedEdges } from "../emergency/blockedEdges";
import {
  ApiError,
  loadSnapshot,
  post,
  type EmergencyBundle,
  type SimulationRun,
} from "../api/client";
import { useCampus } from "../state/campus";
import { formatTime } from "../time";

export function EmergencyCenter({
  onOpenSafety,
}: {
  onOpenSafety: () => void;
}) {
  const canWrite = useCanWrite();
  const { snapshot, runId, selectRun, update, select } = useCampus();
  const resultRef = useRef<HTMLDivElement>(null);
  const [buildingId, setBuildingId] = useState("bld-library");
  const [radius, setRadius] = useState(30);
  const [start, setStart] = useState("nav-grid-1-0");
  const [exit, setExit] = useState("nav-assembly");
  const [blocked, setBlocked] = useState<string[]>([]);
  const [showAll, setShowAll] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  if (!snapshot) return null;
  const run =
    snapshot.simulation_runs.find((r) => r.id === runId) ||
    snapshot.simulation_runs[0];
  const event = snapshot.emergencies.find((e) => e.id === run?.event_id);
  const active = snapshot.emergencies.find(
    (e) => e.status === "active" && e.building_id === buildingId,
  );
  const nodes = snapshot.navigation.nodes;
  const nodeName = (id: string) => nodes.find((n) => n.id === id)?.name || id;
  const blockedSelection = selectBlockedEdges({
    edges: snapshot.navigation.edges,
    nodes,
    buildingId,
    startNodeId: start,
    exitNodeId: exit,
    selectedIds: blocked,
    showAll,
  });
  const act = async (action: "trigger" | "rerun" | "close") => {
    setPending(true);
    setError("");
    setNotice("");
    try {
      const operation_id = crypto.randomUUID();
      if (action === "trigger") {
        const result = await post<EmergencyBundle>("/demo/scenarios/D05", {
          operation_id,
          building_id: buildingId,
          risk_radius: radius,
          start_node_id: start,
          exit_node_id: exit,
          blocked_edge_ids: blocked,
        });
        selectRun(result.run.id);
        select(result.event.building_id);
      } else if (action === "rerun" && active) {
        const result = await post<SimulationRun>(
          "/emergencies/" + active.id + "/runs",
          {
            operation_id,
            start_node_id: start,
            exit_node_id: exit,
            blocked_edge_ids: blocked,
          },
        );
        selectRun(result.id);
        select(active.building_id);
      } else if (action === "close" && active) {
        await post("/emergencies/" + active.id + "/close", { operation_id });
        setNotice(
          "模拟事件已结束。请到安全预警中心确认并关闭火灾告警，推演记录继续保留。",
        );
      }
      update(await loadSnapshot());
      if (action !== "close")
        requestAnimationFrame(() =>
          resultRef.current?.scrollIntoView({ block: "start" }),
        );
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message + "（" + e.requestId + "）"
          : String(e),
      );
    } finally {
      setPending(false);
    }
  };
  return (
    <section className="business-panel panel" aria-label="应急推演中心">
      <div className="business-heading">
        <div>
          <h2>模拟火灾 · 室外路径推演</h2>
          <p>风险区域阻断 → A* 绕行 → 结果留存</p>
        </div>
        <Button onClick={onOpenSafety}>查看统一告警</Button>
      </div>
      <Alert
        type="warning"
        showIcon
        title="规则化场景推演，不代表真实灾害物理仿真；路径不得用作实际消防疏散指引。"
      />
      {error && <Alert type="error" showIcon title={error} />}
      {notice && <Alert type="success" showIcon title={notice} />}
      <div className="emergency-form">
        <label>
          事件建筑
          <Select
            virtual={false}
            aria-label="事件建筑"
            value={buildingId}
            onChange={(value) => {
              setBuildingId(value);
              if (blocked.length) {
                setBlocked([]);
                setNotice("已切换事件建筑，临时阻断通道已清空。");
              }
            }}
            options={snapshot.buildings.map((b) => ({
              value: b.id,
              label: b.name,
            }))}
          />
        </label>
        <label>
          风险半径（示意米）
          <InputNumber
            aria-label="风险半径"
            min={1}
            max={40}
            value={radius}
            onChange={(v) => setRadius(v ?? 30)}
          />
        </label>
        <label>
          导航起点
          <Select
            virtual={false}
            aria-label="导航起点"
            value={start}
            onChange={setStart}
            options={nodes
              .filter(
                (node) =>
                  !node.id.startsWith("ent-") && !node.id.startsWith("road-"),
              )
              .map((n) => ({ value: n.id, label: n.name }))}
          />
        </label>
        <label>
          目标集合点
          <Select
            virtual={false}
            aria-label="目标集合点"
            value={exit}
            onChange={setExit}
            options={nodes
              .filter((n) => n.is_exit)
              .map((n) => ({ value: n.id, label: n.name }))}
          />
        </label>
      </div>
      <Space wrap className="filter-row">
        <Button
          danger
          type="primary"
          loading={pending}
          disabled={!canWrite || pending || !!active}
          onClick={() => void act("trigger")}
        >
          触发模拟火灾 D05
        </Button>
        <Button
          loading={pending}
          disabled={!canWrite || pending || !active}
          onClick={() => void act("rerun")}
        >
          按当前参数重新推演
        </Button>
        <Button
          disabled={!canWrite || pending || !active}
          onClick={() => void act("close")}
        >
          结束所选建筑事件
        </Button>
        <Button
          disabled={pending}
          onClick={() =>
            setBlocked(
              snapshot.navigation.edges
                .filter((e) => e.accessible && e.to_node_id === exit)
                .map((e) => e.id),
            )
          }
        >
          阻断目标全部入口
        </Button>
        <Button disabled={pending} onClick={() => setBlocked([])}>
          清除临时阻断
        </Button>
        <Tag>{active ? "模拟事件进行中" : "所选建筑无活动事件"}</Tag>
      </Space>
      <div className="blocked-select">
        <span>临时阻断通道（有向）</span>
        <div className="blocked-edge-toolbar">
          <span data-testid="blocked-edge-count">
            周边通道 {blockedSelection.peripheralCount} 条 / 全部通道{" "}
            {blockedSelection.allCount} 条
          </span>
          <Checkbox
            checked={showAll}
            onChange={(event) => setShowAll(event.target.checked)}
          >
            显示全部通道
          </Checkbox>
        </div>
        <Select
          mode="multiple"
          showSearch
          optionFilterProp="label"
          aria-label="临时阻断通道"
          value={blocked}
          onChange={setBlocked}
          maxTagCount={2}
          options={blockedSelection.options.map((option) => ({
            value: option.id,
            label: option.label,
          }))}
        />
      </div>
      {!run ? (
        <Empty description="尚无推演记录，请选择事件参数后触发模拟" />
      ) : (
        <div
          ref={resultRef}
          data-testid="emergency-result"
          data-run-id={run.id}
          data-outcome={run.result.outcome}
        >
          <div className="business-heading">
            <h3>
              {event?.building_name} ·{" "}
              {event?.status === "active" ? "活动模拟事件" : "历史事件"}
            </h3>
            <span>{formatTime(run.created_at)} · 模拟时间</span>
          </div>
          <Alert
            type={run.result.outcome === "reachable" ? "success" : "error"}
            showIcon
            title={run.result.message}
          />
          <div className="business-kpis">
            <div>
              <span>路径长度 · 示意距离</span>
              <strong data-testid="route-distance">
                {run.result.distance_m === null
                  ? "不可达"
                  : run.result.distance_m.toFixed(1) + " m"}
              </strong>
            </div>
            <div>
              <span>阻断节点 / 通道</span>
              <strong>
                {run.result.blocked_node_ids.length} /{" "}
                {run.result.blocked_edge_ids.length}
              </strong>
            </div>
            <div>
              <span>算法 / 图版本</span>
              <strong>A* · {run.result.graph_version}</strong>
            </div>
          </div>
          <p data-testid="route-description">
            {run.result.node_ids.length
              ? run.result.node_ids.map(nodeName).join(" → ")
              : "无可用路径；三维场景不绘制旧路线"}
          </p>
          <p className="panel-caption">
            三维画面展示本次结果保存时的风险区域与路径。当前表单修改后需重新推演；动画仅表示路线播放进度。
          </p>
          <div className="emergency-advice">
            <div>
              <h3>规则建议</h3>
              {run.result.recommendations.map((t) => (
                <p key={t}>{t}</p>
              ))}
            </div>
            <div>
              <h3>推演边界</h3>
              {run.result.assumptions.map((t) => (
                <p key={t}>{t}</p>
              ))}
            </div>
          </div>
        </div>
      )}
      <h3>
        推演记录 <small>最近 20 次</small>
      </h3>
      <Table<SimulationRun>
        size="small"
        rowKey="id"
        dataSource={snapshot.simulation_runs}
        pagination={{ pageSize: 5, hideOnSinglePage: true }}
        columns={[
          { title: "模拟时间", render: (_, r) => formatTime(r.created_at) },
          {
            title: "事件建筑",
            render: (_, r) =>
              snapshot.emergencies.find((e) => e.id === r.event_id)
                ?.building_name || r.event_id,
          },
          {
            title: "结果",
            render: (_, r) => (
              <Tag color={r.status === "completed" ? "green" : "red"}>
                {r.status === "completed" ? "可达" : "不可达"}
              </Tag>
            ),
          },
          {
            title: "路径长度",
            render: (_, r) =>
              r.result.distance_m === null
                ? "—"
                : r.result.distance_m.toFixed(1) + " m",
          },
          {
            title: "操作",
            render: (_, r) => (
              <Button
                type="link"
                onClick={() => {
                  selectRun(r.id);
                  select(
                    snapshot.emergencies.find((e) => e.id === r.event_id)
                      ?.building_id || null,
                  );
                }}
              >
                查看推演
              </Button>
            ),
          },
        ]}
      />
    </section>
  );
}
