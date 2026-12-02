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
