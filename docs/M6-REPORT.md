# M6 云端部署阶段记录

状态：**IN_PROGRESS / CLOUD_PENDING**。基线 main/v0.6.0：772abe31d58b416f69aca8685d902138429172d7；M5 合并 CI 46861326120 已逐项通过。尚无经过验收的公网 URL，不发布 v0.7.0。

## 实施顺序

1. M6.1：审计与官方文档核实；保留六模块、D01—D06及0001—0004字节不变。
2. M6.2：psycopg、UTC类型、迁移方言适配、写事务串行与读快照；真实 PostgreSQL 运行完整业务回归及并发/回滚测试。
3. M6.3：Render Docker 单实例、动态端口、直接连接迁移、池化运行连接、非破坏性 Seed、严格云配置及无数据库轮询的存活探针。
4. M6.4：统一 REST/SSE HTTPS 地址、本地代理兼容、Pages SPA、冷启动与重连反馈。
5. M6.5：默认访客只读；服务端统一写鉴权、短期可撤销会话、来源校验、限流、重置确认、容量与空闲保护。
6. M6.6：保留 M5 断言，增加双数据库与安全测试、实际跨源浏览器、Compose、CI PostgreSQL service。
7. M6.7：仅为 CampusTwin 创建三个 Free 资源；真实公网六场景、休眠恢复、重启持久化与截图；全部通过后 PR/合并/v0.7.0。

账号依赖步骤集中在本地全部完成之后处理。未执行项均为未验证。每次启动禁止自动重置；原始附件与密钥不入库。

## 审计发现

- SQLite BEGIN IMMEDIATE 需对应 PostgreSQL 事务级 advisory lock 与模拟时钟行锁，保留数据库唯一约束。
- 0002 暂停布尔常量及0002/0004 SQLite 条件索引通过 Alembic 方言实现适配，不改历史文件。
- 当前每客户端 SSE 快照与暂停模拟器3秒数据库轮询会持续消耗免费数据库计算，需改为订阅共享快照及暂停事件等待。
- 当前所有写 API 公开，云端上线前须统一后端鉴权。
- 当前 REST/EventSource 使用本地代理；采用浏览器直连 Render HTTPS，无 Pages Function 代理。

## 证据

M6.2双数据库及M6.3本地生产启动验证已通过，具体范围和结果见下文。M6.4—M6.7及最终公网门禁仍未完成；不能将本地证据当作公网验收。

## M6.1 审计结论

基线已确认M5 PR#6合并，v0.6.0指向772abe31d58b416f69aca8685d902138429172d7，合并后CI46861326120完整通过。分支创建前工作区干净。三平台采用Free默认域名；具体额度、冷启动和构建口径已记录在CLOUD-DEPLOYMENT。本地独立PostgreSQL16容器已健康启动，仅绑定127.0.0.1，测试凭证及数据不入库。阶段调研结束，进入实现和回归。

初次双库检查：原SQLite74通过；PostgreSQL73通过/1失败，失败仅为测试末尾SQLite专用PRAGMA外键检查。保留原SQLite断言，PostgreSQL增加逐表逐外键孤儿记录检查；失败项已单独复验通过，完整回归正在重跑。新增UTC/部分唯一索引/事务回滚/MVCC读快照/连接失效恢复及确定性重置检查已在真实PostgreSQL通过；最终汇总以阶段完成后的报告为准。

## M6.2 本地验收通过

真实数据库：本项目独立本地Docker PostgreSQL **16.16 / UTC**，仅127.0.0.1:55432；每例随机schema隔离。固定116个源码文件的SHA256清单，在完整测试前后逐项相同比较。0001—0004与v0.6.0字节不变；领域结构仍14表，head0004。

| 门禁                        | 实际结果                                                                                                   |
| --------------------------- | ---------------------------------------------------------------------------------------------------------- |
| 原有业务+新增PostgreSQL回归 | **95通过**，439.19秒；包含迁移往返、带数据回填、Seed/Reset、幂等/并发告警与火灾、回滚、UTC、MVCC及连接恢复 |
| SQLite pytest               | **93通过、2跳过**，98.03秒；两项为PostgreSQL专属MVCC/连接终止恢复，已在上述真实数据库运行通过              |
| Vitest / Playwright         | **9 / 20通过**；六模块、D01—D06、失败态、SSE降级恢复和桌面布局                                             |
| 完整manage check            | 退出码0；Ruff、mypy35文件、ESLint、TypeScript、Prettier、生产构建全部通过                                  |
| OpenAPI一致性               | manage openapi --test退出码0，业务契约未漂移                                                               |
| 实际截图                    | 本轮Playwright总览1920×1080截图已人工查看，业务/三维布局正常；公网截图仍未验证                             |

新增云配置验证包含Render进程实际拒绝创建临时SQLite文件、Neon池化/直接连接必须同库、TLS、精确HTTPS Pages来源与凭证脱敏。测试入口显式隔离开发者云端.env，迁移和Seed均指向自己的随机schema。真实PG测试、来源与驱动许可已加入CI/第三方说明；e960858的远程CI46873209707已完整通过（PG95、SQLite93+2专属跳过、Vitest9、原生20和Compose20）。

失败与修复：第一轮PG因测试末尾SQLite专用PRAGMA失败，保留SQLite原断言并增加PG全库外键孤儿检查后复验；另一次运行期间改动了动态导入配置，造成新旧Settings混用，该轮未作为验收证据。随后固定源码完整重跑，取得上述95/93+2/9/20结果。源码自审覆盖事务边界、索引谓词、时间和重置回滚；属于自审，不冒充独立审查批准。Starlette上游AnyIO弃用提示1项，无业务失败。

