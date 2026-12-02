import { Alert, Button, Empty, Space, Spin, Tag } from "antd";
import { type GuidePlan } from "../api/client";
import { useCampus } from "../state/campus";
import { statusColors, statusLabels } from "../design";

export function GuideCenter({
  data,
  error,
  loading,
  reload,
}: {
  data?: GuidePlan;
  error?: string;
  loading: boolean;
  reload: () => void;
}) {
  const {
    selectedId,
    select,
    focus,
    tour,
    startTour,
    pauseTour,
    resumeTour,
    nextTour,
    setView,
  } = useCampus();
  return (
    <section
      className="business-panel panel guide-center"
      aria-label="虚拟校园导览"
    >
      <div className="business-heading">
        <div>
          <h2>探索校园 · 六站漫游</h2>
          <p>沿着校园路线，认识每一处数字空间</p>
        </div>
        <Tag color="cyan">VIRTUAL TOUR</Tag>
      </div>
      <Alert
        type="info"
        showIcon
        title="虚拟相机导览 · 示意校园，非实际步行或消防疏散指引"
      />
      {error && (
        <Alert
          type="error"
          showIcon
          title={error}
          action={<Button onClick={reload}>重试导览</Button>}
        />
      )}
      {loading && (
        <div className="business-loading">
          <Spin />
          正在读取共享导览路线…
        </div>
      )}
      {data && (
        <>
          <div className="tour-summary">
            <div>
              <span>导览建筑</span>
              <strong>
                {data.stops.length}
                <small> 站</small>
              </strong>
            </div>
            <div>
              <span>示意路线</span>
              <strong>
                {data.distance_m === null
                  ? "部分阻断"
                  : data.distance_m.toFixed(0)}
                <small>{data.distance_m === null ? "" : " m"}</small>
              </strong>
            </div>
          </div>
          {data.blocked_legs > 0 && (
            <Alert
              type="warning"
              showIcon
              title={
                data.blocked_legs +
                " 段路线受模拟风险阻断，不绘制穿越风险的连线"
              }
            />
          )}
          <Space wrap className="tour-controls">
            <Button
              type="primary"
              onClick={() => startTour(data.stops.map((s) => s.building.id))}
            >
              开始校园漫游 D06
            </Button>
            {tour.status === "running" ? (
              <Button onClick={pauseTour}>暂停漫游</Button>
            ) : (
              <Button disabled={tour.status !== "paused"} onClick={resumeTour}>
                继续漫游
              </Button>
            )}
            <Button
              disabled={!tour.ids.length || tour.status === "completed"}
              onClick={nextTour}
            >
              下一站
            </Button>
            <Button onClick={() => setView("overview")}>结束并回到总览</Button>
          </Space>
          <div
            className="tour-status"
            role="status"
            data-testid="tour-status"
            data-state={tour.status}
            data-stop={tour.ids[tour.index] || ""}
          >
            <i
              className={tour.status === "running" ? "live-dot" : "paused-dot"}
            />
            {tour.status === "running"
              ? "漫游中"
              : tour.status === "paused"
                ? "已暂停"
                : tour.status === "completed"
                  ? "漫游完成"
                  : "等待出发"}
            {tour.ids.length > 0 && (
              <span>
                第 {tour.index + 1} / {tour.ids.length} 站 ·{" "}
                {
                  data.stops.find((s) => s.building.id === tour.ids[tour.index])
                    ?.building.name
                }
              </span>
            )}
          </div>
          <p className="panel-caption">
            拖动、滚轮或平移会暂停漫游；可继续当前站、选择下一站，或点击建筑自由探索。
          </p>
          <div className="tour-stops">
            {data.stops.map((stop) => (
              <article
                key={stop.building.id}
                className={stop.building.id === selectedId ? "active" : ""}
              >
                <button
                  onClick={() => {
                    select(stop.building.id);
                    focus();
                  }}
                  aria-label={"导览定位" + stop.building.name}
                >
                  <span className="stop-number">
                    {String(stop.order).padStart(2, "0")}
                  </span>
                  <div>
                    <h3>{stop.building.name}</h3>
                    <small>
                      {stop.building.category} · {stop.building.floors} 层
                    </small>
                  </div>
                  <i
                    style={{ background: statusColors[stop.building.status] }}
                  />
                </button>
                <p>{stop.building.description}</p>
                <small>
                  当前状态：{statusLabels[stop.building.status]} ·{" "}
                  {stop.building.occupancy} / {stop.building.capacity} 人
                </small>
              </article>
            ))}
          </div>
          <div className="guide-route-details">
            <h3>室外示意路线</h3>
            {data.legs.map((leg, i) => (
              <p key={i}>
                <span>
                  {i + 1}.{" "}
                  {i === 0 ? "南门集合点" : data.stops[i - 1]?.building.name} →{" "}
                  {data.stops[i]?.building.name || "南门集合点"}
                </span>
                <b>
                  {leg.distance_m === null
                    ? "不可达"
                    : leg.distance_m.toFixed(1) + " m"}
                </b>
              </p>
            ))}
          </div>
          <p className="panel-caption">{data.assumptions.join("；")}</p>
        </>
      )}
      {!loading && !error && !data && <Empty description="暂无导览数据" />}
    </section>
  );
}
