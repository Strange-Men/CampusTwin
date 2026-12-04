# M8 精细校园建模与入口级路网报告

状态：**开发完成，分支已推送，PR 未创建（认证不可用），未部署**（2026-12-04）。开发分支 `codex/m8-detailed-campus`，基于 `main` `79e5cac`，已推送 `origin`。本机 GitHub CLI 未登录，按约定不伪造 PR；创建链接 https://github.com/Strange-Men/CampusTwin/compare/main...codex/m8-detailed-campus?expand=1 ，PR 正文见 [M8-PR-BODY.md](M8-PR-BODY.md)。本阶段**未部署生产、未合并 `main`**；公网截图、Render/Cloudflare 部署与标签发布不在本阶段范围。需求见 [M8 方案](M8-PLAN.md) 与 [M8 开发实施方案](M8-DEV-PLAN.md)。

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
- `CampusLabels`：6 业务（API）+ 8 建筑地标 + 4 场景地标，共 18 个主标签，无重复；`SceneProbe` 输出建筑/入口/LOD 计数与 renderer 统计。
- 入口视角：相机以入口为靶点，向建筑外侧 30m、侧偏 8m、高 14m 取景；树木散布避开入口 9m 半径。

实测性能（**Vite 开发服务器 + Chromium SwiftShader 软件光栅化**，1920×1080，demo seed 25）：

| 指标                                   | 实测                   |
| -------------------------------------- | ---------------------- |
| draw calls                             | 233                    |
| triangles                              | 137,756                |
| 帧率（1.5s 相机过渡平均）              | 14.67 fps              |
| 页面 console error                     | 0                      |
| 建筑 / LOD2 / LOD1.5 / 入口 / 布局标签 | 30 / 14 / 16 / 30 / 12 |

**性能结论边界：** 以上是 SwiftShader 软件渲染实测，不是硬件 GPU、生产构建或 Render 环境结论；14.67 fps 未达到 M8-DEV-PLAN 的 1080p ≥30 fps 目标，本报告不宣称硬件帧率达标。M7 同机基线未在本轮重测，因此不宣称“≤1.5 倍”已满足。已做的优化是背景合并几何/实例化、背景连续窗带和删除道路中心线额外 mesh。

## 5. 测试与验证

| 命令                                            | 结果                                                                                                                                                                         |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python scripts/build-campus-layout.py --check` | 通过；临时目录重建后与提交产物一致（JSON 语义比对，CSV 文本比对）                                                                                                            |
| `python scripts/manage.py check`                | 全部步骤完成：Ruff/mypy、后端 113 通过 + 2 项 PG 专属跳过、lifecycle 6、ESLint（0 error，1 个 Fast Refresh warning）、tsc、Vitest 41、生产构建、Prettier、Playwright 22 通过 |
| `python scripts/manage.py openapi --test`       | 退出码 0；`docs/openapi.json` 仅版本元数据随 0.9.0 更新                                                                                                                      |
| `python scripts/manage.py verify-runtime`       | 通过；使用冻结 Node 22.22.0；own start/stop、API restart、同页 SSE 恢复、持久化与 reset                                                                                      |
| `python scripts/manage.py verify-compose`       | 通过；Compose 生产预览 22 项浏览器通过；基线 280 导航节点 / 584 边、revision 0005、外键 0 错误；重启/卷持久化/reset 通过                                                     |
| 后端 `pytest -q`                                | 113 passed, 2 skipped                                                                                                                                                        |
| 前端 `vitest run`                               | 41 passed                                                                                                                                                                    |
| Playwright                                      | 22 passed（新增 M8 2 项：30 栋/30 入口/入口视角；D05 起点过滤）                                                                                                              |

新增测试：

- `backend/tests/campus_geometry.py`：读取提交产物，校验可通行边不穿 30 栋 footprint 与水体。
- `backend/tests/test_emergencies.py`：导航节点数、30 入口、24 静态入口 null、6 业务入口 ID、三校门可达、历史边 ID、M7 入口升级与人工坐标保留、D05 第一跳。
- `backend/tests/test_guide.py`：导览仍为 6 站，站点节点等于 6 个业务入口，静态入口不进入导览。
- `frontend/src/campus/layout.test.ts`：30 栋 6/8/16、14 LOD2、30 入口、节点标记 2m 内、无 navigation 字段、12 个非业务标签、历史边 ID。
- `tests/m8.spec.ts`：场景统计、入口视角、D05 起点下拉过滤静态入口。

## 6. 截图与证据

- `docs/screenshots/m8/00-overview-1920.png`：1920×1080 总览，30 栋与入口标签。
- `docs/screenshots/m8/01-library-entrance-1920.png`：图书馆入口视角，门廊/台阶/入口标签。
- `docs/screenshots/m8/02-guide-south-axis-1920.png`：导览页南门轴线，6 站面板。
- `docs/screenshots/m8/03-emergency-route-1920.png`：D05 默认路径与风险快照。
- `docs/screenshots/m8/04-replica-notes-1920.png`：M8 复刻说明与来源表。
- `docs/screenshots/m8/performance.json`：上述 SwiftShader 实测统计与 console error。
- `frontend/public/campus/m8-overview.png`：复刻说明弹窗使用的 M8 总览图。
- 说明见 [screenshots/m8/README.md](screenshots/m8/README.md)。

## 7. 未完成、未验证与风险

- **未部署生产、未合并 `main`**；分支已推送，但 PR 未创建（本机 GitHub CLI 未认证）。远程 CI 中提交 `5255120`、`20d971e` 均已通过（[run 47343493054](https://github.com/Strange-Men/CampusTwin/actions/runs/47343493054)、[run 47346551705](https://github.com/Strange-Men/CampusTwin/actions/runs/47346551705)）；最新文档提交 `8bf941d` 的 run 47348744924 在报告时仍 in_progress，不预先宣称其通过。
- **未测硬件 GPU 帧率**；SwiftShader 实测 14.67 fps，低于 30 fps 目标，不能外推到真实显卡或生产环境。
- **16 栋背景建筑**多数没有单栋正面照，轮廓/入口为航拍、平面图和道路朝向推断，置信度 C；不得把推断写成实测。
- 参考图只登记公开 URL，不随仓库分发；公开图片版权与来源稳定性仍需在结题材料中保留声明。
- 未做室内、BIM、照片级贴图、测绘级点云；建筑高度与 footprint 为公开资料近似。
- D05 默认路径因新增 30 栋穿模校验而绕行，长度从 664.8m 变为约 1006.4m；规则、默认起点/集合点和历史边 ID 未变。
- 已交付迁移 0001—0005 未改写；M8 无 schema 变更，因此没有新增迁移。
