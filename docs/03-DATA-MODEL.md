# 数据模型与数据字典

Schema 唯一来源为 `backend/app/domain/models.py` 与显式迁移 `0001`、`0002`、`0003`；本文件列出同一结构。默认库 `backend/campustwin.db`。SQLite 外键强制开启，删除默认 RESTRICT；重置在单事务按依赖逆序执行。

```mermaid
erDiagram
  Campus ||--o{ Building : contains
  DigitalObject ||--o| Building : identifies
  DigitalObject ||--o| Device : identifies
  Building ||--o{ Device : contains
  DigitalObject ||--o{ Telemetry : samples
  Building ||--o{ EnergyReading : consumes
  DigitalObject ||--o{ Alert : triggers
  Alert ||--o{ AlertAction : records
  Building ||--o{ EmergencyEvent : locates
  EmergencyEvent ||--o{ SimulationRun : simulates
  Campus ||--o{ NavigationNode : contains
  Building o|--o{ NavigationNode : anchors
  NavigationNode ||--o{ NavigationEdge : starts
  NavigationNode ||--o{ NavigationEdge : ends
```

## 通用约定

字符串主键长度 64，稳定且不可用名称代替。建筑 `bld-*`、设备 `dev-*`，分别与 digital_objects 的 PK/FK 同值；kind 由应用初始化保证一致。整数 ID 为 SQLite 自动增长代理键。除下表显式 `?` 外字段非空。时间为带时区输入、数据库存 UTC、API 返回 ISO 8601，UI 为 Asia/Shanghai；`UTCDateTime` 拒绝无时区写入。

平面 X/Z、尺寸、距离和风险半径均为米；Y 向上，不含真实地理坐标。功率 kW 为瞬时值，电量 kWh 与水量 m3 为截至 timestamp 的一小时区间用量，不能相加混用。人数 person 为非负整数；温度 degC。M0 模拟传感器数值均非负；扩展负温度指标时需明确修改契约及约束。

## 字段字典

| 表 / 实体                         | 字段与类型                                                                                                                                                    | 引用与含义                                                                |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| campuses / Campus                 | id str64 PK；name str120；timezone str40                                                                                                                      | 默认 Asia/Shanghai                                                        |
| digital_objects / DigitalObject   | id str64 PK；kind str16                                                                                                                                       | building / device，统一对象注册表                                         |
| buildings / Building              | id str64 PK/FK；campus_id str64 FK；name str120；category str40；description str500                                                                           | 引用 digital_objects、campuses；中文展示名不作为键                        |
| buildings                         | floors int；capacity int；x/z/width/depth/height float                                                                                                        | 楼层/容量正数；尺寸正数；XZ 示意位置                                      |
| buildings                         | occupancy int；status str16；updated_at UTC datetime                                                                                                          | 当前人数、状态、最近一次有效映射时间                                      |
| devices / Device                  | id str64 PK/FK；building_id str64 FK；name str120；kind str40；status str16                                                                                   | 引用 digital_objects、buildings；kind 为 temperature / power（M0）        |
| telemetry / Telemetry             | id int PK；source str40；object_id str64 FK；metric str40；value float；unit str20；timestamp UTC datetime；quality str16                                     | 引用 digital_objects；原始统一样本记录                                    |
| energy_readings / EnergyReading   | id int PK；building_id str64 FK；kind str20；value float；unit str20；timestamp UTC datetime；source str40                                                    | 引用 buildings；小时区间用量，非累计表计                                  |
| alerts / Alert                    | id str64 PK；object_id str64 FK；rule_code str64；severity str16；status str20；message/suggestion str500；created_at UTC datetime；resolved_at? UTC datetime | 引用 digital_objects；规则与建议为事件快照                                |
| alert_actions / AlertAction       | id int PK；alert_id str64 FK；action str20；note str500；actor str80；created_at UTC datetime                                                                 | 引用 alerts；原型 actor 为演示操作者标识，不储存真实姓名                  |
| emergency_events / EmergencyEvent | id str64 PK；building_id str64 FK；kind str20；status str20；risk_radius float；created_at UTC datetime                                                       | 引用 buildings；仅 fire；半径正数                                         |
| simulation_runs / SimulationRun   | id str64 PK；event_id str64 FK；seed int；status str20；result JSON；created_at UTC datetime                                                                  | 引用 emergency_events；后续 result 存路径、代价、建议、阻断节点或失败原因 |
| navigation_nodes / NavigationNode | id str64 PK；campus_id str64 FK；building_id? str64 FK；name str120；x/z float；is_exit bool                                                                  | building_id 允许集合点为空；室外示意导航                                  |
| navigation_edges / NavigationEdge | id str64 PK；from_node_id/to_node_id str64 FK；distance float；accessible bool                                                                                | 引用 navigation_nodes；有向边，反向需另记；距离正数、禁止自环             |

