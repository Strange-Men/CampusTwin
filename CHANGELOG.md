# 变更记录

## 0.9.0 — M8 精细校园与入口级路网（2026-12-07）

- 新增 `data/campus/m8/buildings.json`：30 栋 footprint、层数、高度、tier（业务 6 / 建筑地标 8 / 背景 16）、立面参数、入口、参考 ID 与置信度；按 2020 平面图与航拍校正图书馆、学科实验楼、第二教学楼、维修与能源管理中心等轮廓，保留无法校正的 C 级近似。
- 新增 `data/campus/m8/references.json`：77 条公开来源矩阵，30/30 栋至少 1 个航拍/全景/街景来源，14 栋重点建筑至少 2 个独立来源；只登记 URL、标题、视角、等级和版权备注，不打包原图。
- 新增 `data/campus/m8/navigation.json`：路口、校门、道路中心线与连接关系；构建脚本按建筑目录自动并入 30 个入口，6 个业务入口 ID 保持 `nav-library`/`nav-teaching`/`nav-lab`/`nav-sports`/`nav-canteen`/`nav-dorm`，24 个静态入口为 `ent-{building_id}` 且 `building_id=null`。
- `scripts/build-campus-layout.py` 成为唯一生成器：输出 `campus-buildings.json`、`building-references.json`、`entrances.csv`、`roads.geojson`、`campus.geojson`、`transform.json`、`buildings.csv`、`campus-layout.json` 与 `backend/app/data/campus-navigation.json`；新增 `--check` 语义比对，提交产物漂移即失败；逐边校验 30 栋 footprint、东湖与西湖。
- 导航图扩展为 280 节点 / 584 条有向边（560 条可通行、24 条历史/停用边）；30/30 入口从至少一个校门可达，6 个业务入口可从三个校门可达；D05 默认起点 `nav-grid-1-0`、3 个集合点、6 条 `edge-nav-*-assembly` 历史边 ID 与 D01—D06 规则不变；因校验背景 footprint，默认路径绕开第二教学楼/中专楼/办公楼组，距离与 M7 不同。
- `seed.py` 改为只读 `backend/app/data/campus-navigation.json`，删除与构建脚本重复的 `NAV_NODES`/`NAV_LINKS`；按 M3/M7 精确坐标映射升级入口，人工调整坐标保留；无数据库 schema 变更、无 Alembic 迁移、不新增 Building 记录。
- 前端新增 `ProceduralBuilding`（LOD1.5/LOD2 外壳）、`ProceduralBatch`（16 栋背景合并几何与实例化层带/窗带/屋顶）、`EntranceLayer`（30 个入口门廊/台阶/入口环，14 栋重点入口标签）、`SceneProbe`（场景清单与 renderer 统计）与 `buildingGeometry` 共享工具；`BuildingModel` 改为读取 layout polygon 作为 6 栋业务楼外壳，API 继续提供状态、容量、告警与设备。
- `CampusLabels` 改为 6 业务 + 8 建筑地标 + 4 场景地标（南门、东湖、西湖、田径场），无重复标签；`ReplicaNotes` 更新分层、入口级路网、参考来源和“示意复刻”声明。
- 新增“入口视角”相机预设；`EmergencyCenter` 导航起点过滤 `ent-` 与 `road-`，静态建筑入口不能作为火灾起点；`campus-layout.json` 删除 `navigation` 字段，导航统一走 `/api/v1/navigation`。
- 应急“临时阻断通道”默认只列事件建筑入口/当前起点/目标集合点直接相邻的可通行有向边，新增“显示全部通道”开关、实时“周边 N 条 / 全部通道 M 条”计数与可搜索 Select；已选 blocked ID 不因过滤丢失，切换事件建筑清空并提示；新增 blockedEdges 纯函数单测与 2 项 Playwright 覆盖。
- 本机硬件 GPU 复测（生产构建预览、Chrome、AMD Radeon D3D11、1920×1080）为 60.67 fps、233 draw calls、137,756 triangles、0 console error；SwiftShader 14.67 fps 保留为软件参考（status=unverified），未给 CI 增加 fps 硬断言。
- 统一当前契约与需求追溯到 280 节点 / 584 条有向边；M6/M7 的 20 节点 / 46 边记录标注为历史。D05 的 664.8m→约 1006.4m 记为 30 栋 footprint 校验后的必要绕行，不写成规则回归。
- 版本元数据、OpenAPI、API 契约与 compose 基线统一为 0.9.0；实际 Compose 基线为 280 导航节点 / 584 边。
- 2026-12-07 发布：PR #9 合并 `main` `854b527`，标签 `v0.9.0` 已推送；Cloudflare Pages 与 Render 均部署 `854b527`，生产导航为 280 节点 / 584 边，公网 `pnpm test:cloud` 1 passed（46.3s）。

