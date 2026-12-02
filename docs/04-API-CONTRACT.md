# API 契约

基地址 `/api/v1`。OpenAPI 为 `/openapi.json`，交互文档为 `/docs`；已提交 `docs/openapi.json` 由真实 FastAPI 应用导出，不手工维护字段。`python scripts/manage.py openapi --test` 验证快照一致。

## 通用协议

成功 `{ "data": ..., "request_id": "..." }`；失败 `{ "error": { "code": "...", "message": "..." }, "request_id": "..." }`。响应头 `X-Request-ID` 与响应体一致。UTF-8 JSON、ISO 8601 时间带时区；列表按稳定 ID 排序，M0 小规模列表不分页。

| 已实现方法 | 路径                   | 行为                                                            |
| ---------- | ---------------------- | --------------------------------------------------------------- |
| GET        | /health                | 查询数据库、迁移版本及 Seed；ready=200，否则503                 |
| GET        | /buildings             | 全部 BuildingView                                               |
| GET        | /buildings/{object_id} | 单建筑；未知404                                                 |
| GET        | /overview              | 建筑数、设备数、人数、活动告警、模拟能耗及快照时间              |
| POST       | /telemetry             | 单样本校验、幂等持久化与 occupancy 状态映射；200 `{id,created}` |
| GET        | /events                | `text/event-stream`；每3秒完整共享快照                          |

BuildingView 字段：id、campus_id、name、category、description、floors、capacity、x、z、width、depth、height、occupancy、status、updated_at。几何和人员状态来自同一建筑记录。

Overview 字段：campus_name、building_count、device_count、occupancy、open_alerts、electricity_kwh、water_m3、source=simulator、simulated_at。M0 能耗来自 Seed 的24个小时区间；M2 实现显式时间窗口查询与趋势。simulated_at 为建筑当前映射时间的最大值，不是服务器当前时间。

## 统一接入

```json
{
  "source": "simulator",
  "object_id": "bld-library",
  "metric": "occupancy",
  "value": 377,
  "unit": "person",
  "timestamp": "2026-12-02T00:01:00Z",
  "quality": "good"
}
```

允许 metric/unit：occupancy/person、temperature/degC、power/kW。禁止额外字段、非有限值、负值、无时区、未知 quality 和不匹配单位。建筑接收 occupancy，设备接收 temperature/power。quality=suspect/bad 或过期样本仅存档。

幂等键 `(source,object_id,metric,timestamp)`；相同内容返回原 ID 和 created=false，冲突 409。M0 不自动产生告警，完整规则由 M1 实现。

## SSE 与降级

```text
event: snapshot
data: {"data":{"buildings":[...],"overview":{...}},"request_id":"..."}

```

连接后立即发送，随后每3秒发送；每个快照读取同一数据库。无事件游标或消息队列；重连获取完整当前状态。数据未初始化发送 unavailable 并结束；连接异常时客户端每5秒 REST 轮询，EventSource 自动重连，恢复后回到 SSE。收到错误时保留最后数据并明确显示错误，不伪造健康状态。

错误码：BUILDING_NOT_FOUND / OBJECT_NOT_FOUND（404）、VALIDATION_ERROR / METRIC_OBJECT_MISMATCH（422）、SAMPLE_CONFLICT / DATA_CONFLICT（409）、DATA_NOT_INITIALIZED / DATABASE_UNAVAILABLE（503）、HTTP_ERROR（对应 HTTP 状态）、INTERNAL_ERROR（500）。客户端错误保留 request_id 便于日志关联。

## 后续接口边界（尚未实现）

M1：GET /alerts、POST /alerts/{id}/actions、POST /demo/scenarios/D02、模拟引擎控制；M2：GET /energy、GET /devices、D03/D04；M3：POST /emergencies、POST /emergencies/{id}/runs、GET /simulation-runs/{id}、GET /navigation、D05；M4：导览查询参数与路线呈现。实现时必须增加请求/响应模型、版本快照、数据库与 E2E 验证；这些路径目前不可调用。