## 状态、索引和约束

| 对象           | 数据库 CHECK / UNIQUE / 索引                                                                                                           |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| DigitalObject  | kind ∈ building/device                                                                                                                 |
| Building       | status ∈ normal/warning/critical/offline；capacity/floors/尺寸 >0，occupancy ≥0；campus_id 索引                                        |
| Device         | status ∈ normal/fault/offline/maintenance；building_id 索引                                                                            |
| Telemetry      | quality ∈ good/suspect/bad，value ≥0；唯一(source,object_id,metric,timestamp)；索引(object_id,metric,timestamp)                        |
| EnergyReading  | kind ∈ electricity/water，value ≥0；electricity 对应 kWh、water 对应 m3；唯一(building_id,kind,timestamp)；索引(building_id,timestamp) |
| Alert          | severity ∈ warning/critical；status ∈ open/acknowledged/resolved；索引 object_id、(status,created_at)                                  |
| AlertAction    | action ∈ acknowledge/resolve/comment；alert_id 索引                                                                                    |
| EmergencyEvent | kind=fire，status ∈ active/closed，risk_radius >0；building_id 索引                                                                    |
| SimulationRun  | status ∈ pending/completed/failed；event_id 索引                                                                                       |
| NavigationNode | campus_id、building_id 索引                                                                                                            |
| NavigationEdge | 唯一(from_node_id,to_node_id)，distance >0，from ≠ to；两端 FK 分别索引                                                                |

适配层保证仅simulator；建筑接收occupancy/person、electricity/kWh、water/m3，设备metric必须与temperature或power的kind一致。小时能耗timestamp为UTC整点区间结束，有限非负、时区明确。相同采样键相同内容幂等，不同内容409。只有各指标最新good采样参与当前状态/规则，旧数据和坏质量仅存档；建筑updated_at为各业务有效更新的最大时间，不作为所有指标共用的时序门槛。

告警open→acknowledged→resolved，风险未解除不可关闭；同对象/规则只有一个活动告警。M1人流、M2水电/设备共用事务与告警框架，建筑聚合各未解除风险。离线超时及真实硬件未实现；M3火灾事件共用该框架。

## 初始化

`alembic upgrade head` 当前创建14张领域表及alembic_version（M0最初12表）。Seed=25、模拟时钟固定 UTC `2026-12-02 00:00:00`：1 校园、6 建筑、12 设备、306 遥测、288 小时能耗记录（6×24×2）、280 节点、584 条有向边（560 可通行、24 历史/停用；M3/M7 历史为 20/46）；告警、操作、事件和推演为空。

M0原星形图仅用于数据结构验证，M3扩展室外环路、风险阻断和规则路径；不代表实际消防疏散方案。重复 Seed 不覆盖业务属性；`python scripts/manage.py reset` 同事务恢复。迁移升降级、FK、单位和状态约束有实际测试。

## M1 增量结构（0002）