## 0.8.0 — M7 校园示意复刻（2026-12-04）

- 新增 `data/campus/` 公开资料清单与派生数据：`campus.geojson`（WGS84，含边界、39 个要素、道路、东湖/西湖、田径场、球场、三门）、`buildings.csv`、`transform.json`；原始参考图保留在忽略的 `data/campus/raw/`。
- 新增可复现的描图脚本 `scripts/build-campus-layout.py`：以 2020 官方平面图逐点描图、校区约 500 亩标定比例尺（残差 0.00%）、田径场 14,619㎡ 交叉校验（+1.84%），并内置“导航边不穿业务建筑与湖面、全图连通”的几何校验。
- 新增三维基座 `CampusBase`、低模拉伸 `StaticBuilding`、限量标签 `CampusLabels`；30 个建筑体块分业务/地标/背景三层，业务 6 栋仍由 API 驱动。
- 新增“南门轴线 / 图书馆—西湖 / 田径场—东区宿舍”三个相机预设并接入现有 CameraRig 与视角选择，不改变自由漫游与导览中断逻辑。
- 六栋业务建筑改用真实名称（图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、学生宿舍一区）与按底图更新的位置/体量；容量、阈值、告警与能耗规则不变，D01 仍为 6 栋。
- 室外导航图按真实道路重排为 20 节点、46 条有向边（南门/东门/西门 3 个集合点），保留 M0 证据边 ID 并在穿建筑时禁用；A\* 与风险阻断规则不变。
- 新增页头“复刻说明”弹窗与“帮助”菜单三条说明，标注“展示级示意复刻，非测绘成果”与数据来源。
- 演示界面风险半径默认由 20 调整为 30（API 默认值仍为 20，规则 0<r≤40 不变），以覆盖扩大后的图书馆入口。
- 版本元数据、OpenAPI、API 契约与验证脚本统一为 0.8.0；API 路径与 D01—D06 数据契约不变。
- M7 已合并 `main` 并推送 `v0.8.0`；Cloudflare Pages 生产分支与 Render 服务均切换 `main`，生产部署 `ec214ee` 完成（Pages 2 分 41 秒、Render 41.1 秒）。
- 生产 Neon 数据从 M6 一次性对齐 M7：6 栋建筑改名定位、20 个导航节点校正、清除 46 条旧边，最终 20 节点/46 有向边/3 条不可通行边；保留 occupancy、告警、遥测与历史记录。
- 新增 [M8 精细建模与入口级路网方案](docs/M8-PLAN.md)，仅方案，不包含代码开发。

## 0.7.0 — M6 公网部署（2026-12-03）

