# CampusTwin 免费云部署

状态：**M8 已上线（2026-12-07）**。`main` 已合并 M8 代码提交 `854b527` / `v0.9.0`，其后仅有文档收口提交，不改变前端或后端代码；公开演示为 Cloudflare Pages `campustwin-4t8.pages.dev` 直连 Render `campustwin-api.onrender.com`，数据库为 Neon Free。生产 API 已为 280 节点 / 584 边。仅创建本项目三个 Free 资源；无付款方式、无自定义域名、无 Pages Functions、无保活 Ping。M6/M7 历史验收见 [M6 报告](M6-REPORT.md)、[M7 报告](M7-REPORT.md)，M8 生产切换见下节。

## 实际部署与验收（M6 2026-12-03；M7 2026-12-04；M8 2026-12-07）

| 资源             | 标识与配置                                                                                                                                                                                                                                                                                                                                                                                               |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cloudflare Pages | 项目 `campustwin`，生产分支 **`main`**，M8 代码提交 `854b527`（2026-12-07 自动部署成功）；发布后文档提交自动触发 Pages 重建，前端产物不变。域名 `https://campustwin-4t8.pages.dev`；构建 `pnpm install --frozen-lockfile && pnpm build:cloud`，输出 `frontend/dist`，Node 22.22.0 / pnpm 11.25.0，构建变量 `VITE_API_BASE_URL=https://campustwin-api.onrender.com`；无根404.html、无 Functions。         |
| Render           | 服务 `campustwin-api`（`srv-dc8j2mui0phs73crsqe0`），Blueprint `campustwin`，Free/Oregon/Docker/单实例，存活探针 `/api/v1/live`，自动部署关闭；分支 `main`，M8 手动部署 `dep-dcb6rd40916s73dv91r0` 成功（38.8 秒，SOURCE `854b527`）。私密变量为 Neon 池化运行 URL、直接迁移 URL、管理员密码与会话密钥，公开变量 `CAMPUS_ADMIN_USERNAME` 与 `CAMPUS_CORS_ORIGINS=["https://campustwin-4t8.pages.dev"]`。 |
| Neon             | 项目 `campustwin`，分支 `production`，数据库 `neondb`，AWS US West 2，Free 计划，实际版本 PostgreSQL 18.7；运行用 `-pooler` 连接、Alembic 用直接连接，均 `sslmode=require&channel_binding=require`。连接串只存在于 Render 私密变量和本地被忽略的 `.private/cloud.env`，未入库、未写入日志。                                                                                                              |

公网验收证据：

| 项目             | 实际结果                                                                                                                                                                                                                      |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pages 构建与访问 | 首次构建成功，`5dc101b` 部署到生产域名；返回 `index.html` 与分包资源，六模块 SPA 路径可直接访问并刷新。                                                                                                                       |
| Render 启动      | Docker 构建后 `Live`；`/api/v1/live` 返回 `{"status":"ok","process":"alive"}`；`/api/v1/health` 返回 `{"status":"ok","database":"ready","revision":"0005","source":"simulator"}`，Alembic 与 Seed 在 PostgreSQL 18.7 上成功。 |
| 公网六场景       | `pnpm test:cloud`：**1 passed（49.4 秒）**；覆盖六建筑快照、恶意 Origin 403、未登录写 401、管理员登录/会话、D02/D03/D04/D05、重置、六页面刷新与 1920×1080 截图。                                                              |
| 真实跨源         | Pages HTTPS 来源直连 Render HTTPS；浏览器内快照与 SSE 正常（页头显示 `SSE 已连接`、`访客只读`），CORS 仅允许精确 Pages 来源。                                                                                                 |
| Render restart   | 控制台事件 `Service restarted by you`；重启后 health 立即就绪，重启前 D02 创建的唯一告警 `alt-7d5e91dacc8144f0bee25323f9dd827c` 保留，证明 Neon 持久化而非容器文件系统。                                                      |
| Render redeploy  | 手动部署同一提交 `5dc101b`，构建 32.6 秒成功；部署后 health `revision 0005`，同一告警仍保留。                                                                                                                                 |
| 自然休眠与唤醒   | 最后一次请求后空闲 **18.5 分钟**：Neon 控制台计算节点 `ENDPOINT INACTIVE`、ALLOCATED CU 0；Render 首次请求冷启动 **28.02 秒**返回 alive，随后 health **0.69 秒**返回数据库就绪，告警仍保留。                                  |
| 公网原图         | 六张 1920×1080 PNG（D01—D06）已逐张查看，三维、业务面板、SSE 与访客只读标识完整；见 [cloud-m6 截图说明](screenshots/cloud-m6/README.md)。                                                                                     |

