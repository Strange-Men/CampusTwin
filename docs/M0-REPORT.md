# M0 工程初始化与架构冻结报告

日期：2026-12-02。M0九项本地验收已通过，开发分支已推送并创建PR，未合并main。本阶段只完成需求冻结、工程基础与最小业务链路，不能理解为六模块完整系统已经交付。

## 技术与范围

五份项目材料均已在本地提取正文/表格并审阅需求，以结题验收报告的六模块和模拟数据闭环为 MVP。原始材料与提取文本、学号、电话、邮箱未提交；材料所述历史成果不作为本仓库的实现证据。

采用 React 19.3.1 / TypeScript / Vite 7.3.8 / Ant Design 6.1.0 / Three.js 0.181.2 / R3F 9.8.2 / ECharts / Zustand，后端为 Python 3.12.12 / FastAPI / Pydantic / SQLAlchemy 2 / SQLite / Alembic。Node 固定22.22.x；两个锁文件固定依赖。R3F 的 React/Three peer 要求已核对，并实际完成安装、类型、构建和浏览器验证。

Monorepo、前后端分离、模块化单体；API、Service、Domain、Repository、Infrastructure 分层。REST 用于查询和遥测写入，SSE 每3秒发共享快照、失败时5秒轮询。未来 PostgreSQL 迁移保留 ORM/迁移结构，但尚未实测，需增加驱动和时间类型适配。

## 实际实现

- 12张领域表（含统一数字对象注册表）及0001显式迁移，FK/唯一/状态/单位约束，UTC时间类型；无 create_all 快捷建库。
- 确定性 Seed=25、固定模拟时间T0，1校园/6建筑/12设备/18遥测/288能耗/7节点/6边；告警、操作、应急、推演表初始为空。Seed幂等、reset事务恢复。
- 健康检查、OpenAPI及快照导出、建筑列表/详情、总览、统一遥测接入、幂等/冲突、质量和时序隔离、人数映射、SSE。
- 深色中文管理界面：共享KPI、左右面板、人数占比、中央6个程序化三维建筑；点击、缩放、旋转、平移、定位、档案联动。
- 六页面路由冻结；未实现模块显示所属阶段。失败时显示错误，禁止注入前端假数据。空白取消选择不会被后续快照重置；相机不随每次心跳重新定位。
- 配置模板、请求ID与统一错误、日志、类型/Lint/格式、跨平台启停/重置/测试脚本、Docker Compose及GitHub Actions。
- AGENTS、README、01—08、PROGRESS、CHANGELOG，包含完整M1—M5依赖/验收/退出条件与D01—D06 API/DB/UI矩阵。

```text
frontend/src/         api、state、components、App与视觉样式
backend/app/          api、services、domain、repositories、infrastructure
backend/migrations/   0001与Alembic配置
backend/tests/        迁移、Seed、约束、接口、错误契约
tests/                Chromium Playwright Smoke
scripts/              跨平台生命周期、门禁和OpenAPI导出
docs/                 冻结文档、接口快照及本报告
assets/               模型替换与稳定ID契约
.github/workflows/    CI
```

## 真实验证结果

Windows使用Python3.12.12、Node22.22.0、pnpm11.25.0、uv0.9.13；Docker使用Linux容器。下列均实际执行：

| 检查/命令                                           | 结果                                                                                |
| --------------------------------------------------- | ----------------------------------------------------------------------------------- |
| 全新目录克隆后 `python scripts/manage.py setup`     | 通过；新建venv、锁定安装、迁移和Seed，不复制原目录依赖或数据库                      |
| `start` / `stop` / `reset`                          | 通过；健康/前端代理API正常；人数写377持久化；reset恢复320、18遥测/288能耗、FK无错误 |
| `cd backend` 后 `uv run pytest -q`                  | 最终22 passed，1项第三方弃用警告；迁移升/降/升、漂移检查和数据库约束通过            |
| Ruff check / format --check                         | 通过，覆盖backend和scripts                                                          |
| `uv run mypy app`                                   | 通过，17个应用源文件                                                                |
| `pnpm lint` / `pnpm typecheck`                      | 通过                                                                                |
| `pnpm test`                                         | 最终4 passed，2个文件                                                               |
| `pnpm build`                                        | 通过；存在包体积提示，未隐藏提示或放宽门槛                                          |
| `pnpm format:check`                                 | 通过；首次发现新增测试的格式差异，使用项目锁定formatter修正后复验                   |
| `pnpm test:e2e`                                     | 标准Chromium 1 passed；最终本地执行24.8秒（仅本次观察，不是性能承诺）               |
| `python scripts/manage.py openapi --test`           | 通过；422等错误模型已与实际统一响应对齐                                             |
| `docker compose build`、`up -d --wait`              | 通过；前后端healthy、构建产物和API代理可访问                                        |
| 容器重启/重置/数据库                                | 通过；377人在后端重启后保留；reset恢复320；计数与FK检查通过                         |
| `docker compose config --quiet`、`git diff --check` | 通过                                                                                |
| 已跟踪文件隐私检查                                  | 未发现原附件、源材料联系人/学号token；.env、提取文件、数据库、截图日志均被忽略      |

