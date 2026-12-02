# API 契约

基地址/api/v1；/openapi.json与/docs。docs/openapi.json由真实FastAPI导出，执行python scripts/manage.py openapi --test验证，不手工维护schema。成功{data,request_id}，失败{error:{code,message},request_id}；X-Request-ID一致。UTC持久化、带时区输入、Asia/Shanghai显示。原型只接受simulator来源，绑定本机。

| 方法 | 路径                        | 当前能力                                                                                                        |
| ---- | --------------------------- | --------------------------------------------------------------------------------------------------------------- |
| GET  | /health                     | 数据库/迁移/Seed ready=200，未就绪503                                                                           |
| GET  | /buildings、/buildings/{id} | 全部建筑/详情，几何、容量、人数、当前聚合状态与稳定ID同源                                                       |
| GET  | /overview                   | 建筑/设备/人数/未关闭告警、整点结束24h有效水电、窗口起止、simulated_at与sample_revision                         |
| GET  | /snapshot                   | 原子读快照：buildings、overview、alerts、simulator、devices                                                     |
| GET  | /events                     | SSE每3秒完整snapshot；重连读当前状态，无历史事件游标                                                            |
| POST | /telemetry                  | 统一样本，幂等返回{id,created}；内容冲突409                                                                     |
| GET  | /alerts、/alerts/{id}       | 列表/详情含规则版本、首次触发样本、当前条件与actions；status=active/open/acknowledged/resolved、object_id可筛选 |
| POST | /alerts/{id}/actions        | acknowledge/resolve/comment，note非空≤500，actor=demo-operator；确认后且风险解除才能关闭                        |
| GET  | /simulator                  | seed、clock、paused、step_index、source                                                                         |
| POST | /simulator/actions          | operation_id、action=step/pause/resume/reset                                                                    |
| POST | /demo/scenarios/{scenario}  | D02/D03/D04；operation_id、mode=trigger/recover                                                                 |
| GET  | /energy                     | 小时趋势、基线、建筑对比、异常、建议、有效覆盖情况                                                              |
| GET  | /devices                    | building_id及status可筛选；台账、最新good值/时间/单位、状态和维护建议                                           |
| GET  | /devices/{id}               | device及最近48条samples（包含bad/suspect归档）                                                                  |

## 统一接入与时序

TelemetryInput严格禁止额外字段，source=simulator、object_id、metric、value、unit、timestamp、quality。value有限非负；人数为整数。metric/unit：occupancy/person、temperature/degC、power/kW、electricity/kWh、water/m3。建筑接收人数/水电，设备只接受与kind相同的指标。水电为截至timestamp的一小时用量，timestamp必须在UTC整点；功率为瞬时值，不能代替电量。

幂等键(source,object_id,metric,timestamp)，相同内容不重复持久化或刷告警；值/单位/质量冲突409 SAMPLE_CONFLICT。每个指标独立比较最新good时间，bad/suspect或历史采样只存档，不覆盖当前状态或清除当前告警。采样、业务投影与规则告警同一写事务，SQLite先BEGIN IMMEDIATE，失败全部回滚。

## 规则与操作

人流ratio≥1严重，0.8≤ratio<1预警。设备温度≥75degC或功率≥90kW为fault/critical。水电小时用量严格>参考基线1.5倍为warning；参考为此前最多24个good区间的baseline_value均值，异常实际用量不进入参考。初始Seed为确定性预期小时基线；没有当前good参考时409 ENERGY_BASELINE_MISSING，旧归档的未知基线可为null。

同对象/规则最多一个未关闭告警，严重度只升级、首次触发证据保持，last_seen_at记录当前判定。条件恢复后condition_active=false，建筑当前风险恢复/降级，未关闭计数仍保留直到人工关闭。无效状态转换409 INVALID_ALERT_TRANSITION，风险未解除或未确认409 RISK_NOT_CLEARED，不写操作记录。

DemoResult含operation_id、operation、simulator、sample_ids、alert_ids。相同操作ID/参数返回保存结果（当前状态需另读snapshot）；不同参数409 OPERATION_CONFLICT。D02图书馆960人/初始人数；D03下一整点图书馆用电2倍参考/下一小时正常值，保留异常历史；D04下一分钟图书馆温度85、功率110/恢复26、45。未交付场景404。

## 能耗查询

start/end为带时区整点，窗口(start,end]，最大31天、start<end。省略end使用当前模拟数据时间的上一个完整整点，省略start默认24h。building_id可选；未知建筑404。只有good区间参与统计，缺失为null，真实0为0；样本数与expected_samples明确标识不完整。points逐小时补出空点，comparison始终给出同期全校建筑对比，anomalies为当前筛选范围的历史异常。baseline_value为0时ratio=null并说明，不返回Infinity。

Overview也采用完整整点24h有效用量，包含energy_start/end；simulated_at来自模拟时钟/有效业务状态，非墙上时间。sample_revision反映最大采样ID，坏质量归档也使设备历史刷新。

## SSE、错误和边界

SSE的event=snapshot立即发送并每3秒更新，data仍为统一Envelope。不可用发送unavailable并断开；前端每5秒REST /snapshot降级，EventSource自动重连。保留最后有效数据并标记错误，不用前端假业务数据兜底。快照、能耗及设备详情等多查询读取显式读事务保持一致。

错误统一含request_id：未知资源404；参数/单位/时间422；采样/操作/状态冲突409；数据库/未初始化503；未预期错误500，不泄露SQL。新增INVALID_ENERGY_WINDOW（422）、DEVICE_NOT_FOUND（404）、ENERGY_BASELINE_MISSING（409）。

M3的emergencies、simulation-runs、navigation和M4完整导览尚未交付，不能作为可调用接口。
