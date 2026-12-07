# CampusTwin

大学生创新训练计划项目 25C144 的数字孪生智慧校园软件原型。

React / Three.js + FastAPI / SQLite 的模块化单体。所有数据均为模拟数据，校园模型为示意模型。

0.9.0在六模块与云部署之上完成官渡校区精细示意复刻与入口级路网：30 栋建筑（6 栋业务楼最高 Detail、8 栋建筑地标 LOD2、16 栋背景 LOD1.5）、4 个场景地标、30/30 入口与 280 节点/584 边导航图。复刻为**展示级示意，非测绘成果**：外廓由学校 2020 官方平面图逐点描图，比例尺以校区约 500 亩标定、田径场 14,619㎡ 交叉校验，不用于工程/测量/消防用途。云部署与 M6 证据见 [M6 报告](docs/M6-REPORT.md)，M7 证据见 [M7 报告](docs/M7-REPORT.md)，M8 已部署生产（发布提交 `854b527` / `v0.9.0`，280 节点 / 584 边；后续文档提交不改变代码），证据见 [M8 报告](docs/M8-REPORT.md)。

## 首次安装

需要 Git、Python（启动 uv）、Node 22.22.0、pnpm 11.25.0、uv 0.9.13。首次安装需要网络，运行期无需外部业务 API。Python 项目解释器自动准备为 3.12。

Windows PowerShell：

```powershell
git clone https://github.com/Strange-Men/CampusTwin.git
cd CampusTwin
python -m pip install --user uv==0.9.13
npm install -g pnpm@11.25.0
Copy-Item .env.example .env
python scripts/manage.py setup
python scripts/manage.py start
```

Linux / macOS：

```sh
git clone https://github.com/Strange-Men/CampusTwin.git
cd CampusTwin
python3 -m pip install --user uv==0.9.13
npm install -g pnpm@11.25.0
cp .env.example .env
python3 scripts/manage.py setup
python3 scripts/manage.py start
```

发行版管理的 Python 可用 pipx 或 uv 官方安装方式，只需 `uv` 命令可执行。setup 安装两个锁文件、执行 Alembic 和幂等 Seed，不覆盖已有数据。

