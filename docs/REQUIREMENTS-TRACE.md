# 结题需求追踪矩阵

2026-12-02 重新读取五份本地原始材料并核对 M0 代码、PR #1 与 CI。材料原件、提取正文和个人信息只保留在被忽略的本地目录。以下需求来自结题验收报告“研究成果的主要内容与创新点”“完成情况”“不足与建议”；结题申请表、两份汇总表用于成果边界核对，原申报书用于背景及扩展参考。材料中的既有完成陈述不作为本仓库测试证据。

| 需求                   | 软件能力与场景                     | 代码 / API                                                            | 数据库                              | 验证用例 / 状态                                                                                                          |
| ---------------------- | ---------------------------------- | --------------------------------------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| R01 六模块统一数字对象 | 建筑/设备稳定 ID，D01              | domain/models.py、CampusScene；buildings、snapshot                    | digital_objects、buildings、devices | test_health_building_and_overview_are_backed_by_seed；smoke.spec.ts；M0 通过                                             |
| R02 统一模拟数据接入   | 来源/对象/指标/时间/单位/质量      | services/telemetry.py；POST telemetry                                 | telemetry 采样唯一键                | test_adapter_rejects_invalid_contract、test_invalid_quality_or_stale_sample_cannot_overwrite_current_state；通过         |
| R03 可重复模拟运行     | 固定 Seed/时钟/步进/暂停/恢复/重置 | services/simulator.py；simulator/actions、demo/scenarios              | simulator_state、demo_operations    | test_simulator_pause_step_reset_replays_and_persists；API/DB/UI通过                                                      |
| R04 人流风险识别       | 80% warning / 100% critical，D02   | services/alerts.py；telemetry、snapshot                               | building 状态、alerts               | test_crowd_rule_boundaries、test_warning_upgrades_without_duplicate_and_stale_bad_do_not_clear；通过                     |
| R05 告警与处置闭环     | 去重/升级/确认/风险解除/人工关闭   | AlertService、SafetyCenter；alerts、actions                           | alerts、alert_actions               | test_d02_complete_lifecycle_with_persisted_evidence；API/DB/UI通过                                                       |
| R06 事务一致性         | 并发幂等、冲突409、失败回滚        | 写事务 BEGIN IMMEDIATE + Service                                      | 采样键、活动规则部分唯一索引        | test_concurrent_same_and_distinct_samples_are_serialized、test_ingestion_failure_rolls_back_sample_state_and_alert；通过 |
| R07 能耗分析           | 水电小时用量、趋势/对比/异常，D03  | services/energy.py、EnergyCenter；GET energy、D03                     | energy_readings、alerts             | API/DB/UI通过：test_energy_devices.py、energy-devices.spec.ts                                                            |
| R08 设备运维           | 台账/温度/功率/故障/维护建议，D04  | services/devices.py、DeviceCenter；GET devices、D04                   | devices、telemetry、alerts          | API/DB/UI通过：test_energy_devices.py、energy-devices.spec.ts                                                            |
| R09 火灾场景           | 事件位置/风险区域/应急建议，D05    | services/emergencies.py、EmergencyCenter；emergencies、D05            | emergency_events、simulation_runs   | test_emergencies.py、test_routing.py、emergency.spec.ts；M3完整本地门禁通过                                              |
| R10 路径规划           | A\*、风险阻断/绕行/不可达          | domain/routing.py、EmergencyLayer；navigation、runs                   | navigation_nodes、navigation_edges  | test_routing.py独立最短路对照、emergency.spec.ts；M3完整本地门禁通过                                                     |
| R11 校园导览           | 搜索/定位/平滑相机/漫游，D06       | GuideService、GuideCenter、CameraRig；GET guide、buildings/navigation | 共享 buildings、导航图              | test_guide.py、guide.spec.ts；M4完整本地门禁通过，生产preview/1920与1366验证通过                                         |
| R12 业务与三维联动     | 同一快照、风险着色、建筑档案       | snapshot REST/SSE、Zustand                                            | 同一数据库                          | M0 Smoke；M1 safety.spec.ts通过                                                                                          |
| R13 异常与连接恢复     | REST 降级、SSE 重连、错误反馈      | API Client / App                                                      | 当前持久化快照                      | Vitest 无假数据回退/中文传输错误；M1 SSE E2E；M5真实停机同页降级/重连/持久化验证通过                                     |
| R14 可交付原型         | 安装/启停/重置/迁移/持久化         | scripts/manage.py、Compose、CI                                        | Alembic / Seed                      | M5原生同页恢复/启停/重置、干净远程完整check、实际Compose生产20浏览器/卷持久化/FK全部通过，见evidence三份JSON             |
| R15 真实成果边界       | 模拟数据、示意模型、规则推演       | 常驻来源、模拟时钟、M3 说明                                           | UTC 存储、北京显示                  | M5五份原始材料最终重读核对完成；模拟Web核心范围一致，未交付/未测扩展见M5报告                                             |

