import { useEffect, useState } from "react";
import { Alert, Button, ConfigProvider, Spin, Tag, theme } from "antd";
import { loadSnapshot, type Envelope, type Snapshot } from "./api/client";
import { CampusScene } from "./components/CampusScene";
import { SimulatorBar } from "./components/SimulatorBar";
import { SafetyCenter } from "./components/SafetyCenter";
import { EnergyCenter } from "./components/EnergyCenter";
import { EmergencyCenter } from "./components/EmergencyCenter";
import { DeviceCenter } from "./components/DeviceCenter";
import { OccupancyChart } from "./components/OccupancyChart";
import { routes, statusColors, statusLabels } from "./design";
import { useCampus } from "./state/campus";
import "./styles.css";

export default function App() {
  const { snapshot, selectedId, focusVersion, runId, update, select, focus } =
    useCampus();
  const [path, setPath] = useState(
    location.pathname === "/" ? "/overview" : location.pathname,
  );
  const [error, setError] = useState("");
  const [connection, setConnection] = useState("连接中");
  useEffect(() => {
    const controller = new AbortController();
    const refresh = () =>
      loadSnapshot(controller.signal)
        .then((data) => {
          update(data);
          setError("");
        })
        .catch((e: Error) => {
          if (e.name !== "AbortError") setError(e.message);
        });
    void refresh();
    const source = new EventSource("/api/v1/events");
    source.addEventListener("snapshot", (event: MessageEvent<string>) => {
      try {
        const body = JSON.parse(event.data) as Envelope<Snapshot>;
        update(body.data);
        setError("");
        setConnection("SSE 已连接");
      } catch {
        setError("状态数据格式错误");
      }
    });
    source.addEventListener("unavailable", () => {
      setConnection("数据未就绪");
      void refresh();
    });
    source.onerror = () => {
      setConnection("轮询降级 · 5s");
    };
    const timer = setInterval(() => {
      if (source.readyState !== EventSource.OPEN) void refresh();
    }, 5000);
    return () => {
      controller.abort();
      source.close();
      clearInterval(timer);
    };
  }, [update]);
  useEffect(() => {
    const handler = () => setPath(location.pathname);
    window.addEventListener("popstate", handler);
    return () => window.removeEventListener("popstate", handler);
  }, []);
  const route = routes.find((r) => r.path === path);
  const current = snapshot?.buildings.find((b) => b.id === selectedId);
  const nav = (next: string) => {
    history.pushState(null, "", next);
    setPath(next);
  };
  return (
    <ConfigProvider
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: "#58c5e8",
          borderRadius: 6,
          fontFamily: "Inter, Microsoft YaHei, sans-serif",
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
              <small>虚实联动 · 智慧校园运行平台</small>
            </div>
          </div>
          <div className="header-center">
            <span className="live-dot" />
            {snapshot?.overview.campus_name || "校园数字空间"}
            <span className="header-divider" /> DIGITAL TWIN
          </div>
          <div className="header-right">
            <Tag color="gold">模拟数据</Tag>
            <span>{connection}</span>
            <b>M3</b>
          </div>
        </header>
        <nav className="navigation" aria-label="功能模块">
          {routes.map((r) => (
            <button
              key={r.path}
              className={r.path === path ? "active" : ""}
              onClick={() => nav(r.path)}
            >
              <span>{r.index}</span>
              {r.title}
              {r.stage !== "M0" && <small>{r.stage}</small>}
            </button>
          ))}
          <div className="project-code">PROJECT 25C144</div>
        </nav>
        <main>
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                CAMPUS OPERATIONS / {route?.index || "—"}
              </div>
              <h1>
                {route?.title || "页面不存在"}
                <span>校园运行态势</span>
              </h1>
            </div>
            <div className="dataset-label">
              数据快照{" "}
              <strong>
                {snapshot
                  ? new Date(snapshot.overview.simulated_at).toLocaleString(
                      "zh-CN",
                      { timeZone: "Asia/Shanghai", hour12: false },
                    )
                  : "等待初始化"}
              </strong>
              <small>受控模拟时钟 · UTC+08:00</small>
            </div>
          </div>
          {error && (
            <Alert
              type="error"
              showIcon
              title="数据服务暂不可用"
              description={error}
            />
          )}
          {![
            "/overview",
            "/safety",
            "/energy",
            "/devices",
            "/emergency",
          ].includes(path) && (
            <Alert
              className="stage-notice"
              type="info"
              showIcon
              title={
                route
                  ? `${route.title}将在 ${route.stage} 实现`
                  : "未找到该路由"
              }
              description="当前展示共享校园基础场景。完整业务尚未实现，详见开发路线。"
            />
          )}
          {!snapshot ? (
            <div className="loading">
              <Spin size="large" />
              <p>正在读取校园数字对象…</p>
            </div>
          ) : (
            <>
              <SimulatorBar />
              <section className="kpi-strip" aria-label="校园关键指标">
                {[
                  [
                    "建筑数字对象",
                    snapshot.overview.building_count,
                    "栋",
                    "01",
                  ],
                  ["设备监测点", snapshot.overview.device_count, "台", "02"],
                  [
                    "当前在楼人数",
                    snapshot.overview.occupancy.toLocaleString(),
                    "人",
                    "03",
                  ],
                  ["待处置告警", snapshot.overview.open_alerts, "条", "04"],
                  [
                    "24h 模拟用电",
                    snapshot.overview.electricity_kwh?.toLocaleString() ?? "—",
                    "kWh",
                    "05",
                  ],
                ].map(([label, value, unit, index]) => (
                  <div className="kpi" key={label}>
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
              <div className="workspace">
                <aside className="left-panel panel">
                  <div className="panel-heading">
                    <h2>校园建筑</h2>
                    <span>{snapshot.buildings.length} OBJECTS</span>
                  </div>
                  <p className="panel-caption">
                    选择建筑，联动三维场景与对象档案
                  </p>
                  <div className="building-list">
                    {snapshot.buildings.map((b, i) => (
                      <button
                        key={b.id}
                        data-testid={`building-${b.id}`}
                        aria-pressed={b.id === selectedId}
                        className={b.id === selectedId ? "selected" : ""}
                        onClick={() => {
                          select(b.id);
                          focus();
                        }}
                      >
                        <span className="building-index">0{i + 1}</span>
                        <div>
                          <strong>{b.name}</strong>
                          <small>
                            {b.category} · {b.floors} 层
                          </small>
                        </div>
                        <i style={{ background: statusColors[b.status] }} />
                      </button>
                    ))}
                  </div>
                  <div className="panel-heading subheading">
                    <h2>空间使用率</h2>
                    <span>人数 / 容量</span>
                  </div>
                  <OccupancyChart buildings={snapshot.buildings} />
                </aside>
                <section className="scene-panel" aria-label="校园三维场景">
                  <div className="scene-topline">
                    <span>
                      <i className="live-dot" /> 3D CAMPUS
                    </span>
                    <small>程序化模型 / 米制坐标</small>
                  </div>
                  <CampusScene
                    navigation={snapshot.navigation}
                    run={
                      path === "/emergency"
                        ? snapshot.simulation_runs.find(
                            (r) => r.id === runId,
                          ) || snapshot.simulation_runs[0]
                        : undefined
                    }
                    buildings={snapshot.buildings}
                    selectedId={selectedId}
                    focusVersion={focusVersion}
                    onSelect={select}
                  />
                  <div className="scene-toolbar">
                    <Button onClick={focus}>⌖ 定位选中建筑</Button>
                    <span>拖动旋转 · 滚轮缩放 · 右键平移</span>
                  </div>
                  <div className="scene-legend">
                    {Object.entries(statusLabels).map(([key, label]) => (
                      <span key={key}>
                        <i
                          style={{
                            background:
                              statusColors[key as keyof typeof statusColors],
                          }}
                        />
                        {label}
                      </span>
                    ))}
                  </div>
                  <div className="scene-coordinate">
                    N ↑<small>示意校园 · 非测绘模型</small>
                  </div>
                </section>
                <aside className="right-panel panel">
                  <div className="panel-heading">
                    <h2>数字对象档案</h2>
                    <span>DETAIL</span>
                  </div>
                  {current && (
                    <div
                      data-testid="building-detail"
                      data-object-id={current.id}
                    >
                      <div className="detail-icon">⌂</div>
                      <Tag color="cyan">{current.category}</Tag>
                      <h3>{current.name}</h3>
                      <code>{current.id}</code>
                      <p className="description">{current.description}</p>
                      <div className="detail-status">
                        <span>运行状态</span>
                        <strong style={{ color: statusColors[current.status] }}>
                          ● {statusLabels[current.status]}
                        </strong>
                      </div>
                      <dl>
                        <div>
                          <dt>建筑层数</dt>
                          <dd>{current.floors} 层</dd>
                        </div>
                        <div>
                          <dt>设计容量</dt>
                          <dd>{current.capacity} 人</dd>
                        </div>
                        <div>
                          <dt>当前人数</dt>
                          <dd data-testid="detail-occupancy">
                            {current.occupancy} 人
                          </dd>
                        </div>
                        <div>
                          <dt>建筑高度</dt>
                          <dd>{current.height} m</dd>
                        </div>
                        <div>
                          <dt>空间坐标</dt>
                          <dd>
                            {current.x}, {current.z}
                          </dd>
                        </div>
                      </dl>
                      <Button block onClick={focus}>
                        ⌖ 在三维场景中定位
                      </Button>
                      <div className="data-provenance">
                        <span className="live-dot" />
                        <div>
                          统一数据源已关联
                          <small>Seed → SQLite → API → 三维对象</small>
                        </div>
                      </div>
                    </div>
                  )}
                  <div className="m0-note">
                    <strong>统一运行数据 · M3</strong>
                    <p>
                      人流、能耗、设备及模拟火灾共享告警和建筑状态。完整导览在M4交付。
                    </p>
                  </div>
                </aside>
              </div>
              {path === "/emergency" && (
                <EmergencyCenter onOpenSafety={() => nav("/safety")} />
              )}
              {path === "/safety" && <SafetyCenter />}
              {path === "/energy" && <EnergyCenter />}
              {path === "/devices" && (
                <DeviceCenter onOpenSafety={() => nav("/safety")} />
              )}
            </>
          )}
        </main>
        <footer>
          <span>
            CampusTwin / 虚实联动：数字孪生技术驱动的沉浸式智慧校园系统
          </span>
          <span>SIMULATED ENVIRONMENT · 25C144</span>
        </footer>
      </div>
    </ConfigProvider>
  );
}
