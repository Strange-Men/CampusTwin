import { lazy, Suspense, useEffect, useState } from "react";
import { Alert, Button, ConfigProvider, Spin, Tag, theme } from "antd";
import zhCN from "antd/locale/zh_CN";
import { type GuidePlan } from "./api/client";
import { AdminAccess } from "./components/AdminAccess";
import { SimulatorBar } from "./components/SimulatorBar";
import { ObjectPanel } from "./components/ObjectPanel";
import { CampusHelp, ReplicaNotesButton } from "./components/ReplicaNotes";
import { ScenePanel } from "./components/ScenePanel";
import { routes } from "./design";
import { useCampus } from "./state/campus";
import { useSnapshot } from "./hooks/useSnapshot";
import { useResource } from "./hooks/useResource";
import { formatTime } from "./time";
import "./styles.css";
const SafetyCenter = lazy(() =>
  import("./components/SafetyCenter").then((m) => ({
    default: m.SafetyCenter,
  })),
);
const EnergyCenter = lazy(() =>
  import("./components/EnergyCenter").then((m) => ({
    default: m.EnergyCenter,
  })),
);
const DeviceCenter = lazy(() =>
  import("./components/DeviceCenter").then((m) => ({
    default: m.DeviceCenter,
  })),
);
const EmergencyCenter = lazy(() =>
  import("./components/EmergencyCenter").then((m) => ({
    default: m.EmergencyCenter,
  })),
);
const GuideCenter = lazy(() =>
  import("./components/GuideCenter").then((m) => ({ default: m.GuideCenter })),
);
const OverviewInsights = lazy(() =>
  import("./components/OverviewInsights").then((m) => ({
    default: m.OverviewInsights,
  })),
);
const subtitles: Record<string, string> = {
  "/overview": "感知校园运行，连接每一处空间",
  "/safety": "识别风险，处置告警，形成安全闭环",
  "/energy": "追踪水电用量，发现异常与节能机会",
  "/devices": "设备状态可视，故障记录可追溯",
  "/emergency": "规则风险区域与室外路径模拟",
  "/guide": "探索校园空间，开启六站虚拟漫游",
};