- alerts 增加 rule_version str32（v1）、trigger_sample_id int? FK telemetry（首次触发证据）、last_seen_at UTC、condition_active bool。未关闭状态对 (object_id,rule_code) 建立唯一部分索引，最多一个活动告警；关闭历史保留。severity 保留事件峰值，condition_active 表示当前条件。
- simulator_state：id str64 PK 固定 main、seed int、clock UTC、paused bool、step_index int≥0。默认暂停；运行时每3秒生成一步，每步模拟时间+1分钟，序列只由 Seed/步数决定。
- demo_operations：id str64 PK（请求操作ID）、operation str40、payload JSON、result JSON、created_at UTC。相同 ID/参数返回保存结果，参数不同409；reset同事务恢复全库后记下本次重置操作。
- 所有写 API 与模拟 worker 先取得 SQLite BEGIN IMMEDIATE，再读取/变更，5秒忙等待；事务结束前同时保存样本/状态/告警。读 snapshot 显式读事务，SSE 与 REST 使用相同结构。
- 0001 保持不变。0002 对已经 Seed 的 M0 库补入时钟，不要求破坏性重置；迁移往返保留原有告警和操作记录，重置显式清除模拟业务。

## M2 增量结构（0003）

energy_readings新增baseline_value float?（≥0，历史未知基线可为空）、quality str16（good/suspect/bad）、telemetry_id int非空FK telemetry并唯一。每个小时区间与统一采样一一对应，source/对象/指标/单位/时间/质量均可追溯。迁移保留现有actual value，将原M0/M1小时记录补入telemetry并关联，原小时基线按建筑/种类均值回填；从空库Seed则写确定性逐小时预期值为基线，不产生初始异常。

当前Seed为6建筑/12设备/306统一采样（18状态+288水电）/288能耗；表数仍14。模拟step每分钟写18对象，整点再写12水电区间。设备当前值从最新good遥测查询，status持久化；无效或历史样本不覆盖。能耗小时实际量与瞬时功率严格分离。当前good样本缺少基线拒绝并回滚，归档历史可保留未知基线null。

Overview新增energy_start/end（24小时整点窗口）与sample_revision（最大遥测ID）；无有效能耗返回null，真实0保留。sample_revision让仅归档的坏质量采样也刷新历史列表，避免把模拟时间变化作为唯一刷新依据。

## M3 增量结构（0004）

emergency_events增加closed_at UTC?，同building_id最多一个status=active事件（部分唯一索引）；alerts增加trigger_event_id str64? FK emergency_events，保存首次火灾事件证据。保留0001—0003原迁移。SimulationRun仍使用原表，result保存start_node_id、exit_node_id、requested_blocked_edge_ids、风险圈快照、节点/坐标路径、距离、阻断节点/边、搜索计数、原因、建议与算法/图版本。可达completed；不可达failed且points为空、distance_m为null，不保存虚假成功。

**历史 M3/M7：** M3 Seed保留6入口、南门及原6条边ID，增加9室外路口、西门、双向环路和入口连接。原占位边穿建筑则accessible=false；新连接也做建筑外廓检查。重复初始化只补缺失导航记录及禁用不安全边，不覆盖业务属性/已有阻断。空库共20节点、46有向边（6条M0证据边保留原ID，其中穿越业务建筑者禁用）。M7按2020官方平面图的真实道路重排全部坐标，集合点增加东门共3个；图仍为示意坐标，并非消防测绘。风险圈包含边界，圈内节点或线段穿越/相切均阻断。A\*保持有向边/正权和临时阻断，不为生成路线放宽规则。

创建事件、火灾统一告警、模拟时钟、推演和操作记录在同一写事务中。相同operation_id/参数重试返回相同保存结果；关闭事件只解除该火灾条件，其他业务风险保留，火灾告警仍需人工确认/关闭后才能在同建筑开启下一事件。reset按FK依赖清空事件、推演和告警，恢复初始图。

## M4 导览与模拟数据完善

导览复用buildings、navigation_nodes/edges和活动emergency_events生成只读计划，无新增表/迁移；当前head仍0004，既有迁移均不改写。相机站点仅保存会话内稳定建筑ID，业务档案仍从API读取。D03每次生成12条校园水电小时记录（图书馆电量首条），全部关联统一telemetry，当前覆盖统计完整；坏质量、过期、缺失/0和基线规则保持原约束。

## M6 双数据库适配

运行连接由CAMPUS_DATABASE_URL选择SQLite或PostgreSQL（psycopg）。UTCDateTime在PostgreSQL使用TIMESTAMPTZ，在SQLite保持原无偏移UTC表示。领域业务表仍14张；M6.5追加鉴权辅助表与模拟租约列后head为0005。0001—0004源文件不改，通过Alembic PostgreSQL实现映射历史SQLite部分索引谓词及0002暂停布尔常量。模型声明同时包含sqlite_where与postgresql_where，活动告警和火灾事件仍受条件唯一约束。

