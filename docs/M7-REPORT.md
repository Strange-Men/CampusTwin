# M7 校园示意复刻报告

- 分支：`codex/m7-campus-replica`，从 `codex/m6-cloud-deployment` HEAD `15a6924` 切出（M6 未合并，`main` 仍为 `772abe3`）。
- 范围：数据、场景、导航坐标与文档。不新增业务模块、不改 D01—D06 业务规则、不新增表、不改已交付迁移，迁移头仍为 `0005`。
- 声明：本阶段产出为**展示级示意复刻，非测绘成果**，不得用于工程、导航或消防用途。
- PR：[#8](https://github.com/Strange-Men/CampusTwin/pull/8)，base 为 `codex/m6-cloud-deployment`（M6 未合并，故不以 `main` 为 base）。
- 生产状态（2026-12-04）：已合并 `main` `ec214ee`，标签 `v0.8.0`；Pages 生产分支与 Render 服务均已切 `main`，生产部署成功，公网 `https://campustwin-4t8.pages.dev`。生产 Neon 数据已从 M6 一次性对齐为 20 节点/46 边与 M7 六栋名称；本次未重跑完整公网六场景。

## 1. 完成项

### 1.1 数据落盘（M7.0/M7.1）

- `data/campus/raw/`：12 项公开资料的 HTML/图片/航拍，已加入 `.gitignore`，只在本机参考。
- `data/campus/sources.json`：12 条来源（id、url、title、retrieved_at、kind、license_note、used_for、local_path、status），其中 S7 被站点拒绝（HTTP 444），S4 只取得页面元数据、S11 的 PDF 附件未解析。
- `data/campus/derived/campus.geojson`：WGS84 FeatureCollection，41 个 Feature（39 个校园要素 + 校园边界 + 道路多线），properties 含 `id/name/kind/source_id/confidence/floors/height_m/business_id`。
- `data/campus/derived/buildings.csv`：33 行（30 个建筑体块 + 3 个球场；校门与水面只进 GeoJSON），含 id、name、category、business_id、floors、height_m、x、z、width、depth、rotation、source_id、confidence。
- `data/campus/derived/transform.json`：像素↔米变换、控制点与两项面积校验。
- `frontend/public/campus/campus-layout.json`：地面/道路/水系/绿地/运动场、静态体块、标签、相机预设与导航图，供三维静态层直接读取。
- `scripts/build-campus-layout.py`：单一可复现来源，内置几何校验（导航边不穿 6 栋业务建筑与东湖/西湖、全图连通、节点数 15—20）。

要素构成：6 栋业务建筑 + 24 个静态建筑体块 + 3 个球场（田径场/篮球场/运动场）+ 2 个湖 + 1 个泳池 + 3 个校门 = 39；其中 8 个地标（南门、第二教学楼、科技楼、科技会堂、综合办公楼、东湖、西湖、田径场）带标签。

### 1.2 三维复刻（M7.2）

- 新增 `CampusBase.tsx`（地面、边界、道路、水系、运动场）、`StaticBuilding.tsx`（Polygon 拉伸低模）、`CampusLabels.tsx`（6 业务 + 8 地标标签，纹理按名称生成一次）。
- 保留 `BuildingModel` 渲染 6 栋业务建筑；`CampusScene` 的选择、状态、告警与路线交互未重写，只增加静态层挂载。
- 新增 3 个相机预设：南门轴线、图书馆—西湖、田径场—东区宿舍，接入既有 `CameraRig` 与视角下拉框，自由漫游、方向键与 Escape 中断不变。
- 未引入新依赖、未下载外部 3D 模型；原始图片不进构建。

### 1.3 业务对齐（M7.3）

| ID           | 名称         | x       | z      | 宽     | 深    | 高  | 层  |
| ------------ | ------------ | ------- | ------ | ------ | ----- | --- | --- |
| bld-library  | 图书馆       | -52.68  | 111.84 | 76.44  | 45.45 | 19  | 5   |
| bld-teaching | 第一教学楼   | 70.15   | 201.23 | 105.36 | 81.51 | 24  | 6   |
| bld-lab      | 学科实验楼   | 143.01  | 316.92 | 85.83  | 63.10 | 24  | 6   |
| bld-sports   | 体育馆       | 26.86   | 44.60  | 48.83  | 31.93 | 14  | 2   |
| bld-canteen  | 第一食堂     | -186.30 | 3.29   | 69.49  | 65.73 | 13  | 3   |
| bld-dorm     | 学生宿舍一区 | -79.72  | -23.95 | 83.57  | 67.61 | 23  | 7   |

- 稳定 ID、capacity、occupancy、状态、阈值、告警与能耗规则均未改；D01 `building_count` 仍为 6。
- 室外导航图 20 节点、46 条有向边、3 个集合点（南门/东门/西门）。`nav-grid-1-0` 仍为 D05 默认起点；M0 的 6 条 `edge-nav-*-assembly` ID 保留，穿越业务建筑者 `accessible=false`。
- 升级路径：仅当节点坐标仍等于 M3 旧值时，Seed 才将其移动到复刻坐标，并重算相邻边长；操作者手工调整过的坐标不覆盖。

### 1.4 演示与帮助（M7.4/M7.5）

- 页头新增“复刻说明”弹窗：声明、分层说明、复刻前后对比截图、12 条数据来源与状态。
- 新增“帮助”菜单三条：怎么选建筑、怎么看告警、哪些是示意。
- 场景工具栏与场景角标标注“示意复刻 · 非测绘成果”。

## 2. 数据来源与精度

- 主拓扑源：学校官网 2020 官渡校区平面图（S1），航拍与导视图作交叉判读（S2/S3/S5）。
- 坐标：原点取校园几何中心，+X 东、+Z 南、Y 上，1 单位 = 1 米；另存 WGS84（锚点取高德 POI 21.679490, 110.922573，位于南门附近）。
- 比例尺：`sqrt(333,333 / 9,450,874 px²) = 0.187805 m/px`，由“官渡校区约 500 亩”（S8）标定，残差 0.00%。
- 交叉校验：田径场（含足球场）按绘制椭圆计 14,888 ㎡，官方 14,619 ㎡，偏差 +1.84%（S9）。
- 图书馆体量：描图 76.4×45.5 m、5 层，与“官渡校区图书馆约 2 万㎡”（S10）量级一致。
- 置信度：6 栋业务建筑与主要地标标 B；背景体块与层数估计标 C。缩放、旋转与体量均为示意，不构成测绘精度。
- 未获取/未建模：校医院（公开平面图与导视图均未标注）、排球场与网球场（平面图只标注“篮球场”“运动场”）、2022 新生手绘地图（HTTP 444）、VR 节点截图（只取页面元数据，不批量抓取瓦片）。

## 3. 执行的命令与结果

| 命令                                                           | 结果                                                                     |
| -------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `python scripts/build-campus-layout.py`                        | 39 要素 / 30 建筑 / 20 节点 / 20 组双向连接（40 条有向边）；内置校验通过 |
| `python scripts/manage.py check`                               | 见第 5 节最终记录                                                        |
| `python scripts/manage.py openapi --test`                      | 见第 5 节最终记录                                                        |
| `backend/.venv/Scripts/python.exe -m pytest -q`                | 见第 5 节最终记录                                                        |
| `pnpm --filter frontend lint` / `typecheck` / `test` / `build` | 见第 5 节最终记录                                                        |
| Playwright 六场景回归                                          | 见第 5 节最终记录                                                        |
| `git diff --check`                                             | 无空白错误                                                               |

## 4. 截图

`docs/screenshots/m7/`，全部 1920×1080：

- `01-south-axis.png` 南门轴线
- `02-library-westlake.png` 图书馆—西湖
- `03-track-east-dorm.png` 田径场—东区宿舍
- `04-object-panel.png` 对象面板（图书馆 320/800）
- `05-emergency-route.png` 应急路线（D05，半径 30 m，664.8 m）
- `06-replica-notes.png` 复刻说明
- `00-overview.png` 总览（兼作复刻说明中的“复刻后”缩略图）

## 5. 最终门禁记录

2026-12-04 在 `codex/m7-campus-replica` 工作区（Windows 11，Node 22.22.0，pnpm 11.25.0）实际执行：

| 命令                                                           | 结果                                                                                                                                                                                                       |
| -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python scripts/manage.py check`                               | 退出码 0。Ruff check + format 通过；mypy 45 个源文件无问题；pytest 113 passed, 2 skipped；lifecycle 6 passed；ESLint、tsc、Vitest 36 passed、生产构建、Prettier 全部通过；Playwright 20 passed（3.9 分钟） |
| `python scripts/manage.py openapi --test`                      | 退出码 0，`docs/openapi.json` 仅 `info.version` 变为 0.8.0，路径与 schema 未变                                                                                                                             |
| `backend/.venv/Scripts/python.exe -m pytest -q`                | 113 passed, 2 skipped（2 项为 PostgreSQL 专属，未配置 `CAMPUS_TEST_POSTGRES_URL`）                                                                                                                         |
| `pnpm --filter frontend lint` / `typecheck` / `test` / `build` | 均通过（含在 check 内；Vitest 36、构建 3736 模块、16.85 s）                                                                                                                                                |
| Playwright 六场景回归                                          | 20 passed（smoke、safety、energy-devices、emergency、guide、delivery）                                                                                                                                     |
| `git diff --check`                                             | 无空白错误                                                                                                                                                                                                 |

Playwright 使用 SwiftShader 软件渲染，未做 GPU 帧率基准；截图与回归均在本机开发服务上完成。

## 6. 剩余风险与边界

1. 描图为人工逐点判读，背景体块与层数为估计，误差可达数米；不得作为测绘、施工或消防依据。
2. 室外导航图为示意图，只保证业务建筑、两湖与已描体块不冲突，不代表真实步行路线或无障碍条件。
3. D05 默认半径 20 m 在放大后的图书馆平面下不再覆盖其入口；演示界面默认 30 m（API 默认值与 0<r≤40 规则未变）。若用 API 默认值触发，图书馆起点不会被判定为阻断。
4. 静态层数据由 `campus-layout.json` 提供，缺失或加载失败时只显示业务建筑与标签，不伪造业务数据。
5. 未做性能承诺：静态体块为低模拉伸，标签为一次性纹理；桌面流畅性只经过本机 Playwright 实拍，未做帧率基准。
6. 原始公开图片仅本机参考，未随仓库分发；许可证归原发布方，复刻只使用自描矢量与自建截图。
