PR 标题：`feat(m8): detailed campus massing and entrance-level navigation`

## M8 精细校园建模与入口级路网

- 分支：`codex/m8-detailed-campus`（基于 `main` `79e5cac`）
- 版本：0.9.0；无数据库 schema 变更、无 Alembic 迁移、不新增 Building 记录
- 公网部署不在本 PR 范围；未合并 `main`

### 数据口径

- `data/campus/m8/buildings.json`：30 栋 footprint、层数、高度、tier（业务 6 / 建筑地标 8 / 背景 16）、立面、屋顶、入口、参考 ID 与置信度。
- `data/campus/m8/references.json`：77 条公开来源；30/30 栋至少 1 个航拍/全景/街景来源；14/14 栋重点建筑至少 2 个独立来源；16/16 栋背景有航拍/全景来源；只登记 URL，不打包原图。
- `scripts/build-campus-layout.py` 是唯一生成器，输出 `campus-buildings.json`、`building-references.json`、`entrances.csv`、`roads.geojson`、`campus.geojson`、`transform.json`、`buildings.csv`、`campus-layout.json` 与 `backend/app/data/campus-navigation.json`；`--check` 语义比对提交产物。

### 迁移兼容

- 6 个业务入口 ID 保持 `nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`；仅当数据库仍精确等于 M7 坐标时升级，人工调整坐标保留。
- 24 个静态入口为 `ent-{building_id}`，`building_id=null`；不新增 Building 记录、不新增数据库列、不做 Alembic 迁移。
- 历史 `edge-nav-*-assembly` 6 条边 ID 保留为不可通行记录；D05 默认起点 `nav-grid-1-0`、3 个集合点、D01—D06 规则与风险半径口径不变。
- 因新校验 30 栋 footprint，D05 默认路径绕开第二教学楼/中专楼/办公楼组，示意距离由 664.8m 变为约 1006.4m；这是安全校验后的必要绕行。

### 30 个入口与导航图

- 280 节点（228 道路采样、30 入口、19 路口、3 校门） / 584 条有向边（560 可通行、24 历史/停用）。
- 30/30 入口从至少一个校门可达；6 个业务入口从三个校门可达。
- 任意可通行边不穿 30 栋 footprint、东湖或西湖。
- 前端导航统一读取 `/api/v1/navigation`；`campus-layout.json` 已删除 navigation 字段；`EmergencyCenter` 起点过滤 `ent-` 与 `road-`。

### 三维实现

- 6 栋业务楼最高 Detail；8 栋建筑地标 LOD2；16 栋背景 LOD1.5；南门、东湖、西湖、田径场 4 个场景地标单独增强。
- 新增 `ProceduralBuilding`、`ProceduralBatch`、`EntranceLayer`、`SceneProbe`、`buildingGeometry`；`BuildingModel` 改为 footprint polygon 外壳，API 继续提供状态、容量、告警和设备。
- 30 个入口地面环/台阶；14 栋重点建筑门廊、立柱、入口标签；16 栋背景轻量入口环。
- 新增“入口视角”相机预设；`ReplicaNotes` 更新分层、入口级路网、参考来源和免责声明。

### 测试结果

| 命令                                            | 结果                                                                                                                                  |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `python scripts/build-campus-layout.py --check` | 通过                                                                                                                                  |
| `python scripts/manage.py check`                | 退出码 0：Ruff/mypy、后端 113 通过 + 2 项 PG 专属跳过、lifecycle 6、ESLint 0 error、tsc、Vitest 41、生产构建、Prettier、Playwright 22 |
| `python scripts/manage.py openapi --test`       | 退出码 0                                                                                                                              |
| `python scripts/manage.py verify-runtime`       | 通过（冻结 Node 22.22.0）                                                                                                             |
| `python scripts/manage.py verify-compose`       | 通过；Compose 基线 280 节点 / 584 边；22 项浏览器通过                                                                                 |
| 后端 `pytest -q`                                | 113 passed, 2 skipped                                                                                                                 |
| 前端 `vitest run`                               | 41 passed                                                                                                                             |
| Playwright                                      | 22 passed（含新增 M8 2 项）                                                                                                           |

### 截图路径

- `docs/screenshots/m8/00-overview-1920.png`
- `docs/screenshots/m8/01-library-entrance-1920.png`
- `docs/screenshots/m8/02-guide-south-axis-1920.png`
- `docs/screenshots/m8/03-emergency-route-1920.png`
- `docs/screenshots/m8/04-replica-notes-1920.png`
- `docs/screenshots/m8/performance.json`
- 说明：`docs/screenshots/m8/README.md`；完整报告：`docs/M8-REPORT.md`

### 未验证项 / 风险

- **未部署生产、未合并 `main`**；PR 与远程 CI 结果以实际运行记录为准。
- 性能为 **Vite 开发服务器 + Chromium SwiftShader 软件光栅化** 实测：233 draw calls、137,756 triangles、1.5s 相机过渡 14.67 fps、console error 0；**未测硬件 GPU/生产帧率**，14.67 fps 未达到 1080p ≥30 fps 目标，不能外推。
- 16 栋背景建筑多数没有单栋正面照，轮廓/入口为航拍、平面图和道路朝向推断，置信度 C。
- 未做室内、BIM、照片级贴图、测绘级点云；建筑高度与 footprint 为公开资料近似。
- 已交付迁移 0001—0005 未改写；M8 无 schema 变更。

🤖 Generated with [Claude Code](https://claude.com/claude-code)