干净克隆完整门禁验证基线为`1cc6626`，当时21后端/3前端/1 Smoke均通过。随后代码审查增加异常请求ID、取消选择回归和OpenAPI错误模型修正；最终代码/格式基线`978ee93`已分别复验22后端、4前端及完整静态/构建/Smoke门槛。远程CI还会按check脚本从干净Linux环境执行整套门禁，结果见下方交付记录。

Smoke实际检查：Seed建筑API值 → 页面档案同ID → 真正WebGL上下文 → 空白取消与射线点击建筑 → POST遥测 → 后端持久化 → SSE人数更新 → 未交付页面明确标记。没有拦截API伪造成功。截图生成于`test-results/m0-campus.png`及`m0-overview.png`，已视觉审阅，未作为业务数据提交。

审查还发现本机Node26不适配旧Playwright安装器，已限定Node22并在该版本成功安装/运行标准Chromium；测试曾误取ECharts的2D画布，已改为精确定位三维canvas，保持真实WebGL断言。

远程CI首次在浏览器安装阶段失败：ubuntu-latest已指向Ubuntu26.04，超出Playwright1.56.1支持范围。已固定runner为Ubuntu24.04后重新运行整套门禁，保留全部业务和Smoke断言；最终结果以PR检查记录为准。

## 九项验收结论

1. 新目录安装启动通过；Windows原生与Linux容器均执行。
2. 前后端正常，健康检查200且数据库ready。
3. Alembic迁移与Seed成功，升降级/幂等/重置验证通过。
4. `GET /api/v1/buildings/bld-library`查询真实记录。
5. 前端读后端建筑并显示可点击的三维对象。
6. Seed→数据库→API→前端三维闭环通过；遥测→持久化→SSE也通过。
7. 后端、前端、TypeScript、构建和Playwright Smoke均通过。
8. 模型、迁移、OpenAPI、路由和文档已对照审查；错误schema差异已修复。
9. M1—M5完整路线和D01—D06矩阵已冻结。

## 本地演示

```sh
python scripts/manage.py setup
python scripts/manage.py start
# 复验前停止服务，释放8000/5173
python scripts/manage.py stop
pnpm exec playwright install chromium
python scripts/manage.py check
```

页面`http://127.0.0.1:5173/overview`，API文档`http://127.0.0.1:8000/docs`。先选图书馆、旋转/缩放/定位，再按04文档提交377人样本，等待SSE更新；`python scripts/manage.py reset`恢复初态。PowerShell与Linux/macOS完整命令见README，容器启动使用`docker compose up --build -d --wait`。

## 风险与后续任务

M0只交付D01基础链路；D02—D06完整场景未实现，详见08文档。当前没有真实IoT、生产认证、校园测绘、楼内导航、灾害物理模拟或并发/长时间性能结论。macOS原生、真实硬件和PostgreSQL未验证。原型SSE为完整快照，非可靠事件日志；能耗总览当前汇总Seed的24小时区间。前端单入口包约1.82MB（gzip约550KB），M4再进行拆包及场景资源优化；pytest存在Starlette/AnyIO弃用警告，不影响当前断言。

M1按06文档的精确顺序实施：扩展模拟器step/pause/reset与D02；人数阈值与边界；事务内活动告警去重；确认/风险解除后解决与AlertAction；安全API/界面/三维共享状态；重复触发及断线恢复E2E；更新契约、迁移与阶段报告。不得提前扩展真实IoT或复杂AI。

## Git交付记录

远程初始为空，已先建立最小main提交`147294c`，再创建`codex/m0-bootstrap`。后端、前端、DevOps、冻结文档及审查修复均按Conventional Commits分开提交；main未合并、未force push。

当前代码/格式验证基线：`978ee93`；阶段报告提交：`ba026f548eee0f8e943cb42a1817592b43cd117f`。分支：[codex/m0-bootstrap](https://github.com/Strange-Men/CampusTwin/tree/codex/m0-bootstrap)；PR：[#1](https://github.com/Strange-Men/CampusTwin/pull/1)，保持open且未合并。远程完整门禁记录见[GitHub Actions](https://github.com/Strange-Men/CampusTwin/actions/workflows/ci.yml)。报告本身及链接回填为后续文档提交，最终HEAD以PR和交付消息为准。