SQLite写锁保持BEGIN IMMEDIATE；PostgreSQL共享Demo写入先取得事务级advisory lock，再FOR UPDATE锁定simulator_state/main，防止时钟丢失、重复活动告警及reset竞态。读快照为REPEATABLE READ READ ONLY。PostgreSQL重置使用DELETE和同事务ALTER SEQUENCE RESTART，保留回滚能力和确定性采样ID；不使用非事务性setval或破坏MVCC快照的TRUNCATE。

PostgreSQL运行池为3连接+最多2溢出、15秒等待、pre*ping与240秒回收；不自动重试有副作用的业务请求。真实数据库测试每例创建随机ct_test*前缀schema，结束仅删除自身schema；通过CAMPUS_TEST_POSTGRES_URL启用，未配置时保留原SQLite隔离测试。

## M7 校园复刻数据（无迁移）

M7不新增表、不修改0001—0005。`buildings` 六行的 name、x、z、width、depth、height、floors 依官方平面图重描更新，capacity/occupancy/status/阈值规则保持不变；`navigation_nodes/edges` 保持同一schema，坐标按真实道路重排。派生几何只存在于仓库数据文件，不进入数据库：`data/campus/derived/campus.geojson`（WGS84，FeatureCollection，properties含id/name/kind/source_id/confidence/floors/height_m/business_id）、`buildings.csv`、`transform.json`（比例尺 0.187805 m/px、原点像素、控制点与两项面积校验）。原始公开图片只在忽略的 `data/campus/raw/`，不随仓库分发。

## M8 精细校园数据（无迁移）

M8 不新增表、不新增列、不改写 0001—0005。`data/campus/m8/buildings.json` 记录 30 栋建筑（6 业务 / 8 建筑地标 / 16 背景）的 footprint、层数、高度、立面、入口、参考 ID 与置信度；`references.json` 登记 77 条公开来源；`navigation.json` 记录路口、校门与道路中心线。`scripts/build-campus-layout.py` 是唯一生成器，输出 `data/campus/derived/campus-buildings.json`、`building-references.json`、`entrances.csv`、`roads.geojson`、`campus.geojson`、`transform.json`、`buildings.csv`、`frontend/public/campus/campus-layout.json` 与 `backend/app/data/campus-navigation.json`；`--check` 在临时目录重建并语义比对。

数据库中的 `navigation_nodes/edges` 仍保持原 schema：M8 当前 280 节点（3 集合点、19 路口、30 入口、228 道路采样）与 584 条有向边（560 可通行、24 历史/停用）。6 个业务入口 ID 固定，24 个静态入口为 `ent-{building_id}` 且 `building_id=null`；不新增 Building 记录。`seed.py` 只读生成的 `backend/app/data/campus-navigation.json`，按 M3/M7 精确坐标映射升级入口，人工调整坐标保留；失效的 M7 边保留 ID 并 `accessible=false`。M8 无 Alembic 迁移。

## M6 管理员会话与模拟租约（0005）

- auth_sessions：token_hash str64 PK（会话令牌的HMAC-SHA256，不保存明文）；fingerprint str64（当前管理员账号与密码的HMAC指纹，凭证轮换后旧会话自动失效）；created_at UTC；expires_at UTC（有索引）。单进程最多保留5个会话，登录时清理过期和其他指纹的会话；退出删除对应行。
- simulator_state新增lease_expires_at UTC?：云端管理员恢复模拟时写入真实到期时刻；worker到期自动暂停并清空租约，本地模式保持为空，暂停/恢复/重置的既有语义不变。
- 重置仍按FK逆序清空业务表，但保留auth_sessions，重置不会使当前管理员登出；Seed同样跳过该表。鉴权表不参与六模块业务计数，D01—D06的数据断言不变。
- 0005只追加列和表，不改写0001—0004；SQLite与PostgreSQL均通过同一迁移链，UTC类型与既有UTCDateTime一致。
