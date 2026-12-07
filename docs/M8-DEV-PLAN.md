# M8 开发实施方案

状态：**开发方案，未开工**（2026-12-04）。需求与建模口径见 [M8-PLAN.md](M8-PLAN.md)；本文只定义工程实现、任务拆分和验收。

## 1. 目标与边界

- 30 栋建筑全部可辨识；6 栋业务楼最高 Detail；8 栋建筑地标 LOD2；16 栋背景 LOD1.5；南门、东湖、西湖、田径场作为场景地标单独增强。
- 30 栋全部有入口节点，A\* 终点到入口，路径不穿建筑、东湖或西湖。
- 参考照片由公开网络检索，不依赖用户提供；不把原图打包进仓库。
- 不做室内、BIM、照片级贴图、测绘级点云、30 栋全 LOD3。

## 2. 工程架构

### 2.1 单一数据源

新增 M8 编目数据：

- `data/campus/m8/buildings.json`：30 栋的 footprint、层数、高度、LOD 分级、立面参数、入口坐标和参考图 ID。
- `data/campus/m8/references.json`：30 栋照片来源矩阵，记录 URL、标题、视角、参考等级和置信度。
- `data/campus/m8/navigation.json`：路口、校门和连接关系；30 个建筑入口节点由构建脚本按 `buildings.json` 自动并入。

`scripts/build-campus-layout.py` 读取以上文件，统一生成：

- `data/campus/derived/campus-buildings.json`
- `data/campus/derived/entrances.csv`
- `data/campus/derived/roads.geojson`
- `frontend/public/campus/campus-layout.json`
- `backend/app/data/campus-navigation.json`

后端 `seed.py` 只读 `backend/app/data/campus-navigation.json`，前端只读 `campus-layout.json`；不再在 `build-campus-layout.py` 和 `seed.py` 各维护一份导航数组。构建脚本增加 `--check`，CI 重新生成到临时目录并比对，发现漂移直接失败。

### 2.2 导航 ID 与后端兼容

- **保留** 6 栋业务楼现有入口 ID：`nav-library`、`nav-teaching`、`nav-lab`、`nav-sports`、`nav-canteen`、`nav-dorm`；只修正坐标，不改 ID。
- **新增** 24 栋静态建筑入口 `ent-{building_id}`，`building_id` 保持 `NULL`，不往 `buildings` 表新增记录，避免把背景楼变成业务对象。
- `/api/v1/navigation` 会新增 24 个入口节点和若干路口；`GuideService` 仍只把 `building_id` 非空的 6 栋业务楼作为导览站点，静态入口只参与图连通和前端展示。
- `EmergencyCenter` 的“导航起点”下拉过滤掉 `ent-` 前缀，避免把静态入口当成火灾事件起点；D05 的默认起点 `nav-grid-1-0`、3 个集合点和 6 条历史边 ID 不变。
- 无数据库 schema 变更；`seed` 是增量写入。为把 6 栋业务入口从 M7 坐标升级到 M8 坐标，在 seed 中增加精确匹配的 `M7_ENTRANCE_POSITIONS` 映射，只更新仍停在 M7 值的节点，人工改过的坐标保留。
- 逐边校验放在构建脚本：对 30 栋 footprint 和两湖做线段相交，不使用后端 6 栋建筑的近似矩形校验替代。

### 2.3 前端渲染

- `frontend/src/campus/layout.ts` 增加 `lod_tier`、`entrance`、`facade`、`roof`、`reference_ids` 等类型；删除 `layout.navigation`（导航以 API 图为准）。
- 新增 `ProceduralBuilding.tsx`：按 footprint 多边形拉伸，按 LOD 分级生成楼层带、窗带、屋顶、雨棚和标识；窗和楼层带使用 instanced mesh，不逐窗建 mesh，不使用照片贴图。
- `StaticBuilding.tsx` 改为轻量包装或由 `ProceduralBuilding` 取代；16 栋背景只生成 LOD1.5 体量和窗带，8 栋地标叠加 LOD2 立面与入口。
- `BuildingModel.tsx` 改为读取对应 layout feature 的 polygon 作为 6 栋业务楼外壳，API 继续提供名称、状态、容量、告警和设备；保留选中环、状态灯带和设备点位。
- 新增 `EntranceLayer.tsx`：30 个入口画门廊/台阶/入口环；14 栋重点建筑显示入口标签，16 栋背景只显示轻量标记。
- `CampusLabels.tsx` 改为 6 业务 + 8 建筑地标 + 4 场景地标；`ReplicaNotes.tsx` 更新分层说明、照片来源和“示意复刻”声明。
- `CameraRig.tsx` 保持现有预设，新增“入口视角”预设时以 entrance 坐标为目标，不改变现有南门/图书馆/田径场预设。

## 3. 数据契约

`buildings.json` 每栋建筑至少包含：

```json
{
  "id": "teaching-2",
  "name": "第二教学楼",
  "tier": "landmark",
  "business_id": "",
  "polygon_px": [
    [1373, 3141],
    [1907, 3141],
    [1907, 3509],
    [1373, 3509]
  ],
  "floors": 5,
  "height_m": 20,
  "height_source": "公开资料近似",
  "facade": {
    "style": "banded",
    "base_color": "#a9bcc1",
    "window_color": "#325e75",
    "window_rows": 5
  },
  "roof": "flat",
  "entrance_px": [1640, 3141],
  "entrance_source": "photo",
  "reference_ids": ["ref-teaching-2-front", "ref-campus-aerial"],
  "confidence": "B"
}
```