边界与遗留：限流是单进程内存窗口，仅适用于当前单个 Render 实例；Render 免费实例休眠、Neon 自动暂停和 Free 额度均由平台策略决定，额度耗尽时接受暂停而不付费扩容；未创建自定义域名、Pages Functions、保活 Ping 或任何付费资源，也未改动工作区中其他项目。Render 账单页显示 Hobby 计划、`No card on file` 与免费实例小时 0.55/750，未产生费用。

### M7 生产切换（2026-12-04）

- `main` 已合并 M6 `bdfc435`、M7 `ec214ee` 并推送；标签 `v0.7.0`、`v0.8.0` 均已推送。
- Cloudflare Pages 生产分支由 `codex/m6-cloud-deployment` 改为 `main`；生产部署 `9d5991d4` 构建成功（2 分 41 秒，`ec214ee`），生产域名为 `https://campustwin-4t8.pages.dev`。
- Render 服务由 `codex/m6-cloud-deployment` 改为 `main`，手动部署 `ec214ee` 成功（41.1 秒），health 返回 `status=ok`、`revision=0005`。
- 生产库原为 M6 数据：6 栋建筑仍为旧名称/旧坐标，导航图为 20 节点、92 条有向边。已执行一次性数据校正（保留 occupancy、告警、遥测与历史记录）：6 栋建筑改名定位；20 个导航节点校正；删除 46 条旧边；最终 20 节点、46 条有向边、3 条不可通行边；设备名称同步新楼名。
- 公网 `/api/v1/buildings` 已返回“图书馆、第一教学楼、学科实验楼、体育馆、第一食堂、学生宿舍一区”；`/api/v1/navigation` 为 20/46。生产页面头部 `复刻说明`、`示意复刻` 与 6 栋业务建筑 M7 布局可见。
- 本次未重新执行完整公网六场景 Playwright；M7 的本地门禁、Compose 与远程 CI 证据见 [M7 报告](M7-REPORT.md)。登录入口为生产域名页头右上角“管理员登录”，账号密码只存放在本地 `.private/cloud.env` 与 Render 环境变量，不在前端或仓库中。

### M8 生产切换（2026-12-07）

- PR #9 合并为 `main` `854b527`（16 commits，5/5 checks 通过）；标签 `v0.9.0` 已推送。
- Cloudflare Pages 生产分支 `main` 自动部署 `854b527` 成功；`https://campustwin-4t8.pages.dev` 返回 200，生产 `EmergencyCenter` 分包已包含“临时阻断通道 / 显示全部通道” M8 逻辑。
- Render 服务 `campustwin-api` 手动部署 `dep-dcb6rd40916s73dv91r0` 成功（38.8 秒，SOURCE `854b527`）；启动执行 `alembic upgrade head` 与非破坏 Seed，无 schema 变更。
- 生产数据从 M7 的 20 节点 / 46 边增量升级为 280 节点 / 584 边：560 条可通行、24 条不可通行边、24 个 `ent-*` 静态入口；M7 边集是 M8 本地导航集子集，Seed 只补缺失节点/边，不删除 M7 生产记录。
- 生产健康 `/api/v1/health` 返回 `status=ok`、`database=ready`、`revision=0005`、`source=simulator`；`/api/v1/guide` 为 6 站。
- 生产 D05：`outcome=reachable`，1006.41m，9 个节点；验证后重置，`/api/v1/emergencies` 为 0。
- 公网 `pnpm test:cloud`：1 passed（46.3s），覆盖访客只读、管理员写、六模块与 reset。生产总览实拍见 [07-production-overview.png](screenshots/m8/07-production-overview.png)。

