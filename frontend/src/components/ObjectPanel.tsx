import { useState } from "react";
import { Button, Collapse, Empty, Input, Tag } from "antd";
import { useCampus } from "../state/campus";
import { statusColors, statusLabels } from "../design";
import { formatTime } from "../time";

export function ObjectPanel() {
  const { snapshot, selectedId, select, focus } = useCampus();
  const [query, setQuery] = useState("");
  if (!snapshot) return null;
  const current = snapshot.buildings.find((b) => b.id === selectedId);
  const rows = snapshot.buildings.filter((b) =>
    [b.name, b.id, b.category].some((v) =>
      v.toLowerCase().includes(query.trim().toLowerCase()),
    ),
  );
  return (
    <aside className="object-panel panel" aria-label="共享校园对象">
      <div className="panel-heading">
        <h2>校园空间</h2>
        <span>{snapshot.buildings.length} 栋建筑</span>
      </div>
      <Input.Search
        aria-label="搜索建筑"
        enterButton="定位"
        placeholder="搜索建筑、类别或 ID"
        value={query}
        allowClear
        onChange={(e) => setQuery(e.target.value)}
        onSearch={() => {
          if (rows[0]) {
            select(rows[0].id);
            focus();
          }
        }}
      />
      <div className="building-list">
        {rows.map((b, i) => (
          <button
            key={b.id}
            data-testid={"building-" + b.id}
            aria-pressed={b.id === selectedId}
            className={b.id === selectedId ? "selected" : ""}
            onClick={() => {
              select(b.id);
              focus();
            }}
          >
            <span className="building-index">
              {String(i + 1).padStart(2, "0")}
            </span>
            <div>
              <strong>{b.name}</strong>
              <small>
                {b.category} · {b.floors} 层
              </small>
            </div>
            <i style={{ background: statusColors[b.status] }} />
          </button>
        ))}
        {!rows.length && (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="未找到匹配建筑"
          />
        )}
      </div>
      <div className="panel-heading subheading">
        <h2>数字对象档案</h2>
        <span>实时联动</span>
      </div>
      {current ? (
        <div
          data-testid="building-detail"
          data-object-id={current.id}
          className="object-detail"
        >
          <Tag color="cyan">{current.category}</Tag>
          <h3>{current.name}</h3>
          <code>{current.id}</code>
          <div className="detail-status">
            <span>当前风险</span>
            <strong style={{ color: statusColors[current.status] }}>
              ● {statusLabels[current.status]}
            </strong>
          </div>
          <dl>
            <div>
              <dt>当前人数</dt>
              <dd data-testid="detail-occupancy">{current.occupancy} 人</dd>
            </div>
            <div>
              <dt>设计容量</dt>
              <dd>{current.capacity} 人</dd>
            </div>
          </dl>
          <Collapse
            ghost
            size="small"
            items={[
              {
                key: "space",
                label: "空间详情与介绍",
                children: (
                  <>
                    <p className="description">{current.description}</p>
                    <dl>
                      <div>
                        <dt>建筑规模</dt>
                        <dd>
                          {current.floors} 层 / {current.height} m
                        </dd>
                      </div>
                      <div>
                        <dt>空间坐标 X / Z</dt>
                        <dd>
                          {current.x} / {current.z}
                        </dd>
                      </div>
                      <div>
                        <dt>平面尺寸</dt>
                        <dd>
                          {current.width} × {current.depth} m
                        </dd>
                      </div>
                    </dl>
                  </>
                ),
              },
            ]}
          />
          <Button block onClick={focus}>
            ⌖ 在三维场景中定位
          </Button>
          <p className="data-provenance">
            <i className="live-dot" />
            模拟数据 · {formatTime(current.updated_at)}
          </p>
        </div>
      ) : (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="选择建筑查看档案"
        />
      )}
    </aside>
  );
}