## 材料差异与实现决策

1. 原申报书包含 BIM/GIS 厘米精度、AI/CFD、多端 VR、真实 IoT、设备反控、微服务、性能目标及知识产权预期。结题材料明确只交付模拟数据 Web 原型，这些扩展不属于本次 MVP；不将其写成已完成。
2. 原申报书提到风险解除自动取消告警。冻结工程标准要求风险恢复后由操作员关闭已确认告警并留痕：建筑恢复当前风险颜色，待处理告警保留，采用这一可验证的操作闭环。
3. 告警严重度保留该事件历史峰值；建筑颜色显示当前风险。坏质量或过期采样只存档，不改变业务状态及告警。
4. 本地原始材料叙述的历史进展不回填为 Git 提交历史。软件完成时间与结果以实际代码、测试、截图和 CI 为准。
5. 无论文、专利、软著、竞赛获奖或成果转化；无真实校园部署。灾害精度、真实设备延迟、跨端帧率等未验证，不作为验收结论。

M5最终复核：五份原件已重新提取读取，六模块、统一适配/状态/规则/告警闭环与模拟Web交付边界一致；原件哈希只保存在私有审计目录。结题材料中的人员分工、历史完成日期和稳定运行陈述不代替当前软件测试。全量最终证据以M5-REPORT及TEST-REPORT为准。

## M6 云部署非功能需求（不替换D01—D06业务追踪）

| 需求                                                        | 实现/验证位置                                                                                                                            | 当前证据状态                                                                                                                                                                              |
| ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SQLite/PostgreSQL双库、历史迁移不变                         | infrastructure/database.py、migration_compat.py、migrations/env.py；test_database_compat、test_cloud_config及全量业务测试                | M6.2本地PG95、SQLite93+2通过；e960858远程CI46873209707已通过；M6.4/M6.5同轮SQLite111+2、真实PG113通过                                                                                     |
| Neon池化运行/直接迁移/TLS及禁止Render SQLite回退            | infrastructure/config.py、main.py、migrations/env.py；test_cloud_config                                                                  | 16项本地测试通过；真实Neon（PostgreSQL 18.7）池化/直接连接实测连通，云端迁移与Seed成功，health revision 0005                                                                              |
| 访客只读、管理员会话、写鉴权、Origin/限流/重置确认          | api/access.py、api/auth.py、services/auth.py、repositories/auth.py、migration 0005；test_access、前端auth/adminClient/snapshotConnection | 本地已实现并通过：SQLite111+2、PG113、Vitest36、Playwright20；公网云验收已验证访客只读、管理员写、恶意Origin 403与未登录401                                                               |
| 免费容量、租约、SSE与暂停零轮询                             | services/capacity.py、infrastructure/streams.py、simulator_worker.py；test_access、test_bootstrap                                        | 本地容量/租约/SSE/暂停测试通过；真实18.5分钟空闲后Neon计算节点inactive，冷启动28.02秒后health 0.69秒就绪，数据保留                                                                        |
| Pages/Render公网六模块、鉴权、免费保护、冷启动/持久化及截图 | CLOUD-DEPLOYMENT、M6-REPORT、playwright.cloud.config.ts、tests/cloud                                                                     | ACCEPTED：Pages `campustwin-4t8.pages.dev` → Render `campustwin-api.onrender.com` → Neon；公网六场景49.4秒通过，restart/redeploy与休眠唤醒持久化、六张1920×1080原图见screenshots/cloud-m6 |

