# M8 精细校园建模与入口级路网报告

状态：**已合并并部署生产（M8 收口 2026-12-07）**。合并提交 `main` `854b527`，PR [#9](https://github.com/Strange-Men/CampusTwin/pull/9)；标签 `v0.9.0` 已推送；Cloudflare Pages 生产与 Render `campustwin-api` 均已部署 `854b527`，生产 API 为 280 节点 / 584 边。PR 正文见 [M8-PR-BODY.md](M8-PR-BODY.md)，生产发布与公网验收见第 9 节。需求见 [M8 方案](M8-PLAN.md) 与 [M8 开发实施方案](M8-DEV-PLAN.md)。

## 1. 交付范围

- 30 栋建筑全部有 footprint、层数、高度、入口和公开参考来源：6 栋业务楼（图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、学生宿舍一区）最高 Detail；8 栋建筑地标（第二教学楼、科技楼、科技会堂、综合办公楼、中专楼、计算机学院楼、第二食堂、学生宿舍二区）LOD2；16 栋背景建筑 LOD1.5。
- 南门、东湖、西湖、田径场 4 个场景地标单独增强，不占 30 栋建筑的 LOD 配额；另有东门、西门、篮球场、运动场、游泳池作为场景几何保留。
- 30/30 入口接入统一导航图；6 个业务入口 ID 稳定，24 个静态入口为 `ent-{building_id}` 且 `building_id=null`；不新增 Building 记录、不新增数据库列、不做 Alembic 迁移。
- 前端导航统一读取 `/api/v1/navigation`；`frontend/public/campus/campus-layout.json` 已删除 `navigation` 字段。
- 新增“入口视角”相机预设、`EmergencyCenter` 静态入口过滤、`ReplicaNotes` 分层/来源/免责声明。

## 2. 数据口径

输入文件：

| 文件                             | 内容                                                                                      |
| -------------------------------- | ----------------------------------------------------------------------------------------- |
| `data/campus/m8/buildings.json`  | 30 栋 footprint、层数、高度、tier、立面、屋顶、入口、参考 ID、置信度；边界与 9 个场景要素 |
| `data/campus/m8/references.json` | 77 条公开来源；URL、标题、视角、来源类型、参考等级、时间、版权备注                        |
| `data/campus/m8/navigation.json` | 19 个路口、3 个校门、10 条道路中心线、16 条骨架连接；30 个建筑入口由构建脚本并入          |

生成产物：

| 文件                                           | 内容                                                    |
| ---------------------------------------------- | ------------------------------------------------------- |
| `data/campus/derived/campus-buildings.json`    | 30 栋 + 场景要素的米制/WGS84 几何、入口、立面、参考覆盖 |
| `data/campus/derived/building-references.json` | 参考矩阵与 30/30 覆盖状态                               |
| `data/campus/derived/entrances.csv`            | 30 个入口的节点、坐标、来源、最近路网节点与距离         |
| `data/campus/derived/roads.geojson`            | 10 条道路中心线                                         |
| `frontend/public/campus/campus-layout.json`    | 前端唯一静态布局；无 navigation 字段                    |
| `backend/app/data/campus-navigation.json`      | 后端唯一导航图；seed 只读此文件                         |

覆盖结果：**30/30** 栋至少有 1 个航拍/全景/街景来源；**14/14** 栋重点建筑至少 2 个独立来源；**16/16** 栋背景建筑有航拍/全景来源。没有单栋正面照的背景楼用航拍裁切、2020 平面图和同类型立面推断，置信度标 C；仓库只登记 URL，不打包原图。

本阶段按 2020 官方平面图和航拍校正了图书馆八边形、学科实验楼东界、第二教学楼西界（避让西门集合点）、科技会堂/科技楼重叠、维修与能源管理中心位置、学生宿舍二区、计算机学院实验楼、办公楼组、西湖边界等；无法确认的体量保留 M7 近似并标 C。精度口径仍为“展示级示意复刻，非测绘成果”，不宣称测绘、BIM 或室内精度。

## 3. 导航图与入口

| 指标        | 结果                                                                                           |
| ----------- | ---------------------------------------------------------------------------------------------- |
| 节点        | 280（228 道路采样、30 入口、19 路口、3 校门集合点）                                            |
| 有向边      | 584（560 可通行、24 历史/停用）                                                                |
| 建筑入口    | 30（6 业务 + 24 静态）                                                                         |
| 业务入口 ID | `nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`              |
| 静态入口    | `ent-{building_id}`，`building_id=null`                                                        |
| 连通性      | 30/30 入口从至少一个校门可达；6 个业务入口从三个校门可达                                       |
| 穿模校验    | 任意可通行边不穿 30 栋 footprint、东湖或西湖                                                   |
| D05 默认    | 起点 `nav-grid-1-0`，目标 `nav-assembly`，第一跳 `nav-grid-1-1`；3 个集合点与 D01—D06 规则不变 |

6 个业务入口坐标由 M7 坐标升级（仅当数据库仍精确等于 M7 值时移动，人工改过的坐标保留）：

| 入口 ID      | M8 坐标 (x, z) |
| ------------ | -------------- |
| nav-library  | -51.74, 139.25 |
| nav-teaching | 68.17, 241.32  |
| nav-lab      | 98.70, 317.30  |
| nav-sports   | 25.35, 52.58   |
| nav-canteen  | -150.16, 0.47  |
| nav-dorm     | -36.54, -23.95 |

**D05 路径变化说明。** 默认风险半径 30m 时，M8 路由为 `nav-grid-1-0 → nav-grid-1-1 → nav-grid-1-2 → nav-office-bypass → nav-grid-2-1 → nav-grid-2-2 → nav-east-plaza → nav-south-plaza → nav-assembly`，示意长度约 1006.4m。M7 的 664.8m 直行路线经过第二教学楼和中专楼 footprint，M8 校验全部 30 栋后不再可通行；规则、默认起点、目标集合点、风险半径口径和 6 条 `edge-nav-*-assembly` 历史边 ID 均保持不变，历史边保留为不可通行记录。此变化属于安全校验后的必要绕行，已写入测试断言。

## 4. 三维实现

- `ProceduralBuilding`：按 footprint 多边形拉伸，楼层带与窗带用 instanced mesh，不逐窗建 mesh、不使用照片贴图；LOD1.5 背景使用连续窗带，LOD2 地标叠加屋顶形态。
- `ProceduralBatch`：16 栋背景建筑的外壳合并为一个 geometry，楼层带、窗带、屋顶各一个 instanced mesh，避免背景层 60+ draw calls。
- `BuildingModel`：6 栋业务楼改用 layout polygon 作为外壳；API 继续提供名称、容量、状态、告警和设备；选中环、状态灯带、设备点位与点击查询保留。
- `EntranceLayer`：30 个入口地面环 + 台阶；14 栋重点建筑门廊、立柱、入口标签；16 栋背景只保留轻量入口环。
- `EmergencyCenter` 临时阻断通道：默认只列事件建筑入口/当前起点/目标集合点直接相邻的可通行有向边；新增“显示全部通道”开关与实时“周边 N 条 / 全部通道 M 条”；Select 可搜索，已选 ID 不因过滤丢失；切换事件建筑清空并提示。纯函数 `frontend/src/emergency/blockedEdges.ts` + 单测，e2e 覆盖远端边默认不出现、showAll 后可检索、D05 触发/重跑传递 blocked_edge_ids、切楼清空。

- `CampusLabels`：6 业务（API）+ 8 建筑地标 + 4 场景地标，共 18 个主标签，无重复；`SceneProbe` 输出建筑/入口/LOD 计数与 renderer 统计。
- 入口视角：相机以入口为靶点，向建筑外侧 34m、侧偏 12m、高 18m 取景；树木散布避开入口 9m 半径。

### 4.1 硬件 GPU 复测（生产构建预览）

2026-12-07 使用本机硬件加速 Chrome（非无头）、生产构建 `vite preview`、FastAPI test seed 25、1920×1080：

| 指标                                   | 实测                                                                                 |
| -------------------------------------- | ------------------------------------------------------------------------------------ |
| WebGL renderer                         | `ANGLE (AMD, AMD Radeon (TM) Graphics (0x00001900) Direct3D11 vs_5_0 ps_5_0, D3D11)` |
| 硬件加速                               | 是（D3D11 / AMD Radeon）                                                             |
| draw calls                             | 233                                                                                  |
| triangles                              | 137,756                                                                              |
| 帧率（1.5s 相机过渡平均）              | **60.67 fps**                                                                        |
| 页面 console error                     | 0                                                                                    |
| 建筑 / LOD2 / LOD1.5 / 入口 / 布局标签 | 30 / 14 / 16 / 30 / 12                                                               |

结论：在本机 AMD Radeon 硬件 D3D11、生产构建预览、1920×1080 下，1.5s 相机过渡实测 60.67 fps，达到 1080p ≥30 fps 目标；draw calls/triangles 与本轮基线一致。证据见 [performance-gpu.json](screenshots/m8/performance-gpu.json)。该结果不外推到 Render Free、其他显卡或其他机器。

### 4.2 软件光栅化参考（不作硬件结论）

此前 Vite 开发服务器 + Chromium SwiftShader 的参考实测为 233 draw calls、137,756 triangles、14.67 fps、console error 0；该结果是软件光栅化，**status=unverified**，不能据此宣称 30fps 达标，也不能作为硬件或生产结论。证据见 [performance.json](screenshots/m8/performance.json)。

**性能边界：** M7 同机基线未在本轮重测，因此不宣称“≤1.5 倍”已满足；未给 CI 增加依赖环境的 fps 硬断言。已做的优化是背景合并几何/实例化、背景连续窗带和删除道路中心线额外 mesh。

### 4.3 收口修复：D06 相机暂停与探针开销（2026-12-07）

远程 CI [run 47747583653](https://github.com/Strange-Men/CampusTwin/actions/runs/47747583653)（HEAD `47dfe5d`）结论 failure：postgres 成功，verify 在 `manage.py check` 的 Playwright 阶段 22 passed / 2 failed。失败记录保留，不以重跑或放宽断言替代。

| 用例                             | 现象                                                                   | 根因                                                                                                                     | 修复                                                                                                                                         |
| -------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/delivery.spec.ts:140` D06 | 暂停漫游后 `data-camera-state` 长时间为 moving，capture 等待 idle 超时 | `CameraRig` 在 `tourStatus=paused` 时跳过推进，但保留 `motion.current`，`useFrame` 每帧仍报告 moving                     | 暂停时清空在途 Motion、清 hold 并 invalidate；暂停态下显式相机命令立即生效；恢复漫游由 `resumeTour` 的 `focusVersion` 重新发起过渡           |
| `tests/guide.spec.ts` D06        | 第 49 行 `top` 与 `inMotion` 的 `data-camera-position` 相同            | `toHaveAttribute("moving")` 与随后的 `getAttribute` 是两次独立采样；SwiftShader 慢帧下第二次读取可能已跨过 1.7s 过渡终点 | 用 MutationObserver 在 `data-camera-state` 首次变为 moving 的同一次变更中记录位置，再与 idle 后位置比较；保留 focused/top 与 inMotion 双断言 |

同时修复探针开销：`SceneProbe` 原每帧调用 `getExtension("WEBGL_debug_renderer_info")`、`getParameter` 并重复过滤 30 栋建筑，在 SwiftShader 下放大停顿（CI 日志曾出现 5 秒仅 20 帧）。现改为按 layout/graph 记忆建筑/LOD/入口/标签计数、按 WebGL 上下文只取一次 renderer 字符串，`data-render-stats` 仅在 draw calls/triangles 变化时写入；`data-renderer` 属性与 30/14/16/30/12 探针口径不变。相机过渡额外保证至少渲染一帧中间帧，避免首个渲染帧晚于 1.7s 时直接跳站。

回归：delivery D06 改为在首次漫游过渡进行中暂停（直接覆盖永久 moving 缺陷）；guide D06 与慢渲染用例共用确定性采样。修复后完整 Playwright 24/24，交付截图重新生成于被忽略的 `test-results/`。

## 5. 测试与验证

| 命令                                            | 结果                                                                                                                                                                                        |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python scripts/build-campus-layout.py --check` | 通过；临时目录重建后与提交产物一致（JSON 语义比对，CSV 文本比对）                                                                                                                           |
| `python scripts/manage.py check`                | 2026-12-07 收口复跑退出码 0：Ruff/mypy、后端 113 通过 + 2 项 PG 专属跳过、lifecycle 6、ESLint（0 error，1 个 Fast Refresh warning）、tsc、Vitest 46、生产构建、Prettier、Playwright 24 通过 |
| `python scripts/manage.py openapi --test`       | 退出码 0；`docs/openapi.json` 仅版本元数据随 0.9.0 更新                                                                                                                                     |
| `python scripts/manage.py verify-runtime`       | 通过；使用冻结 Node 22.22.0；own start/stop、API restart、同页 SSE 恢复、持久化与 reset                                                                                                     |
| `python scripts/manage.py verify-compose`       | 通过；Compose 生产预览 24 项浏览器通过；基线 280 导航节点 / 584 边、revision 0005、外键 0 错误；重启/卷持久化/reset 通过                                                                    |
| 后端 `pytest -q`                                | 113 passed, 2 skipped                                                                                                                                                                       |
| 前端 `vitest run`                               | 46 passed（新增 blockedEdges 5 项）                                                                                                                                                         |
| Playwright                                      | 24 passed（新增 M8 2 项 + 临时阻断过滤 2 项 + 本轮 delivery D06 与 guide D06）                                                                                                              |

2026-12-07 收口复跑使用冻结 Node 22.22.0：`build-campus-layout.py --check`、`manage.py check`、`openapi --test`、`verify-runtime`、`verify-compose` 均通过；最终 push CI [run 47766845821](https://github.com/Strange-Men/CampusTwin/actions/runs/47766845821)（HEAD `63d952c`）的 postgres 与 verify 两个 job 均 success。PR #9 创建后的 pull_request CI [run 47772476844](https://github.com/Strange-Men/CampusTwin/actions/runs/47772476844)（HEAD `63d952c`）同样两个 job 成功、5/5 checks 通过；PR 在检查通过后合并为 `854b527`。

新增测试：

- `backend/tests/campus_geometry.py`：读取提交产物，校验可通行边不穿 30 栋 footprint 与水体。
- `backend/tests/test_emergencies.py`：导航节点数、30 入口、24 静态入口 null、6 业务入口 ID、三校门可达、历史边 ID、M7 入口升级与人工坐标保留、D05 第一跳。
- `backend/tests/test_guide.py`：导览仍为 6 站，站点节点等于 6 个业务入口，静态入口不进入导览。
- `frontend/src/campus/layout.test.ts`：30 栋 6/8/16、14 LOD2、30 入口、节点标记 2m 内、无 navigation 字段、12 个非业务标签、历史边 ID。
- `frontend/src/emergency/blockedEdges.test.ts`：默认只取入口/起点/出口直接相邻的可通行边；showAll 使用实时 accessible 计数；已选 ID 在过滤切换后仍保留。
- `tests/m8.spec.ts`：场景统计、入口视角、D05 起点下拉过滤静态入口。
- `tests/emergency-blocked.spec.ts`：默认不出现远端边、显示全部通道后可检索、D05 触发/重跑传递 blocked_edge_ids、切换事件建筑清空并提示。

## 6. 截图与证据

- `docs/screenshots/m8/00-overview-1920.png`：1920×1080 总览，30 栋与入口标签。
- `docs/screenshots/m8/01-library-entrance-1920.png`：图书馆入口视角，门廊/台阶/入口标签。
- `docs/screenshots/m8/02-guide-south-axis-1920.png`：导览页南门轴线，6 站面板。
- `docs/screenshots/m8/03-emergency-route-1920.png`：D05 默认路径与风险快照。
- `docs/screenshots/m8/04-replica-notes-1920.png`：M8 复刻说明与来源表。
- `docs/screenshots/m8/05-emergency-blocked-filter-1920.png`：临时阻断通道默认“周边通道 8 条 / 全部通道 560 条”与本地通道列表。
- `docs/screenshots/m8/07-production-overview.png`：生产 `campustwin-4t8.pages.dev` 的 M8 总览实拍（1270×932，30 栋静态建筑与业务面板）。
- `docs/screenshots/m8/performance-gpu.json`：本机 AMD Radeon D3D11、生产构建预览 60.67 fps 证据。
- `docs/screenshots/m8/performance.json`：SwiftShader 软件参考（status=unverified）。
- `frontend/public/campus/m8-overview.png`：复刻说明弹窗使用的 M8 总览图。
- 说明见 [screenshots/m8/README.md](screenshots/m8/README.md)。

## 7. 发布状态、未验证与风险

- **生产已发布**：PR #9 合并为 `main` `854b527`，标签 `v0.9.0` 已推送；Cloudflare Pages 生产与 Render 均部署 `854b527`。生产 `/api/v1/navigation` 为 280 节点 / 584 边（560 可通行），30 栋静态建筑、24 个静态入口、6 个业务入口；`/api/v1/guide` 为 6 站；D05 默认路径实测 1006.41m。发布前最终 push CI [run 47766845821](https://github.com/Strange-Men/CampusTwin/actions/runs/47766845821)（HEAD `63d952c`）与 PR CI [run 47772476844](https://github.com/Strange-Men/CampusTwin/actions/runs/47772476844) 均通过。历史提交 `5255120`、`20d971e`、`8bf941d`、`6019d1e` 的通过记录保留（[run 47343493054](https://github.com/Strange-Men/CampusTwin/actions/runs/47343493054)、[run 47346551705](https://github.com/Strange-Men/CampusTwin/actions/runs/47346551705)、[run 47348744924](https://github.com/Strange-Men/CampusTwin/actions/runs/47348744924)、[run 47349264629](https://github.com/Strange-Men/CampusTwin/actions/runs/47349264629)）。
- **硬件 GPU 仅在本机复测**：AMD Radeon D3D11、生产构建预览 60.67 fps；未在 Render Free、其他显卡或其他机器验证。SwiftShader 14.67 fps 只作软件参考（status=unverified），不能外推。
- **16 栋背景建筑**多数没有单栋正面照，轮廓/入口为航拍、平面图和道路朝向推断，置信度 C；不得把推断写成实测。
- 参考图只登记公开 URL，不随仓库分发；公开图片版权与来源稳定性仍需在结题材料中保留声明。
- 未做室内、BIM、照片级贴图、测绘级点云；建筑高度与 footprint 为公开资料近似。
- D05 默认路径因新增 30 栋穿模校验而绕行，长度从 664.8m 变为约 1006.4m；规则、默认起点/集合点和历史边 ID 未变。
- 已交付迁移 0001—0005 未改写；M8 无 schema 变更，因此没有新增迁移。

## 8. 验收清单（2026-12-07）

- [x] 远程 CI 两个 job 绿：最终 push run [47766845821](https://github.com/Strange-Men/CampusTwin/actions/runs/47766845821)（HEAD `63d952c`），PR run [47772476844](https://github.com/Strange-Men/CampusTwin/actions/runs/47772476844)，postgres/verify 均 success。
- [x] PR [#9](https://github.com/Strange-Men/CampusTwin/pull/9) 已创建、5/5 checks 通过并合并为 `main` `854b527`。
- [x] 分支 clean 且已推送；标签 `v0.9.0` 已推送。
- [x] 测试数字：后端 `pytest -q` 113 passed + 2 skipped、lifecycle 6、Vitest 46、Playwright 24（含 delivery D06 与 guide D06）。
- [x] 生产已部署：Pages 与 Render 均为 `854b527`；`/api/v1/health` 为 ok/ready/revision 0005。
- [x] 生产导航：280 节点 / 584 边 / 560 可通行 / 24 静态入口；`/api/v1/guide` 6 站。
- [x] D05 默认起点 `nav-grid-1-0`、目标 `nav-assembly`、实测路径 1006.41m。
- [x] 公网验收：`pnpm test:cloud` 1 passed（46.3s，访客只读、管理员写、六模块、重置）。
- [x] 已知 C 置信度来源：16 栋背景楼无单栋正面照，轮廓与入口由航拍、2020 官方平面图和同类型立面推断，置信度 C。
- [x] 性能证据边界：本机 AMD Radeon D3D11 60.67 fps；CI 使用 SwiftShader 仅作软件参考，不设 fps 硬断言。

## 9. 生产发布与公网验收（2026-12-07）

| 项目             | 结果                                                                                                                                                 |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 合并             | PR [#9](https://github.com/Strange-Men/CampusTwin/pull/9) 16 commits 合并为 `main` `854b527`                                                         |
| 标签             | `v0.9.0` 注释标签已推送，指向 `854b527`                                                                                                              |
| Cloudflare Pages | 生产分支 `main` 自动部署 `854b527`；`https://campustwin-4t8.pages.dev` 返回 200，生产 `EmergencyCenter` 分包包含“临时阻断通道 / 显示全部通道”M8 逻辑 |
| Render           | 手动部署 `dep-dcb6rd40916s73dv91r0` 成功（38.8s），SOURCE `854b527`；启动继续执行 `alembic upgrade head` 与非破坏 Seed，无 schema 变更               |
| 生产健康         | `/api/v1/health` → `status=ok`、`database=ready`、`revision=0005`、`source=simulator`                                                                |
| 生产导航         | `/api/v1/navigation` → 280 节点 / 584 边 / 560 可通行 / 24 个 `ent-*` 静态入口                                                                       |
| 导览             | `/api/v1/guide` → 6 站，站点节点为 `nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`                                 |
| D05              | 管理员触发 D05：`outcome=reachable`，路径 1006.41m，9 个节点；随后重置，`/api/v1/emergencies` 为 0                                                   |
| 公网验收         | `pnpm test:cloud` 生产 Pages/API：1 passed（46.3s）；覆盖访客只读、管理员写、六模块与 reset                                                          |

生产数据口径：M7 的 20 节点 / 46 边是 M8 本地导航集的子集；Render 启动 Seed 增量补齐 260 节点与 538 条边，没有删除或重写 M7 生产记录。M8 仍不新增 Building、不做 Alembic 迁移，0001—0005 未改写。D05 的 664.8m → 1006.41m 是 30 栋 footprint 穿模校验后的必要绕行，规则、默认起点、集合点与历史边 ID 未变。
