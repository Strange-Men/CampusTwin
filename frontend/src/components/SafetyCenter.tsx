import { useCanWrite } from "../state/auth";
import { OccupancyChart } from "./OccupancyChart";
import { useState } from "react";
import {
  Alert,
  Button,
  Drawer,
  Empty,
  Input,
  Select,
  Space,
  Table,
  Tag,
  Timeline,
} from "antd";
import { ApiError, loadSnapshot, post, type CampusAlert } from "../api/client";
import { useEscape } from "../hooks/useEscape";
import { useCampus } from "../state/campus";

const statusText = {
  open: "待确认",
  acknowledged: "已确认",
  resolved: "已关闭",
};
const actionText = {
  acknowledge: "确认告警",
  resolve: "关闭告警",
  comment: "处置记录",
};
import { formatTime } from "../time";

export function SafetyCenter() {
  const canWrite = useCanWrite();
  const { snapshot, update, select, focus } = useCampus();
  const [status, setStatus] = useState("active");
  const [objectId, setObjectId] = useState<string>();
  const [alertId, setAlertId] = useState<string>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("演示操作员已复核模拟现场状态");
  const current = snapshot?.alerts.find((a) => a.id === alertId);
  useEscape(Boolean(current), () => setAlertId(undefined));
  const operate = async (path: string, data: object) => {
    setPending(true);
    setError("");
    try {
      await post(path, data);
      update(await loadSnapshot());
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
  const trigger = (mode: string) =>
    operate("/demo/scenarios/D02", { operation_id: crypto.randomUUID(), mode });
  if (!snapshot) return null;
  const rows = snapshot.alerts.filter(
    (a) =>
      (status === "all" ||
        (status === "active"
          ? a.status !== "resolved"
          : a.status === status)) &&
      (!objectId || a.building_id === objectId),
  );
  const show = (a: CampusAlert) => {
    setAlertId(a.id);
    select(a.building_id);
    focus();
    setError("");
  };
  return (
    <section className="business-panel panel" aria-label="安全告警中心">
      <div className="business-heading">
        <div>
          <h2>统一告警与处置</h2>
          <p>人流、水电、设备与模拟火灾共享告警，解除风险后人工关闭</p>
        </div>
        <Space wrap>
          <Button
            type="primary"
            danger
            loading={pending}
            disabled={!canWrite}
            onClick={() => void trigger("trigger")}
          >
            模拟人流超限 D02
          </Button>
          <Button
            disabled={!canWrite || pending}
            onClick={() => void trigger("recover")}
          >
            恢复图书馆人数
          </Button>
        </Space>
      </div>
      {error && <Alert type="error" showIcon title={error} />}
      <Space wrap className="filter-row">
        <Select
          virtual={false}
          aria-label="告警状态筛选"
          value={status}
          onChange={setStatus}
          style={{ width: 140 }}
          options={[
            { value: "active", label: "活动告警" },
            { value: "all", label: "全部状态" },
            ...Object.entries(statusText).map(([value, label]) => ({
              value,
              label,
            })),
          ]}
        />
        <Select
          virtual={false}
          allowClear
          placeholder="全部建筑"
          aria-label="告警建筑筛选"
          value={objectId}
          onChange={setObjectId}
          style={{ width: 170 }}
          options={snapshot.buildings.map((b) => ({
            value: b.id,
            label: b.name,
          }))}
        />
        <span>{rows.length} 条记录 · 风险解除后仍需人工关闭</span>
      </Space>
      <Table<CampusAlert>
        size="small"
        rowKey="id"
        dataSource={rows}
        pagination={{ pageSize: 5, hideOnSinglePage: true }}
        locale={{
          emptyText: (
            <Empty
              description="当前筛选范围内无告警"
              image={Empty.PRESENTED_IMAGE_SIMPLE}
            />
          ),
        }}
        columns={[
          {
            title: "数字对象",
            render: (_, a) => (
              <div>
                <Button type="link" onClick={() => show(a)}>
                  {a.object_name}
                </Button>
                <small className="alert-cause">{a.message}</small>
              </div>
            ),
          },
          {
            title: "级别",
            width: 60,
            render: (_, a) => (
              <Tag
                color={a.severity === "critical" ? "red" : "gold"}
                style={{ whiteSpace: "nowrap" }}
              >
                {a.severity === "critical" ? "严重" : "预警"}
              </Tag>
            ),
          },
          {
            title: "风险条件",
            width: 76,
            dataIndex: "condition_active",
            render: (v: boolean) => (
              <Tag color={v ? "red" : "green"}>{v ? "持续触发" : "已解除"}</Tag>
            ),
          },
          {
            title: "处置状态",
            width: 62,
            dataIndex: "status",
            render: (s: CampusAlert["status"]) => statusText[s],
          },
          {
            title: "操作",
            width: 78,
            render: (_, a) => (
              <Button size="small" onClick={() => show(a)}>
                查看 / 处置
              </Button>
            ),
          },
        ]}
      />
      <div className="panel-heading subheading">
        <h2>人流容量占比</h2>
        <span>当前模拟采样</span>
      </div>
      <OccupancyChart buildings={snapshot.buildings} />
      <Drawer
        title="告警详情与处置"
        open={Boolean(current)}
        onClose={() => setAlertId(undefined)}
        size={500}
      >
        {current && (
          <div data-testid="alert-detail">
            <Space>
              <Tag color={current.severity === "critical" ? "red" : "orange"}>
                {current.severity === "critical" ? "严重" : "预警"}
              </Tag>
              <Tag>{statusText[current.status]}</Tag>
              <Tag color={current.condition_active ? "red" : "green"}>
                {current.condition_active ? "风险持续" : "风险已解除"}
              </Tag>
            </Space>
            <h2>{current.object_name}</h2>
            <code>{current.id}</code>
            <p>{current.message}</p>
            <Alert
              type="info"
              title="处置建议"
              description={current.suggestion}
              showIcon
            />
            <dl>
              <div>
                <dt>数字对象</dt>
                <dd>{current.object_id}</dd>
              </div>
              <div>
                <dt>规则版本</dt>
                <dd>
                  {current.rule_code} / {current.rule_version}
                </dd>
              </div>
              <div>
                <dt>首次触发证据</dt>
                <dd>
                  {current.trigger_event_id ||
                    (current.trigger_sample_id === null
                      ? "无遥测样本"
                      : "#" + current.trigger_sample_id)}
                </dd>
              </div>
              <div>
                <dt>最近判定</dt>
                <dd>{formatTime(current.last_seen_at)}</dd>
              </div>
            </dl>
            <Input.TextArea
              aria-label="处置备注"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
              rows={3}
            />
            <Space className="filter-row" wrap>
              <Button
                type="primary"
                disabled={
                  !canWrite ||
                  pending ||
                  current.status !== "open" ||
                  !note.trim()
                }
                onClick={() =>
                  void operate("/alerts/" + current.id + "/actions", {
                    action: "acknowledge",
                    note,
                  })
                }
              >
                确认告警
              </Button>
              <Button
                disabled={
                  !canWrite ||
                  pending ||
                  current.status !== "acknowledged" ||
                  current.condition_active ||
                  !note.trim()
                }
                onClick={() =>
                  void operate("/alerts/" + current.id + "/actions", {
                    action: "resolve",
                    note,
                  })
                }
              >
                关闭告警
              </Button>
              <Button
                disabled={
                  !canWrite ||
                  pending ||
                  current.status === "resolved" ||
                  !note.trim()
                }
                onClick={() =>
                  void operate("/alerts/" + current.id + "/actions", {
                    action: "comment",
                    note,
                  })
                }
              >
                记录处置
              </Button>
            </Space>
            {current.condition_active && (
              <p>
                风险仍在持续，请先恢复数据或完成处置。风险解除后可关闭已确认告警。
              </p>
            )}
            {error && <Alert type="error" title={error} showIcon />}
            <h3>操作时间线</h3>
            <Timeline
              items={[
                { content: formatTime(current.created_at) + " 规则生成告警" },
                ...current.actions.map((a) => ({
                  content: (
                    <>
                      <strong>{actionText[a.action]}</strong>
                      <p>{a.note}</p>
                      <small>
                        {a.actor} · {formatTime(a.created_at)}
                      </small>
                    </>
                  ),
                })),
              ]}
            />
          </div>
        )}
      </Drawer>
    </section>
  );
}
