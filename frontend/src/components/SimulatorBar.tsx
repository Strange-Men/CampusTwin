import { useCanWrite } from "../state/auth";
import { useState } from "react";
import { Alert, Button, Popconfirm, Space, Tag } from "antd";
import { ApiError, loadSnapshot, post, type DemoResult } from "../api/client";
import { useCampus } from "../state/campus";

export function SimulatorBar() {
  const canWrite = useCanWrite();
  const { snapshot, update } = useCampus();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const control = async (action: string) => {
    setPending(true);
    setError("");
    try {
      const result = await post<DemoResult>("/simulator/actions", {
        action,
        operation_id: crypto.randomUUID(),
      });
      update(await loadSnapshot());
      if (action === "reset") useCampus.getState().setView("overview");
      setNotice(
        action === "reset"
          ? "模拟数据已重置"
          : "模拟时间 " +
              new Date(result.simulator.clock).toLocaleTimeString("zh-CN", {
                timeZone: "Asia/Shanghai",
                hour12: false,
              }),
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
  if (!snapshot) return null;
  return (
    <div className="simulation-controls">
      <Space wrap>
        <strong>模拟数据引擎</strong>
        <Tag color={snapshot.simulator.paused ? "default" : "cyan"}>
          {snapshot.simulator.paused ? "已暂停" : "运行中 · 3秒/步"}
        </Tag>
        <span>
          Seed {snapshot.simulator.seed} · 第 {snapshot.simulator.step_index} 步
        </span>
        <Button
          size="small"
          loading={pending}
          disabled={!canWrite}
          onClick={() => void control("step")}
        >
          步进 +1分钟
        </Button>
        <Button
          size="small"
          disabled={!canWrite || pending}
          onClick={() =>
            void control(snapshot.simulator.paused ? "resume" : "pause")
          }
        >
          {snapshot.simulator.paused ? "开始模拟" : "暂停模拟"}
        </Button>
        <Popconfirm
          disabled={!canWrite}
          title="重置所有模拟业务数据？"
          description="告警、处置和推演记录将恢复为初始状态。"
          onConfirm={() => control("reset")}
          okText="重置"
          cancelText="取消"
        >
          <Button size="small" disabled={!canWrite || pending}>
            重置演示
          </Button>
        </Popconfirm>
        <span className="write-access-note">
          {canWrite
            ? "管理员操作将影响共享模拟数据"
            : "访客只读 · 共享模拟数据，写操作需管理员登录"}
        </span>
        <span role="status">{notice}</span>
      </Space>
      {error && <Alert type="error" title={error} showIcon />}
    </div>
  );
}