访问 [演示](http://127.0.0.1:5173/overview)、[API 文档](http://127.0.0.1:8000/docs)、[健康检查](http://127.0.0.1:8000/api/v1/health)。端口 8000/5173 仅绑定本机；冲突会退出。日志与有创建时间校验的进程记录位于 `.runtime/`。

默认访客只读。`setup` 会在被忽略的 `.env` 中生成 `CAMPUS_ADMIN_USERNAME`、`CAMPUS_ADMIN_PASSWORD` 和 `CAMPUS_SESSION_SECRET`（不打印）；本地演示使用 `.env` 中的管理员账号登录后才能执行模拟、告警处置和推演等写操作。所有写接口由服务端校验，不能仅靠隐藏按钮。

```sh
python scripts/manage.py stop
python scripts/manage.py reset
python scripts/manage.py start
```

reset 在同一事务清空并恢复模拟业务数据，保留迁移。默认随机种子 25，固定模拟时钟 `2026-12-02T00:00:00Z`，界面为北京时间 08:00。PowerShell 安装入口为 `scripts/setup.ps1`，其他包装脚本为 `scripts/start.ps1`、`stop.ps1`、`reset.ps1`、`test.ps1`；其他系统用 `sh scripts/setup.sh`、`sh scripts/start.sh` 等。配置在根目录 `.env`；SQLite 相对路径以 `backend/` 为基准。

## 测试

先停止占用 8000/5173 的服务。Playwright 自动启动独立 `.runtime/e2e.db`，不修改开发数据库。

```sh
pnpm exec playwright install chromium
python scripts/manage.py check
python scripts/manage.py openapi --test
python scripts/manage.py verify-runtime
python scripts/manage.py verify-compose
```

Linux CI 首次使用 `pnpm exec playwright install --with-deps chromium`。check 依次执行 Ruff、mypy、pytest、ESLint、TypeScript、Vitest、构建、Prettier、Playwright，失败立即退出。浏览器回归验证 API、实际 WebGL 点击、对象联动、D02处置闭环、模拟worker及SSE降级重连；截图在 `test-results/`。

verify-runtime使用独立数据库和自有进程，保留同一浏览器页面停启API，核对SSE消息超时降级、重连、持久化及重置；verify-compose需要Docker，创建随机隔离项目，实际构建并验证生产页面、API/DB、重启和卷持久化，结束后删除该测试项目及其卷。两项拒绝接管已有8000/5173服务，报告在.runtime/。

单项：`pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`、`pnpm test:e2e`。后端测试在 `backend/` 下执行 `uv run pytest -q`；类型检查 `uv run mypy app`。修改接口后运行 `python scripts/manage.py openapi` 并审查快照。真实公网验收另用 `pnpm test:cloud`，只在配置真实 Pages/Render 地址和管理员环境变量后运行；缺少这些变量时测试明确跳过，不能用本机结果冒充公网通过。

## Docker Compose

需要运行中的 Linux Docker Engine 和现代 Docker Compose 插件（支持 up --wait）：

首次使用前在项目根目录执行 `python scripts/manage.py setup`，或在 `.env` 中配置 `CAMPUS_ADMIN_PASSWORD` 与 `CAMPUS_SESSION_SECRET`；Compose 会拒绝缺失的服务器凭证。

```sh
docker compose up --build -d --wait
docker compose logs --tail=80
docker compose exec backend uv run --no-sync python -m app.services.seed --reset
docker compose down
```

地址与本机运行相同。命名卷保存 SQLite，down 保留数据；容器启动自动迁移和幂等 Seed。前端容器提供构建产物并代理 `/api`。Vite preview 仅用于本地原型演示；公网部署需后续配置正式静态服务、认证和 TLS。

## 目录

```text
frontend/src/        页面、三维组件、API Client、Zustand
backend/app/         api / services / domain / repositories / infrastructure
backend/migrations/  Alembic 显式迁移
backend/tests/       数据库与接口测试
tests/               Playwright
scripts/             跨平台启动、停止、重置、测试和契约导出
docs/                需求、架构、数据、接口、路线、验收及报告
assets/              可替换模型资产契约
.github/workflows/   CI
```

阅读 [需求](docs/01-REQUIREMENTS.md)、[架构](docs/02-ARCHITECTURE.md)、[演示手册](DEMO-PLAYBOOK.md)、[M5报告](docs/M5-REPORT.md)、[测试证据](docs/TEST-REPORT.md)和[六张高清截图](docs/screenshots/README.md)。后续开发遵守 [AGENTS.md](AGENTS.md)。原始材料、本地提取文件、数据库、日志与 `.env` 均被忽略，不包含在公开仓库中。

### M8 精细校园与入口级路网进展

M8（2026-12-07，开发分支 `codex/m8-detailed-campus`）把 M7 的 30 个建筑体块升级为分层精细模型，并把导航终点落到入口：`data/campus/m8/buildings.json` 记录 30 栋 footprint、层数、高度、tier、立面、入口和参考 ID；`references.json` 登记 77 条公开来源（14 栋重点 ≥2 个独立来源，16 栋背景至少 1 个航拍/全景/街景来源，背景单栋正面缺失时置信度标 C）；`navigation.json` 记录路口、校门和连接关系，构建脚本把 30 个入口并入。`scripts/build-campus-layout.py` 是唯一生成器，输出 `campus-buildings.json`、`entrances.csv`、`roads.geojson`、`campus-layout.json` 和 `backend/app/data/campus-navigation.json`；`--check` 在临时目录重建并比对，漂移即失败。前端新增 `ProceduralBuilding`、`ProceduralBatch`、`EntranceLayer`、`SceneProbe`，导航统一读取 `/api/v1/navigation`，布局文件不再保存 navigation 数组。6 个业务入口 ID 保持 `nav-library`/`nav-teaching`/`nav-lab`/`nav-sports`/`nav-canteen`/`nav-dorm`，24 个静态入口为 `ent-{building_id}` 且 `building_id=null`，不新增 Building 记录、不新增数据库列、不做迁移。D05 默认起点 `nav-grid-1-0`、3 个集合点、6 条历史边 ID 与 D01—D06 规则不变；因新校验背景 footprint，默认路径绕开第二教学楼/中专楼/办公楼组，路径长度与 M7 不同。M8 已合并 `main` `854b527`、标签 `v0.9.0`，Pages/Render 已部署，生产为 280 节点 / 584 边。详见 [M8 报告](docs/M8-REPORT.md)。

### M7 校园示意复刻进展（历史）

M7（2026-12-04）已合并 `main` 并以 `v0.8.0` 上线：新增 `data/campus/derived/campus.geojson`（WGS84，含边界、道路、东湖/西湖、田径场、球场与校门）、`buildings.csv`、`transform.json` 与 `frontend/public/campus/campus-layout.json`；新增 `CampusBase`、`StaticBuilding`、`CampusLabels` 三个三维组件与“南门轴线 / 图书馆—西湖 / 田径场—东区宿舍”三个预设视角。六栋业务建筑改用真实名称与按底图更新的位置体量，D01 仍为 6 栋；室外导航图为 20 节点、46 条有向边，南门/东门/西门与集合点连通。数据来源、抓取状态与许可说明见 [sources.json](data/campus/sources.json)，复刻说明与限制见 [M7 报告](docs/M7-REPORT.md)。M8 已合并 `main` `854b527` 并以 `v0.9.0` 上线，见 [M8 报告](docs/M8-REPORT.md)。重新生成布局：`python scripts/build-campus-layout.py`；漂移检查：`python scripts/build-campus-layout.py --check`（脚本内置几何校验，原始参考图在忽略的 `data/campus/raw/`）。

### M6 云部署进展

M6 已于2026-12-03完成真实公网验收，状态**ACCEPTED**：Cloudflare Pages 项目 `campustwin`（https://campustwin-4t8.pages.dev）、Render Free 服务 `campustwin-api`（https://campustwin-api.onrender.com）、Neon Free 数据库（PostgreSQL 18.7）。公网 Playwright 六场景49.4秒通过，`/api/v1/health` 返回 `revision 0005`；Render restart 与 redeploy 后告警记录保留；空闲18.5分钟后 Neon 计算节点 `ENDPOINT INACTIVE`，首次冷启动唤醒28.02秒、随后 health 0.69秒返回数据库就绪；六张1920×1080公网原图见[证据说明](docs/screenshots/cloud-m6/README.md)。免费方案、变量与复现步骤见[云部署文档](docs/CLOUD-DEPLOYMENT.md)，完整证据与遗留边界见[M6报告](docs/M6-REPORT.md)。v0.7.0由合并后的标签发布。