`references.json` 每条参考至少包含 `id`、`building_id`、`url`、`title`、`view`、`source_type`、`reference_level`、`captured_at`、`confidence`、`rights_note`。不存二进制图片。

## 4. 任务拆分

### M8.1 数据与图（第一批）

- 建立 30 栋 `buildings.json` 和 `references.json`；完成公开照片来源矩阵。
- 把现有 FEATURES 的静态建筑迁移到 `buildings.json`，补齐 footprint、层数、高度、入口和立面参数。
- 抽出 `navigation.json`，由构建脚本生成 `backend/app/data/campus-navigation.json`。
- 修改 `seed.py`：读统一图文件、增加 24 个静态入口、增加 M7 坐标升级映射。
- 更新 `build-campus-layout.py`：30 入口、参考覆盖、30 栋无穿模、全图连通、`--check` 漂移校验。
- 退出条件：30/30 参考覆盖；14 栋重点 ≥2 个来源；30/30 入口可达；不穿任何建筑和双湖；`/api/v1/navigation` 含 30 个建筑入口。

### M8.2 通用外壳与 LOD1.5（第二批）

- 新增 `ProceduralBuilding`，完成 30 栋统一体量、层带、窗带和基色。
- `CampusScene` 接入 30 栋；6 栋业务楼仍由 `BuildingModel` 覆盖 API 数据。
- `CampusLabels` 改为 6 业务 + 8 建筑地标 + 4 场景地标。
- 退出条件：30 栋可见，无 console error；16 栋背景具备 LOD1.5；现有业务选择、告警、设备点位不回归。

### M8.3 14 栋 LOD2 与 6 栋业务精模（第三批）

- 8 栋建筑地标叠加 LOD2：入口、雨棚、屋顶形态、主要立面分段和可读名称。
- 6 栋业务楼改用 footprint 外壳，叠加门窗分段、屋顶、雨棚、标识和状态灯带；设备点位保持原 API 映射。
- 新增 `EntranceLayer`，30 个入口全部可视化；14 栋重点入口带标签。
- 退出条件：14 栋 LOD2、6 栋最高 Detail；建筑名称/ID/容量与 M7 一致；截图对比通过。

### M8.4 导航、界面与发布（第四批）

- `EmergencyCenter` 过滤静态入口；A\* 终点到业务入口；D05 回归。
- 更新 `ReplicaNotes`、帮助文案、相机预设和入口视角。
- 补 M8 截图、性能记录、`docs/M8-REPORT.md`、`PROGRESS.md`、`CHANGELOG.md`。
- 执行完整门禁并部署 Render/Pages。
- 退出条件：公网 30 栋可见、6 栋业务可查询、导览 6 站可达入口、D05 正常、登录正常。

## 5. 测试与验收

- **构建脚本**：`python scripts/build-campus-layout.py --check`；30 栋、30 入口、14 重点参考覆盖、无穿模、全图连通、ID 唯一。
- **后端**：导航节点数量与 30 入口断言；6 个业务入口 ID 不变；静态入口 `building_id=null`；所有节点到集合点可达；D05 历史边 ID 和默认路线不变；GuideService 仍为 6 站。
- **前端**：layout schema 单测；30 栋渲染快照；6 业务可选；30 入口标记；8 建筑地标 + 4 场景标签；1920×1080 无 console error。
- **性能**：记录实测 draw calls、triangles、帧率；以 M7 同机同场景为基线，draw calls/triangles 不超过 1.5 倍，1080p 交互不低于 30 fps；超标时先降级 16 栋背景层，不牺牲 14 栋重点。
- **门禁**：`manage.py check`、OpenAPI、`verify-runtime`、`verify-compose`、CI 全通过。
- **生产**：`/api/v1/health`、`/api/v1/navigation`、`/api/v1/guide`、`/api/v1/snapshot`、登录和页面截图复核。

## 6. 发布与回滚

- 无 schema 迁移。Render 启动时增量 seed 新增静态入口节点和图边；Pages 继续生产分支 `main` 自动部署。
- 回滚代码不会删除已新增的静态入口节点；它们没有业务数据、不是导览站点，旧版本仍可运行。若图有问题，优先禁用新增边或回退构建产物，不直接删生产节点。
- 4 个批次独立提交、独立验收；每批完成后再进入下一批，不把数据、建模、导航和发布揉成一个提交。

## 7. 主要风险

- 官网图片混有西城校区，必须按标题/页面上下文和航拍交叉核对；无源转发图不作为验收依据。
- 部分背景楼没有单栋正面照，只能用航拍/地图近似，界面保留置信度和“示意复刻”声明。
- 30 栋程序化立面可能抬高 draw call；必须用 instancing、按 LOD 合并几何，并以实测数据决定是否降级。
- 统一图文件若未纳入 CI `--check`，前后端容易再次漂移；这是 M8.1 的硬门槛。
