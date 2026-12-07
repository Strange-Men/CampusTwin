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

GET /guide在同一读事务返回GuidePlan：source=simulator、simulated_at、stops（order、完整BuildingView、共享node_id）、legs（from_node_id/target_node_id、outcome、reason、distance_m、points）、总distance_m、blocked_legs、assumptions。路线南门出发，经图书馆/第一教学楼/学科实验楼/体育馆/第一食堂/学生宿舍一区后返回南门，介绍及状态直接读取buildings，无前端业务副本。

复用M3 A\*，仅导览调用显式允许目标为普通建筑入口；火灾推演仍必须以集合点为目标。当前活动火灾风险同样阻断导览，失败段无点/无距离；有阻断段时总距离为null，不用直线伪造完整路线。缺少建筑入口/校园数据503 GUIDE_UNAVAILABLE；查询不创建采样、告警或操作记录。相机导览是虚拟观察，不作为实际步行或消防疏散指引。

D03触发/恢复现在在目标整点生成全校6×2条good水电采样，仅触发时图书馆电量为2倍参考，其余为正常参考；同一事务走统一接入。sample_ids共12，首条仍为图书馆电量；恢复保留异常历史与人工关闭告警规则。真实缺失/0的查询语义保持不变。

## M5 交付与连接恢复约束

API版本0.7.0，迁移头0005（0001—0004历史文件不变，0005新增会话与租约列）。M7将版本元数据升至0.8.0，M8升至0.9.0，路径、错误码与迁移头均不变。REST/SSE共用原子快照，SSE每3秒发送snapshot；断开时5秒REST轮询。代理可能让已失效连接继续显示OPEN：超过9秒未收到有效快照后主动关闭重建；CLOSED也由轮询定时器重建，不能仅依赖浏览器自动重试。错误时保留最后有效快照并明确标记服务不可用，不以本地业务假数据补齐；网络错误和非JSON代理响应统一中文错误。

CLI stop-api/restart-api仅操作带PID创建时间校验的自有API进程；前端保留连接。verify-runtime使用独立数据库验证同页断连/恢复，verify-compose创建独立项目验证生产构建与持久化，均拒绝接管已有端口。

## M6 进程存活探针

GET /api/v1/live返回统一Envelope，data={status:ok,process:alive}，不读取数据库，供Render平台健康检查；GET /api/v1/health仍执行数据库/迁移/初始化就绪校验，数据库不可用时返回既有503错误契约。不能用live替代业务数据就绪验收。OpenAPI快照同步新增只读端点，既有六模块路径保持。

## M6 管理员访问、来源与免费保护

所有 `/api/v1` 路由统一经过服务端访问依赖，不依赖前端隐藏按钮：

- 默认访客只读。GET 六模块、SSE 与健康检查无需登录；任何 POST/PUT/PATCH/DELETE（登录除外）必须携带 `Authorization: Bearer <43字符令牌>`，缺失、格式错误、伪造、撤销或过期均返回401 `AUTH_REQUIRED` / `AUTH_EXPIRED`，且不进入业务事务。
- POST `/api/v1/auth/login`：JSON `{username,password}`，成功返回 `{token,expires_at,role:"admin"}`，密码错误401 `LOGIN_FAILED`；未配置管理员密码503 `AUTH_UNAVAILABLE`。
- GET `/api/v1/auth/session`：无凭证返回 `{role:"visitor",expires_at:null}`；有效凭证返回管理员及到期时间，无效/过期401。
- POST `/api/v1/auth/logout`：请求体为空对象，撤销当前令牌并返回 `{logged_out:true}`；撤销后同一令牌立即失效。
- 会话默认30分钟（`CAMPUS_SESSION_MINUTES` 1—60），服务端按UTC校验；客户端只保存短期令牌，不保存密码。

写入前置校验按固定顺序执行：Origin（非法/`null`/近似域名403 `ORIGIN_FORBIDDEN`）→ `Content-Type: application/json`（否则415 `JSON_REQUIRED`）→ 登录豁免 → 令牌格式与限流 → 重置二次确认。重置 `POST /api/v1/simulator/actions` 当 `action=reset` 时还必须携带 `X-Campus-Confirm: reset`，否则403 `RESET_CONFIRM_REQUIRED`，匿名或过期会话返回401且不改变数据库。缺少Origin的非浏览器调用（本地CLI与验证脚本）不因来源被拒，但仍必须通过Bearer与重置确认；浏览器携带的非法Origin一律403。