export default function App() {
  const { snapshot, tour, setView } = useCampus();
  const [path, setPath] = useState(
    location.pathname === "/" ? "/overview" : location.pathname,
  );
  const { error, connection, suspended, retry } = useSnapshot();
  const guide = useResource<GuidePlan>(
    path === "/guide" ? "/guide" : null,
    snapshot
      ? snapshot.overview.simulated_at + "-" + snapshot.overview.sample_revision
      : "",
  );
  useEffect(() => {
    const handler = () => {
      const state = useCampus.getState();
      if (
        location.pathname !== "/guide" &&
        (state.tour.status === "running" || state.tour.status === "paused")
      )
        state.setView("overview");
      setPath(location.pathname);
    };
    window.addEventListener("popstate", handler);
    return () => window.removeEventListener("popstate", handler);
  }, []);
  const nav = (next: string) => {
    if (tour.status === "running" || tour.status === "paused")
      setView("overview");
    history.pushState(null, "", next);
    setPath(next);
  };
  const route = routes.find((r) => r.path === path);
  const metrics = snapshot
    ? [
        ["建筑数字对象", snapshot.overview.building_count, "栋", "01", "cyan"],
        ["设备监测点", snapshot.overview.device_count, "台", "02", "blue"],
        [
          "当前在楼人数",
          snapshot.overview.occupancy.toLocaleString(),
          "人",
          "03",
          "cyan",
        ],
        [
          "待处置告警",
          snapshot.overview.open_alerts,
          "条",
          "04",
          snapshot.overview.open_alerts ? "red" : "green",
        ],
        [
          "24h 模拟用电",
          snapshot.overview.electricity_kwh?.toLocaleString() ?? "—",
          "kWh",
          "05",
          "gold",
        ],
        [
          "24h 模拟用水",
          snapshot.overview.water_m3?.toLocaleString() ?? "—",
          "m³",
          "06",
          "blue",
        ],
      ]
    : [];
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: "#59c9de",
          colorBgContainer: "#102332",
          colorBgElevated: "#142b3b",
          colorBorder: "#294758",
          colorText: "#d6e8f3",
          borderRadius: 6,
          fontFamily: '"Segoe UI", "Microsoft YaHei", sans-serif',
          fontSize: 13,
        },
        components: {
          Table: {
            headerBg: "#142d3e",
            rowHoverBg: "#193a4d",
            cellPaddingBlockSM: 10,
            cellPaddingInlineSM: 10,
          },
          Drawer: { colorBgElevated: "#0e2131" },
          Button: { defaultBg: "#122c3b" },
        },
      }}
    >
      <div className="app-shell">
        <header className="topbar">
          <div className="brand">
            <div className="brand-mark">
              C<span>↗</span>
            </div>
            <div>
              <strong>
                Campus<span>Twin</span>
              </strong>
              <small>智慧校园数字孪生平台</small>
            </div>
          </div>
          <div className="header-center">
            <i className="live-dot" />
            {snapshot?.overview.campus_name || "校园数字空间"}
            <span className="header-divider" />
            DIGITAL CAMPUS
          </div>
          <div className="header-right">
            <Tag color="gold">模拟数据</Tag>
            <Tag color="blue">示意复刻</Tag>
            <span>{connection}</span>
            <ReplicaNotesButton />
            <CampusHelp />
            <AdminAccess />
          </div>
        </header>
        <nav className="navigation" aria-label="功能模块">
          {routes.map((r) => (
            <button
              key={r.path}
              className={r.path === path ? "active" : ""}
              aria-current={r.path === path ? "page" : undefined}
              onClick={() => nav(r.path)}
            >
              <span>{r.index}</span>
              {r.title}
            </button>
          ))}
          <div className="project-code">CONNECTING CAMPUS & DATA</div>
        </nav>
        <main>
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                CAMPUS OPERATIONS / {route?.index || "—"}
              </div>
              <h1>
                {route?.title || "页面不存在"}
                <span>{subtitles[path]}</span>
              </h1>
            </div>
            <div className="dataset-label">
              模拟时间{" "}
              <strong>
                {snapshot
                  ? formatTime(snapshot.overview.simulated_at)
                  : "等待初始化"}
              </strong>
              <small>Asia/Shanghai · UTC+08:00</small>
            </div>
          </div>
          {suspended && (
            <Alert
              type="info"
              showIcon
              title={
                suspended === "hidden"
                  ? "页面隐藏后已暂停数据连接"
                  : "120秒无操作，已暂停数据连接"
              }
              description="保留最后一次真实快照。恢复后重新读取服务端数据。"
              action={
                <Button size="small" onClick={retry}>
                  恢复数据连接
                </Button>
              }
            />
          )}
          {error && (
            <Alert
              type="error"
              showIcon
              title="数据服务暂不可用"
              description={error}
              action={
                <Button size="small" onClick={retry}>
                  重试连接
                </Button>
              }
            />
          )}
          {!route && (
            <Alert type="warning" title="未找到该页面，请使用上方功能导航" />
          )}
          {!snapshot ? (
            <div className="loading">
              <Spin size="large" />
              <p>
                {suspended
                  ? "数据连接已暂停"
                  : "正在读取校园数字对象；免费服务冷启动可能需要约1分钟，最长等待75秒。"}
              </p>
              {!suspended && <Button onClick={retry}>重试连接</Button>}
            </div>
          ) : (
            <>
              <SimulatorBar />
              <section className="kpi-strip" aria-label="校园关键指标">
                {metrics.map(([label, value, unit, index, color]) => (
                  <div className={"kpi kpi-" + color} key={label}>
                    <div>
                      <span>{label}</span>
                      <small>{index}</small>
                    </div>
                    <strong>
                      {value}
                      <em>{unit}</em>
                    </strong>
                  </div>
                ))}
              </section>
              <div className={"workspace workspace-" + path.slice(1)}>
                <ObjectPanel />
                <ScenePanel
                  emergency={path === "/emergency"}
                  guide={path === "/guide" ? guide.data : undefined}
                />
                <aside className="business-dock panel" aria-label="业务工作区">
                  <Suspense
                    fallback={
                      <div className="business-loading">
                        <Spin />
                        正在加载业务面板…
                      </div>
                    }
                  >
                    {path === "/overview" && (
                      <OverviewInsights onSafety={() => nav("/safety")} />
                    )}
                    {path === "/safety" && <SafetyCenter />}
                    {path === "/energy" && <EnergyCenter />}
                    {path === "/devices" && (
                      <DeviceCenter onOpenSafety={() => nav("/safety")} />
                    )}
                    {path === "/emergency" && (
                      <EmergencyCenter onOpenSafety={() => nav("/safety")} />
                    )}
                    {path === "/guide" && <GuideCenter {...guide} />}
                  </Suspense>
                </aside>
              </div>
            </>
          )}
        </main>
        <footer>
          <span>CampusTwin · 虚实联动，感知校园</span>
          <span>展示级示意复刻，非测绘成果 / 模拟环境 / 25C144</span>
        </footer>
      </div>
    </ConfigProvider>
  );
}