本阶段仅通过本地双数据库门禁；云端资源、管理员会话、免费容量保护、实际HTTPS/SSE/冷启动/公网截图仍未完成，整体继续CLOUD_PENDING。

## M6.3 本地生产启动验收通过

M6.2源码已提交e9608580e8fb2849ffa1deff0822a2cbdb251d6e并推送开发分支；首次M6远程[CI46873209707](https://github.com/Strange-Men/CampusTwin/actions/runs/46873209707)的verify与postgres两作业均成功，已读取完整日志核实测试数量及原生重启/Compose持久化验收。

已接入单进程生产bootstrap、动态PORT、直接连接迁移互斥、幂等Seed、JSON日志白名单及无数据库访问的live探针；Render蓝图Free/单实例/默认域名/关闭自动部署。真实SQLite和PostgreSQL上各4项启动定向测试通过，包含空库初始化和实际进程停止/重启后的持久化。固定122个源码与配置文件后完成完整check/OpenAPI及实际Docker生产产物验证，验收前后哈希一致。SQLite97通过、2项PG专属跳过，Vitest9、原生Playwright20、Compose生产Playwright20均通过；静态/格式/类型/构建全部通过。Compose实际验证新Docker入口、就绪、契约、幂等/409、backend restart与down/up卷持久化、重置和外键。1920×1080真实应急截图已查看，布局和风险/路径正常。尚未创建云资源，整体CLOUD_PENDING。

## M6.4 统一连接与冷启动反馈（本地实现，公网未验证）

- 前端统一API基地址：`VITE_API_BASE_URL`只接受HTTPS Render来源；仅当页面本身是本机HTTP时才允许loopback HTTP；REST与EventSource共用同一`/api/v1`基地址，非法值明确失败。
- 冷启动：单次REST最长75秒，超时给出中文提示并允许手动重试；快照REST保持单飞；SSE心跳只表示连接存活，不替换业务快照；M5的9秒静默OPEN重建、CLOSED重建和5秒轮询降级全部保留。
- 页面隐藏或120秒无输入时暂停REST/SSE，保留最后一次真实快照，恢复后重新读取；不以本地数据补齐。
- Pages构建脚本`scripts/build-cloud.mjs`只允许公开变量`VITE_API_BASE_URL`，要求Render默认HTTPS域名，写入CSP/安全响应头，不创建根`404.html`、Functions或反向代理。
- 本地证据：Vitest 36项（含base 12、snapshotConnection 6、adminClient 4、auth 5及原有9项）；Playwright 20项；本机跨源生产构建验证见TEST-REPORT。真实Pages/Render未验证，云端Playwright入口在缺少URL时跳过。

## M6.5 访客只读、管理员会话与免费保护（本地实现，公网未验证）

- 服务端统一访问依赖：默认访客只读；所有POST/PUT/PATCH/DELETE（登录除外）要求Bearer；先校验Origin、JSON类型、令牌格式和限流，再进入业务事务；重置额外要求`X-Campus-Confirm: reset`。
- 会话仅保存令牌HMAC，默认30分钟UTC到期，可退出撤销，凭证轮换后旧会话失效，单进程最多5个；前端只存短期令牌到sessionStorage，密码不落地。
- 0005新增`auth_sessions`与`simulator_state.lease_expires_at`；Seed与reset保留会话，业务数据清空语义不变。
- 容量上限：遥测10000、操作1000、历史推演200；超限409并整事务回滚，模拟自动暂停，管理员重置后恢复。云端恢复模拟租约有真实120秒到期时刻，到期自动暂停，不依赖保活Ping。
- SSE改为共享快照hub：仅在存在订阅时每3秒查询一次，数据不变发送heartbeat，最多8个订阅，全部断开即停止；暂停的worker等待事件通知，不轮询数据库。
- 本地证据：新增test_access 14项覆盖访客读/写拒绝、会话过期/撤销/伪造、Origin、JSON、重置确认与限流、容量回滚与暂停、租约、worker暂停与SSE共享/上限/失败；SQLite 111通过+2项PG专属跳过，真实PostgreSQL 113通过，Vitest 36，Playwright 20。完整check与OpenAPI退出码0；同页断连恢复全部true；本机跨源生产构建1项通过；实际Compose生产20项、重启/卷持久化/reset/FK通过（revision 0005）。
- 未验证：真实Neon休眠与连接恢复、Render冷启动/restart/redeploy、Pages真实跨源、公网六场景与截图。整体继续保持CLOUD_PENDING。

## M6.4/M6.5 远程门禁

代码提交`08c220c`推送后，push与pull_request两次完整CI均通过：[47063500469](https://github.com/Strange-Men/CampusTwin/actions/runs/47063500469)与[47063652219](https://github.com/Strange-Men/CampusTwin/actions/runs/47063652219)，verify与postgres两作业成功。verify实际执行OpenAPI一致性、完整check（含20项Playwright）、verify-runtime与真实Compose；postgres作业执行真实PostgreSQL业务、并发与新增访问/容量测试。CI不包含真实云资源和公网跨源；本机跨源验证单独执行。PR [#7](https://github.com/Strange-Men/CampusTwin/pull/7)已创建，未合并main。