## 已核实的实施选择

核查日期：2026-12-02。采用 Pages 静态站点直接访问 Render HTTPS REST/SSE；不创建 Pages Functions、Workers 反向代理或定时保活任务。

| 平台             | 免费约束与本项目用法                                                                                                                                                        |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cloudflare Pages | Free 每月500次构建、单并发、20分钟构建上限、20,000文件、单文件25MiB。根目录为仓库根，输出 frontend/dist，固定 Node22.22.0、pnpm11.25.0；无顶层404.html以保留六模块SPA刷新。 |
| Render           | Free Web Service，单实例；无请求15分钟后休眠，唤醒约1分钟；每工作区每月750免费实例小时。文件系统不持久化，数据库必须用 Neon。禁止保活Ping；存活探针不查询数据库。           |
| Neon             | Free 无需信用卡；当前每项目100CU小时/月、1GB存储。运行用池化连接，迁移用直接连接，TLS必需；保持自动休眠。                                                                   |

资料：[Pages限制](https://developers.cloudflare.com/pages/platform/limits/)、[构建参数](https://developers.cloudflare.com/pages/configuration/build-configuration/)、[构建镜像与版本](https://developers.cloudflare.com/pages/configuration/build-image/)、[SPA规则](https://developers.cloudflare.com/pages/configuration/serving-pages/)、[Render Free](https://render.com/docs/free)、[Neon价格](https://neon.com/pricing)、[Neon池化与直接连接用途](https://neon.com/docs/connect/connection-pooling)、[Neon TLS](https://neon.com/docs/connect/connect-securely)。额度可能调整，上线时再核对实际控制台。

Render 免费小时由工作区共享，不能假设已有工作区有足够额度。只创建本项目资源，不改变其他项目设置；优先无付款方式的专用免费工作区，避免带付款方式的超额自动收费。Neon仅选择Free；使用平台默认域名。额度不足时接受暂停，不付费扩容。

## 数据库兼容策略

保留0001—0004历史迁移源文件。Alembic PostgreSQL实现适配历史条件索引及暂停布尔常量，保持业务语义。UTC类型在SQLite保存无偏移UTC，在PostgreSQL保存TIMESTAMPTZ，Python始终返回带偏移UTC。写事务保留SQLite BEGIN IMMEDIATE；PostgreSQL使用事务级advisory lock串行共享Demo写入，并锁定模拟时钟行。读快照使用PostgreSQL REPEATABLE READ READ ONLY。唯一索引仍由数据库强制。

依据：[Alembic方言实现接口](https://alembic.sqlalchemy.org/en/latest/api/ddl.html)、[SQLAlchemy PostgreSQL条件索引](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#partial-indexes)。psycopg[binary]固定3.3.9，LGPL-3.0-only，新增依赖记录来源为[官方PyPI包](https://pypi.org/project/psycopg/3.3.9/)；仅调用驱动API，没有复制外部业务代码。

## 部署顺序与待补配置

1. 全部本地双数据库、权限、六模块与Compose回归通过。
2. 仅为CampusTwin创建Pages项目以取得精确HTTPS来源；创建Neon Free独立项目/数据库。
3. 创建Render Free Docker服务，配置私密运行/迁移连接与管理员环境变量，CORS仅允许上述Pages来源。首次启动Alembic+幂等Seed；后续启动不得清空数据。
4. Pages使用公开的Render HTTPS服务地址构建；此地址可公开，所有凭证仅在服务端。
5. 验证公网六模块、鉴权、SSE/REST恢复、实际休眠唤醒、Render重启/重部署后的Neon数据与截图。全部通过才发布v0.7.0。

Pages构建使用根目录 `pnpm build:cloud`（等价于 `node scripts/build-cloud.mjs`）：只允许公开变量 `VITE_API_BASE_URL`，要求HTTPS Render默认域名，执行TypeScript检查、生产构建并写入CSP/安全响应头；不创建根`404.html`以保留SPA路由，不生成Functions或反向代理。缺少或非法变量时构建直接失败。

### 管理员与保护（已公网验收）

- 访问者无需登录即可读取六模块；管理员在页头登录后执行模拟、告警处置、火灾推演和重置。会话默认30分钟，可退出即时撤销；凭证只来自服务端环境变量，前端仅保存短期令牌到`sessionStorage`。
- 重置必须通过带会话的API并携带`X-Campus-Confirm: reset`；云端CLI `python -m app.services.seed --reset` 被拒绝。重置保留管理员会话，影响所有访客。
- 写请求校验Origin、JSON类型、令牌和限流；拒绝发生在业务事务之前，数据库不变。
- 暂停模拟后worker不再轮询数据库；页面隐藏或120秒无输入停止REST/SSE。容量到顶时写入409并暂停模拟，管理员重置后恢复。云端恢复模拟有120秒租约，到期自动暂停，禁止任何保活Ping。
- 公网验收入口：`pnpm exec playwright test --config playwright.cloud.config.ts`，需要`CAMPUS_CLOUD_PAGE_URL`、`CAMPUS_CLOUD_API_URL`、`CAMPUS_CLOUD_ADMIN_USERNAME`、`CAMPUS_CLOUD_ADMIN_PASSWORD`；可选`CAMPUS_CLOUD_CAPTURE=1`把六模块截图写入被忽略的`.runtime/cloud-shots/`。该配置关闭trace/video/storageState，避免真实凭证落盘。未配置时用例跳过，不构成公网通过证据。

### 已验证边界

实际公网已执行：六模块访客读与 SPA 刷新、管理员登录/会话/写操作、恶意 Origin 403、未登录写 401、D02/D03/D04/D05 与重置、SSE 真实跨源、Render restart 与同提交 redeploy 后 Neon 数据保留、18.5 分钟空闲后 Neon `ENDPOINT INACTIVE` 与 28.02 秒冷启动恢复、六张 1920×1080 原图。`/api/v1/health` 在 PostgreSQL 18.7 上返回 `revision 0005`，证明历史 0001—0004 迁移与 Seed 在云端版本可用。

未覆盖：多实例/水平扩容（限流为单进程内存窗口，扩前必须改共享存储）、自定义域名与付费套餐、长期额度耗尽场景、除 Chromium/SwiftShader 外的浏览器矩阵；Neon 连接恢复以平台自动休眠后的冷启动为准，未执行控制台主动删除计算节点等破坏性操作。

## 后端启动与配置（M6.3）

现有backend/Dockerfile继续使用锁定Python3.12.12/uv0.9.13/uv.lock，入口改为app.infrastructure.bootstrap。启动顺序为严格配置检查→直接连接上的迁移互斥锁→Alembic upgrade head→同事务幂等Seed→单进程Uvicorn；监听0.0.0.0及平台PORT（本地默认8000）。仅对幂等初始化的临时连接失败重试3次，业务写请求不自动重放。启动和重新部署均不执行reset。

Render探针设为 **/api/v1/live**，只验证应用进程，不访问数据库；**/api/v1/health**验证实际数据库、迁移及业务初始化，供人工/API验收。Neon 空闲休眠已由控制台 `ENDPOINT INACTIVE` 与 18.5 分钟空闲后 28.02 秒冷启动恢复验证。云日志使用JSON字段白名单，不记录请求正文、Authorization、连接串、查询参数或异常正文；未知路由日志只记unmatched。

| 环境变量                        | 平台与取值                                                                                                                           |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| CAMPUS_DEPLOYMENT               | Render设为cloud；即使忘记此项，检测到RENDER=true也禁止SQLite回退                                                                     |
| CAMPUS_DATABASE_URL             | Render私密变量：Neon同一数据库的-pooler运行连接，PostgreSQL URL，sslmode=require或verify-full；建议保留控制台channel_binding=require |
| CAMPUS_MIGRATION_DATABASE_URL   | Render私密变量：上述同一端点/数据库的直接连接，不含-pooler，TLS必需；仅用于Alembic与初始化                                           |
| CAMPUS_CORS_ORIGINS             | Render：JSON数组，仅实际Pages HTTPS来源，无通配符、路径或尾斜杠                                                                      |
| CAMPUS_ADMIN_USERNAME           | Render：默认demo-admin；单一演示管理员角色                                                                                           |
| CAMPUS_ADMIN_PASSWORD           | Render私密变量：至少20字符，禁止VITE\_前缀或打包到前端                                                                               |
| CAMPUS_SESSION_SECRET           | Render私密变量：至少32字符；蓝图generateValue生成，禁止客户端使用                                                                    |
| CAMPUS_LOG_LEVEL                | Render：INFO                                                                                                                         |
| PORT                            | Render平台提供；不得绑定127.0.0.1，程序支持动态端口                                                                                  |
| VITE_API_BASE_URL               | Pages公开构建变量：Render服务HTTPS来源；本地为空保持/api代理。只允许HTTPS、无凭证/路径/查询                                          |
| CAMPUS_SESSION_MINUTES          | Render：管理员会话分钟数，默认30，范围1—60                                                                                           |
| CAMPUS_LOGIN_LIMIT              | Render：每来源每分钟登录次数，默认5                                                                                                  |
| CAMPUS_WRITE_LIMIT              | Render：每来源每分钟写请求，默认60                                                                                                   |
| CAMPUS_RESET_LIMIT              | Render：每来源每分钟重置次数，默认3                                                                                                  |
| CAMPUS_READ_LIMIT               | Render：每来源每分钟读请求，默认120                                                                                                  |
| CAMPUS_TELEMETRY_LIMIT          | Render：遥测行数上限，默认10000                                                                                                      |
| CAMPUS_OPERATION_LIMIT          | Render：操作记录上限，默认1000                                                                                                       |
| CAMPUS_HISTORY_LIMIT            | Render：推演历史上限，默认200                                                                                                        |
| CAMPUS_SIMULATION_LEASE_SECONDS | Render：恢复模拟租约秒数，默认120，范围15—300                                                                                        |
| CAMPUS_STREAM_LIMIT             | Render：并发SSE订阅上限，默认8                                                                                                       |

限流为单进程内存窗口，单实例Render下有效；忽略`X-Forwarded-For`等代理头，按平台看到的来源地址计数。扩容多实例前必须改为共享存储，否则各实例独立计数。

render.yaml固定Free、单实例、Oregon、Dockerfile与存活探针，自动部署关闭以免半成品上线。部署时仅在新建CampusTwin项目中创建资源；先核对同名资源归属，不能让蓝图绑定未知既有服务。已于2026-12-04将Pages生产分支和Render服务切至main并手动部署`ec214ee`。配置来源：[官方蓝图规范](https://render.com/docs/blueprint-spec)、[官方JSON Schema](https://render.com/schema/render.yaml.json)、[Web Service端口要求](https://render.com/docs/web-services)。这些配置通过不等同于Render公网验收。

管理员会话、写保护与免费容量保护已随 M6.5 上线并完成公网验收。日常运维：Render 控制台执行 Restart service 或 Deploy latest commit；Neon 控制台查看计算节点与连接；Pages 对生产分支自动构建，合并 main 后需把生产分支切至 main 并重新部署。排障先看 `/api/v1/live`（仅进程）再看 `/api/v1/health`（数据库与迁移），两者均 200 才代表可用；回滚使用 Render 上一成功部署或 Neon 分支历史，重置仅通过带管理员会话的 API 并携带 `X-Campus-Confirm: reset`。
