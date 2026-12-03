# CampusTwin 免费云部署

状态：**CLOUD_PENDING**；尚无已验收的公网地址。部署目标仅为本项目 Cloudflare Pages Free、Render Free、Neon Free，禁止购买域名或升级套餐。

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

完整环境变量、故障排查、重置与回滚操作在实现验证后补齐；目前未验证。

## 后端启动与配置（M6.3）

现有backend/Dockerfile继续使用锁定Python3.12.12/uv0.9.13/uv.lock，入口改为app.infrastructure.bootstrap。启动顺序为严格配置检查→直接连接上的迁移互斥锁→Alembic upgrade head→同事务幂等Seed→单进程Uvicorn；监听0.0.0.0及平台PORT（本地默认8000）。仅对幂等初始化的临时连接失败重试3次，业务写请求不自动重放。启动和重新部署均不执行reset。

Render探针设为 **/api/v1/live**，只验证应用进程，不访问数据库；**/api/v1/health**验证实际数据库、迁移及业务初始化，供人工/API验收。暂停模拟及SSE订阅预算另在M6.5实现，当前不能据此宣称Neon已经可空闲休眠。云日志使用JSON字段白名单，不记录请求正文、Authorization、连接串、查询参数或异常正文；未知路由日志只记unmatched。

| 环境变量                      | 平台与取值                                                                                                                           |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| CAMPUS_DEPLOYMENT             | Render设为cloud；即使忘记此项，检测到RENDER=true也禁止SQLite回退                                                                     |
| CAMPUS_DATABASE_URL           | Render私密变量：Neon同一数据库的-pooler运行连接，PostgreSQL URL，sslmode=require或verify-full；建议保留控制台channel_binding=require |
| CAMPUS_MIGRATION_DATABASE_URL | Render私密变量：上述同一端点/数据库的直接连接，不含-pooler，TLS必需；仅用于Alembic与初始化                                           |
| CAMPUS_CORS_ORIGINS           | Render：JSON数组，仅实际Pages HTTPS来源，无通配符、路径或尾斜杠                                                                      |
| CAMPUS_ADMIN_USERNAME         | Render：默认demo-admin；单一演示管理员角色                                                                                           |
| CAMPUS_ADMIN_PASSWORD         | Render私密变量：至少20字符，禁止VITE\_前缀或打包到前端                                                                               |
| CAMPUS_SESSION_SECRET         | Render私密变量：至少32字符；蓝图generateValue生成，禁止客户端使用                                                                    |
| CAMPUS_LOG_LEVEL              | Render：INFO                                                                                                                         |
| PORT                          | Render平台提供；不得绑定127.0.0.1，程序支持动态端口                                                                                  |
| VITE_API_BASE_URL             | Pages公开构建变量：Render服务HTTPS来源；本地为空保持/api代理。前端适配在M6.4实现                                                     |

render.yaml固定Free、单实例、Oregon、Dockerfile与存活探针，自动部署关闭以免半成品上线。部署时仅在新建CampusTwin项目中创建资源；先核对同名资源归属，不能让蓝图绑定未知既有服务。最终合并后将本项目服务切至main并手动部署指定提交。配置来源：[官方蓝图规范](https://render.com/docs/blueprint-spec)、[官方JSON Schema](https://render.com/schema/render.yaml.json)、[Web Service端口要求](https://render.com/docs/web-services)。这些配置通过不等同于Render公网验收。

管理员会话/权限尚在M6.5实施；在该项和全部本地门禁通过前，不创建公开演示服务。真实账号配置步骤、故障排查、重置与回滚将在最终部署前整合为一份操作清单。