## M7 校园示意复刻追踪（历史，不替换 D01—D06）

| 需求                       | 实现 / 验证位置                                                    | 证据状态                                                                      |
| -------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| 公开资料落盘与来源记录     | data/campus/sources.json（12 项，含 1 项 444 拒绝、2 项部分获取）  | 已下载并记录状态；原始图片只在忽略的 raw/ 目录                                |
| 可复现底图与比例校验       | scripts/build-campus-layout.py、data/campus/derived/transform.json | 校区面积残差 0.00%、田径场面积 +1.84%；脚本内置几何校验                       |
| 至少 25 个建筑 footprint   | campus.geojson 39 个要素、buildings.csv 33 行                      | 建成 30 个建筑体块 + 3 门 + 2 湖 + 1 泳池 + 3 球场                            |
| 六栋业务建筑真实名称与位置 | seed.py BUILDINGS、campus-layout.json                              | D01 仍 6 栋；后端 test_baseline/test_emergencies 覆盖                         |
| 导航重排且不穿建筑/湖      | seed.py NAV_NODES/NAV_LINKS、build-campus-layout.py 校验           | 历史 M7：20 节点、46 边、3 集合点；图书馆到三门可达且不穿建筑；当前 M8 见下节 |
| 示意图层标识与来源入口     | ReplicaNotes.tsx、ScenePanel.tsx、App.tsx                          | 页头“示意复刻/复刻说明/帮助”，场景标注非测绘成果                              |
| 相机预设                   | CameraRig.tsx、state/campus.ts、campus-layout.json                 | 三预设接入既有视角选择与中断逻辑                                              |

## M8 精细校园与入口级路网追踪（当前，不替换 D01—D06）

| 需求                        | 实现 / 验证位置                                                                                    | 当前证据状态                                                                                                                    |
| --------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| 30 栋分层与 30 入口         | `data/campus/m8/buildings.json`、`campus-buildings.json`、`scripts/build-campus-layout.py`         | 6 业务 / 8 建筑地标 LOD2 / 16 背景 LOD1.5 / 30 入口 / 12 布局标签；30/30 入口有坐标                                             |
| 30/30 街景与重点参考覆盖    | `data/campus/m8/references.json`、`building-references.json`                                       | 77 条来源；30/30 有航拍/全景/街景；14/14 重点 ≥2 独立来源；16/16 背景有航拍来源                                                 |
| 入口级导航图与稳定 ID       | `backend/app/data/campus-navigation.json`、`seed.py`、`test_emergencies.py`                        | 280 节点 / 584 边（560 可通行、24 历史/停用）；6 业务 ID 不变；24 静态 `ent-*` 且 `building_id=null`                            |
| 不穿 30 栋 footprint 与双湖 | 构建脚本 `--check`、`backend/tests/campus_geometry.py`                                             | 任意可通行边校验通过；D05 第一跳仍 `nav-grid-1-1`                                                                               |
| D05 规则与集合点不回归      | `test_emergencies.py`、`tests/emergency.spec.ts`、`tests/delivery.spec.ts`                         | 默认起点 `nav-grid-1-0`、目标 `nav-assembly`、3 集合点、6 历史边 ID 不变；664.8m→约 1006.4m 为 30 栋 footprint 校验后的必要绕行 |
| 临时阻断通道可用性          | `frontend/src/emergency/blockedEdges.ts`、`EmergencyCenter.tsx`、`tests/emergency-blocked.spec.ts` | 默认只列入口/起点/出口相邻可通行边；实时“周边 N / 全部 M”；showAll 可搜索；已选 ID 不丢失；切楼清空并提示                       |
| 1920×1080 视觉与性能        | `ProceduralBuilding/Batch`、`EntranceLayer`、`SceneProbe`、`performance-gpu.json`                  | 本机 AMD Radeon D3D11 生产构建预览 60.67fps、233 calls、137,756 tris、0 console error；SwiftShader 14.67fps 仅软件参考          |
| 门禁与交付                  | `manage.py check`、`openapi --test`、`verify-runtime`、`verify-compose`、GitHub Actions            | 本地全通过；代码/文档提交 CI 已通过（最新 `6019d1e`）；PR 未创建（gh 未认证），分支已推送                                       |
