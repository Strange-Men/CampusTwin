PR 标题：`feat(m8): detailed campus massing and entrance-level navigation`

## M8 精细校园建模与入口级路网

- 分支：`codex/m8-detailed-campus`（基于 `main` `79e5cac`）
- 版本：0.9.0；无数据库 schema 变更、无 Alembic 迁移、不新增 Building 记录
- PR [#9](https://github.com/Strange-Men/CampusTwin/pull/9) 已合并 `main` `854b527`；标签 `v0.9.0` 已推送；公网部署见 [CLOUD-DEPLOYMENT.md](CLOUD-DEPLOYMENT.md)

### 数据口径

- `data/campus/m8/buildings.json`：30 栋 footprint、层数、高度、tier（业务 6 / 建筑地标 8 / 背景 16）、立面、屋顶、入口、参考 ID 与置信度。
- `data/campus/m8/references.json`：77 条公开来源；30/30 栋至少 1 个航拍/全景/街景来源；14/14 栋重点建筑至少 2 个独立来源；16/16 栋背景有航拍/全景来源；只登记 URL，不打包原图。
- `scripts/build-campus-layout.py` 是唯一生成器，输出 `campus-buildings.json`、`building-references.json`、`entrances.csv`、`roads.geojson`、`campus.geojson`、`transform.json`、`buildings.csv`、`campus-layout.json` 与 `backend/app/data/campus-navigation.json`；`--check` 语义比对提交产物。

### 迁移兼容

- 6 个业务入口 ID 保持 `nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`；仅当数据库仍精确等于 M7 坐标时升级，人工调整坐标保留。
- 24 个静态入口为 `ent-{building_id}`，`building_id=null`；不新增 Building 记录、不新增数据库列、不做 Alembic 迁移。
- 历史 `edge-nav-*-assembly` 6 条边 ID 保留为不可通行记录；D05 默认起点 `nav-grid-1-0`、3 个集合点、D01—D06 规则与风险半径口径不变。
- 因新校验 30 栋 footprint，D05 默认路径绕开第二教学楼/中专楼/办公楼组，示意距离由 664.8m 变为约 1006.4m；这是安全校验后的必要绕行，不是规则回归。

### 30 个入口与导航图

- 280 节点（228 道路采样、30 入口、19 路口、3 校门） / 584 条有向边（560 可通行、24 历史/停用）。
- 30/30 入口从至少一个校门可达；6 个业务入口可从三个校门可达。
- 任意可通行边不穿 30 栋 footprint、东湖或西湖。
- 前端导航统一读取 `/api/v1/navigation`；`campus-layout.json` 已删除 navigation 字段；`EmergencyCenter` 起点过滤 `ent-` 与 `road-`。

### 三维与应急 UI

- 6 栋业务楼最高 Detail；8 栋建筑地标 LOD2；16 栋背景 LOD1.5；南门、东湖、西湖、田径场 4 个场景地标单独增强。
- 新增 `ProceduralBuilding`、`ProceduralBatch`、`EntranceLayer`、`SceneProbe`、`buildingGeometry`；`BuildingModel` 改为 footprint polygon 外壳，API 继续提供状态、容量、告警和设备。
- 30 个入口地面环/台阶；14 栋重点建筑门廊、立柱、入口标签；16 栋背景轻量入口环。
- 新增“入口视角”相机预设；`ReplicaNotes` 更新分层、入口级路网、参考来源和免责声明。
- 临时阻断通道默认只列事件建筑入口/当前起点/目标集合点直接相邻的可通行边；“显示全部通道”切换后展示全部 accessible 边，实时计数“周边 N 条 / 全部通道 M 条”；Select 支持搜索，已选 blocked ID 不因过滤丢失，切换事件建筑清空并提示。
- 低风险视觉收口：总览标签缩小、入口相机后移/侧偏；新增 `favicon.svg` 消除生产预览 favicon 404。

### 收口修复（2026-12-07）

远程 CI [run 47747583653](https://github.com/Strange-Men/CampusTwin/actions/runs/47747583653)（HEAD `47dfe5d`）曾失败：postgres 成功，verify 在 Playwright 阶段 22 passed / 2 failed。本轮按根因修复，不重跑绕过、不放宽断言：

- `delivery.spec.ts` D06：暂停漫游后 `data-camera-state` 永久 moving。`CameraRig` 现在在 `tourStatus=paused` 时清除在途 Motion、清 hold 并 invalidate；暂停态下显式相机命令立即生效，恢复漫游由 `resumeTour` 重新发起过渡。D06 改为在首次过渡进行中暂停，直接覆盖该回归。
- `guide.spec.ts` D06：moving 断言与位置采样之间的跨帧竞态。改用 MutationObserver 在 state 首次变为 moving 的同一次变更中记录位置，再与 idle 后位置比较；保留 focused/top 与 inMotion 双断言，慢渲染用例共用采样。
- `SceneProbe`：renderer 字符串与 30 栋/LOD/入口/标签计数只按 layout/graph/context 计算一次，`data-render-stats` 仅在变化时写入；`data-renderer` 与 30/14/16/30/12 口径不变。
- 相机过渡至少渲染一帧中间帧，慢渲染下不直接跳站；过渡仍按 1.7s wall time 完成。

修复后：完整 Playwright 24/24（含 delivery D06 与 guide D06），本地五项门禁全部通过，最终 push CI [run 47766845821](https://github.com/Strange-Men/CampusTwin/actions/runs/47766845821)（HEAD `63d952c`）与 PR CI [run 47772476844](https://github.com/Strange-Men/CampusTwin/actions/runs/47772476844) 的 postgres/verify 均 success。

### 测试结果

| 命令                                            | 结果                                                                                                                                                     |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python scripts/build-campus-layout.py --check` | 通过                                                                                                                                                     |
| `python scripts/manage.py check`                | 2026-12-07 收口复跑退出码 0：Ruff/mypy、后端 113 通过 + 2 项 PG 专属跳过、lifecycle 6、ESLint 0 error、tsc、Vitest 46、生产构建、Prettier、Playwright 24 |
| `python scripts/manage.py openapi --test`       | 退出码 0                                                                                                                                                 |
| `python scripts/manage.py verify-runtime`       | 通过（冻结 Node 22.22.0）                                                                                                                                |
| `python scripts/manage.py verify-compose`       | 通过；Compose 基线 280 节点 / 584 边；24 项浏览器通过                                                                                                    |
| 后端 `pytest -q`                                | 113 passed, 2 skipped                                                                                                                                    |
| 前端 `vitest run`                               | 46 passed（新增 blockedEdges 5 项）                                                                                                                      |
| Playwright                                      | 24 passed（M8 2 项 + 临时阻断过滤 2 项，含 delivery D06 与 guide D06）                                                                                   |

### 硬件 GPU 性能

- 环境：本机硬件加速 Chrome（非无头）、生产构建 `vite preview`、FastAPI test seed 25、1920×1080。
- Renderer：`ANGLE (AMD, AMD Radeon (TM) Graphics (0x00001900) Direct3D11 vs_5_0 ps_5_0, D3D11)`。
- 1.5s 相机过渡：**60.67 fps**；233 draw calls；137,756 triangles；console error 0。
- 结论：本机 AMD Radeon D3D11 达到 1080p ≥30 fps；未在 Render Free、其他显卡或其他机器验证，不外推。
- SwiftShader 14.67 fps 仅作软件参考（`performance.json`，status=unverified）；CI 的 Playwright 使用 Chromium SwiftShader，只做功能与稳定性回归，未增加 fps 硬断言，软件帧率不等同硬件结论。

### 截图路径

- `docs/screenshots/m8/00-overview-1920.png`
- `docs/screenshots/m8/01-library-entrance-1920.png`
- `docs/screenshots/m8/02-guide-south-axis-1920.png`
- `docs/screenshots/m8/03-emergency-route-1920.png`
- `docs/screenshots/m8/04-replica-notes-1920.png`
- `docs/screenshots/m8/05-emergency-blocked-filter-1920.png`
- `docs/screenshots/m8/performance-gpu.json`
- `docs/screenshots/m8/performance.json`（SwiftShader 参考）
- 说明：`docs/screenshots/m8/README.md`；完整报告：`docs/M8-REPORT.md`

### 验收清单

- [x] 远程 CI postgres/verify 均 success：最终 push [run 47766845821](https://github.com/Strange-Men/CampusTwin/actions/runs/47766845821)，PR [run 47772476844](https://github.com/Strange-Men/CampusTwin/actions/runs/47772476844)（HEAD `63d952c`）。
- [x] 本地与 CI 测试：后端 113 passed + 2 skipped、lifecycle 6、Vitest 46、Playwright 24（含 delivery D06 与 guide D06）。
- [x] PR #9 已创建、5/5 checks 通过；合并为 `main` `854b527`，标签 `v0.9.0` 已推送。
- [x] Pages 与 Render 均已部署 `854b527`；生产导航 280 节点 / 584 边 / 560 可通行 / 24 静态入口。
- [x] D05 默认起点 `nav-grid-1-0`、目标 `nav-assembly`、实测 1006.41m；30 栋 / 30 入口；探针 30/14/16/30/12 不变。
- [x] 公网 `pnpm test:cloud` 1 passed（46.3s，访客只读、管理员写、六模块、reset）。
- [x] 已知风险：D05 绕行为穿模校验后的必要变化；16 栋背景楼置信度 C；硬件 GPU 仅本机验证。

### 未验证项 / 风险

- 硬件 GPU 仅本机复测；未在 Render Free、其他显卡或其他机器验证。SwiftShader 14.67 fps 只作软件参考，不能宣称 30fps 达标。
- 16 栋背景建筑多数没有单栋正面照，轮廓/入口为航拍、平面图和道路朝向推断，置信度 C。
- 未做室内、BIM、照片级贴图、测绘级点云；建筑高度与 footprint 为公开资料近似。
- 已交付迁移 0001—0005 未改写；M8 无 schema 变更。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