- 新增默认访客只读、管理员短期可撤销会话、服务端Bearer写保护、Origin/JSON校验、登录/写/读/重置限流与重置二次确认；0005新增会话表与模拟租约列，Seed/reset保留会话。
- 新增遥测/操作/历史容量上限与超限回滚自动暂停、云端恢复租约、SSE共享快照/心跳/订阅上限、暂停worker零数据库轮询及页面隐藏/闲置断连。
- 前端统一HTTPS API基地址、75秒冷启动反馈、管理员登录状态与Pages静态云构建脚本；新增本地跨源与真实云Playwright入口。
- 修复鉴权接入后两处故障注入测试的前提，保留原事务回滚断言；清零Ruff、mypy、ESLint和Prettier问题。
- 新增锁定psycopg驱动、PostgreSQL UTC/条件唯一索引及历史迁移方言适配，保留0001—0004文件。
- 写事务在PostgreSQL串行共享Demo修改并锁定时钟，读快照使用重复读；重置序列与数据同事务回滚。
- 新增真实PostgreSQL隔离测试及CI service；M6.2远程完整CI通过。
- 增加单进程生产启动、动态PORT、非破坏性Alembic/Seed、数据库无关存活探针与云JSON日志；SQLite/PG真实进程和完整原生/Compose生产回归通过。
- 实际创建 Cloudflare Pages `campustwin-4t8.pages.dev`、Render Free `campustwin-api.onrender.com`、Neon Free PostgreSQL 18.7；公网六场景49.4秒通过，health `revision 0005`。
- 公网实测 Render restart/redeploy 后 D02 告警保留；18.5分钟空闲后 Neon `ENDPOINT INACTIVE`，首次唤醒28.02秒、随后 health 0.69秒；六张1920×1080原图归档 `docs/screenshots/cloud-m6`。
- 版本元数据、OpenAPI、API契约与验证脚本统一为0.7.0；Render 账单为 Hobby、`No card on file`、免费小时0.55/750，未产生费用。

## 0.6.0 — M5（2026-12-02）

- 补齐安装入口、独立服务重启/持久化/重置和Compose生产产物验收脚本，六模块高清截图回归。
- 修复代理保留失效SSE连接时未降级的问题，增加消息超时重连和中文网络/非JSON响应错误。
- 实际原生同页恢复、Compose生产20浏览器、干净远程安装74/9/20与全部静态/构建/契约通过；交付六张高清原图、校验清单、演示手册和测试证据。最终远程发布门禁见M5 PR当前HEAD Checks及版本标签。

## 0.5.0 — M4（2026-12-02）

- 新增共享建筑/导航/风险的只读导览计划、搜索与六站虚拟漫游，支持平滑相机、预设视角和手动中断。
- 六模块统一三列桌面工作台与中文反馈，细化程序建筑、道路、绿化、设备点和固定尺寸标牌。
- 页面/三维/图表分包、按需渲染；D03完善全校同小时水电采样，保留统一接入及质量约束。

## 0.4.0 — M3（2026-12-02）

- 新增持久化模拟火灾、规则风险区、A\*室外路径及绕行/不可达结果。
- 扩展导航环路、双集合点，保留数字对象及原图ID；0004新增事件关闭和告警事件证据。
- 应急中心共享REST/SSE，三维风险圈、路径、播放及历史结果与数据库同源。
- 增加独立最短路对照、并发/回滚/迁移和D05浏览器回归。

## 0.3.0 — M2（2026-12-02）

- 统一接入扩展小时水电，0003增加基线/质量/采样证据并回填旧记录。
- 新增水电窗口趋势/建筑对比/异常建议、设备台账/故障规则/历史与维护建议，复用统一告警。
- D03/D04与模拟步进、共享快照联动；覆盖缺失/0、时区、阈值、坏质量与多风险恢复。

## 0.2.0 — M1（2026-12-02）

- 新增模拟时钟与操作持久化、确定性步进/暂停/恢复/重置、D02场景。
- 新增统一告警去重/升级/处置状态机、当前风险着色、原子REST/SSE快照及安全页。
- 新增并发、回滚、规则边界、带数据迁移往返与D02/连接恢复浏览器回归。
- 0002增量迁移保持0001不变；需求追踪和材料差异独立记录。

## 0.1.0 — 2026-12-02

- 初始化 Monorepo、前后端基础、锁定依赖、12表迁移和可重复Seed。
- 实现建筑API、统一遥测与人数映射、SSE/轮询和程序化三维建筑联动。
- 添加测试、跨平台脚本、Docker Compose、CI及需求/架构/数据/接口/视觉/路线/Demo规范。
- 本阶段不包含完整安全规则、能耗趋势、设备故障、火灾A\*和漫游业务。
