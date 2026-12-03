# API 契约

基地址/api/v1；/openapi.json与/docs。docs/openapi.json由真实FastAPI导出，执行python scripts/manage.py openapi --test验证，不手工维护schema。成功{data,request_id}，失败{error:{code,message},request_id}；X-Request-ID一致。UTC持久化、带时区输入、Asia/Shanghai显示。原型只接受simulator来源，绑定本机。

| 方法 | 路径                        | 当前能力                                                                                                        |
| ---- | --------------------------- | --------------------------------------------------------------------------------------------------------------- |
| GET  | /health                     | 数据库/迁移/Seed ready=200，未就绪503                                                                           |
| GET  | /buildings、/buildings/{id} | 全部建筑/详情，几何、容量、人数、当前聚合状态与稳定ID同源                                                       |
| GET  | /overview                   | 建筑/设备/人数/未关闭告警、整点结束24h有效水电、窗口起止、simulated_at与sample_revision                         |
| GET  | /snapshot                   | 原子读快照：buildings、overview、alerts、simulator、devices、navigation、emergencies、simulation_runs           |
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

M3接口如下；M4只读导览接口见后文。

## M3 火灾与路径

| 方法       | 路径                          | 能力                                                                 |
| ---------- | ----------------------------- | -------------------------------------------------------------------- |
| GET        | /navigation                   | 统一有向室外导航图，节点稳定ID、坐标、集合点标识、边长度与accessible |
| GET / POST | /emergencies                  | 列表（status=active/closed可选）/创建模拟火灾                        |
| GET        | /emergencies/{event_id}       | 事件建筑/位置/半径/时间/状态/关联告警                                |
| POST       | /emergencies/{event_id}/close | 结束事件、关闭时间、审计备注；不自动关闭告警                         |
| GET / POST | /emergencies/{event_id}/runs  | 事件最近20条推演/创建推演                                            |
| GET        | /simulation-runs/{run_id}     | 已保存不可变结果                                                     |
| POST       | /demo/scenarios/D05           | 单事务创建事件、火灾告警与第一条推演，返回EmergencyBundle            |

所有写入含operation_id（与模拟器共用唯一操作空间）。创建参数building_id默认bld-library、risk_radius默认20且0<r≤40。推演参数start_node_id默认nav-grid-1-0、exit_node_id默认nav-assembly、blocked_edge_ids默认[]且≤200；目标必须是is_exit节点。D05接受两组参数，返回event、run、alert_ids。close接受note（默认演示备注，非空≤500）。重复ID相同参数安全重放，不同409；重放为首次保存响应，当前状态另外GET。

A\*用欧氏启发并按所有边权/几何长度最小比缩放，兼容旧边舍入且不高估。忽略不可通行边、临时阻断和风险圈穿越/相切边。返回start/exit、请求阻断、风险快照、实际阻断、路径/坐标、距离、原因/建议/边界及astar-v1/outdoor-v1。未找到安全路径为200业务结果、run.status=failed、outcome=unreachable、distance_m=null、points=[]，原因start_blocked/exit_blocked/no_path；安全起终相同集合点返回0米单节点。示意规则不提供实际消防指引。

未知事件/运行/导航节点404；非集合目标或未知阻断边422；同建筑活动事件、上次火灾告警尚未关闭、关闭事件后再推演或重复结束409，失败全部回滚。事件结束后保留历史路径及当时风险快照，UI明确标记；当前建筑聚合状态继续来自统一业务条件。

## M4 共享校园导览

GET /guide在同一读事务返回GuidePlan：source=simulator、simulated_at、stops（order、完整BuildingView、共享node_id）、legs（from_node_id/target_node_id、outcome、reason、distance_m、points）、总distance_m、blocked_legs、assumptions。路线南门出发，经图书馆/教学楼/实验楼/体育中心/餐厅/公寓后返回南门，介绍及状态直接读取buildings，无前端业务副本。

复用M3 A\*，仅导览调用显式允许目标为普通建筑入口；火灾推演仍必须以集合点为目标。当前活动火灾风险同样阻断导览，失败段无点/无距离；有阻断段时总距离为null，不用直线伪造完整路线。缺少建筑入口/校园数据503 GUIDE_UNAVAILABLE；查询不创建采样、告警或操作记录。相机导览是虚拟观察，不作为实际步行或消防疏散指引。

D03触发/恢复现在在目标整点生成全校6×2条good水电采样，仅触发时图书馆电量为2倍参考，其余为正常参考；同一事务走统一接入。sample_ids共12，首条仍为图书馆电量；恢复保留异常历史与人工关闭告警规则。真实缺失/0的查询语义保持不变。

## M5 交付与连接恢复约束

API版本0.6.0，领域表与迁移头0004保持不变。REST/SSE共用原子快照，SSE每3秒发送snapshot；断开时5秒REST轮询。代理可能让已失效连接继续显示OPEN：超过9秒未收到有效快照后主动关闭重建；CLOSED也由轮询定时器重建，不能仅依赖浏览器自动重试。错误时保留最后有效快照并明确标记服务不可用，不以本地业务假数据补齐；网络错误和非JSON代理响应统一中文错误。

CLI stop-api/restart-api仅操作带PID创建时间校验的自有API进程；前端保留连接。verify-runtime使用独立数据库验证同页断连/恢复，verify-compose创建独立项目验证生产构建与持久化，均拒绝接管已有端口。

## M6 进程存活探针

GET /api/v1/live返回统一Envelope，data={status:ok,process:alive}，不读取数据库，供Render平台健康检查；GET /api/v1/health仍执行数据库/迁移/初始化就绪校验，数据库不可用时返回既有503错误契约。不能用live替代业务数据就绪验收。OpenAPI快照同步新增只读端点，既有六模块路径保持。