限流为单进程滚动60秒窗口、忽略可伪造代理头：登录5次、写60次、重置3次、读120次每来源；超限429 `RATE_LIMITED`。`/api/v1/live` 与SSE不计读额度。SSE最多8个订阅（`CAMPUS_STREAM_LIMIT`），超限429 `STREAM_LIMITED`；所有订阅共享每3秒一次快照，数据未变化发送 `heartbeat` 事件（data为空对象），订阅全部断开即停止数据库轮询。

容量保护：遥测10000、操作1000、历史推演200（可配置）。超限写入409 `DEMO_CAPACITY_REACHED`，整个业务事务回滚，已记录的证据和幂等结果不删除；模拟器自动暂停，管理员重置后可继续。云端恢复模拟租约默认120秒，到期自动暂停，不依赖外部保活Ping。

上述契约已同步到OpenAPI快照；鉴权使用自定义Bearer依赖，因此OpenAPI不声明security scheme，调用约束以本节和错误响应为准。

## M7 校园复刻（历史，数据更新，契约不变）

路径、请求/响应结构、错误码、D01—D06 业务规则与迁移头 0005 均不变；仅 `GET /buildings`、`/snapshot`、`/guide` 中的建筑名称与几何数值更新，`GET /navigation` 的节点/边集合按真实道路重排。

- 六栋建筑稳定 ID 不变，name 改为 图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、学生宿舍一区；x/z/width/depth/height/floors 依 2020 官方平面图重描。capacity、occupancy、status、阈值与告警规则不变，D01 `building_count` 仍为 6。
- **历史 M7 值：** 导航图 20 节点、46 条有向边、3 个集合点（南门 `nav-assembly`、东门 `nav-east-assembly`、西门 `nav-west-assembly`）；当前 M8 为 280 节点 / 584 条有向边，见下节。`nav-grid-1-0` 仍为 D05 默认起点，M0 六条 `edge-nav-*-assembly` ID 保留，穿越业务建筑者 `accessible=false`。A\* 规则、风险阻断、不可达语义均不变。
- `POST /demo/scenarios/D05` 的默认 `risk_radius` 仍为 20；演示界面表单默认值调整为 30（仍在 0<r≤40 内），使扩大后的图书馆平面入口落入风险圈。API 行为不因此改变，显式传入 20 仍按 20 计算。
- 静态复刻层只存在于前端 `campus-layout.json` 与 `data/campus/derived/`，不新增 API、不新增数据库对象；接口无需鉴权变化。

## M8 入口级导航（结构不变，数据扩展）

API 路径、请求/响应模型、错误码、D01—D06 规则与迁移头 0005 均不变；`GET /navigation` 返回的节点/边集合扩展为 280 节点 / 584 条有向边（560 可通行、24 历史/停用）。新增 30 个建筑入口：6 个业务入口保持 `nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`；24 个静态入口为 `ent-{building_id}`，`building_id=null`，只参与图连通与前端展示。`GuideService` 仍只把 `building_id` 非空的 6 栋业务楼作为导览站点；`EmergencyCenter` 的“导航起点”过滤 `ent-` 与 `road-`，不允许静态入口作为火灾起点；临时阻断通道默认只列事件建筑入口/当前起点/目标集合点直接相邻的可通行边，可切换“显示全部通道”，已选 ID 不因过滤丢失。

D05 默认起点 `nav-grid-1-0`、3 个集合点（`nav-assembly`/`nav-east-assembly`/`nav-west-assembly`）、6 条 `edge-nav-*-assembly` 历史边 ID 与风险半径口径不变；历史边保留为不可通行记录。因新校验 30 栋 footprint，默认路径绕开第二教学楼、中专楼与办公楼组，示意距离由 M7 的 664.8m 变为约 1006.4m；这是必要绕行，不是规则回归。导航图只由 `scripts/build-campus-layout.py` 生成，seed 只读 `backend/app/data/campus-navigation.json`。
