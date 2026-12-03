# 架构与技术决策

Monorepo、前后端分离、模块化单体：一个 FastAPI 进程、SQLite 数据库和 React 浏览器客户端，不引入消息队列或缓存服务。

```mermaid
flowchart LR
  Seed[固定模拟引擎] --> Contract[统一适配契约]
  API[FastAPI API] --> Service[Service 状态映射 / 后续风险规则]
  Contract --> Service
  Service --> Repo[Repository / SQLAlchemy]
  Repo --> DB[(SQLite / Alembic)]
  DB --> Snapshot[共享快照]
  Snapshot --> Transport[REST / SSE]
  Transport --> Store[API Client / Zustand]
  Store --> UI[Ant Design / ECharts]
  Store --> Scene[Three.js / R3F]
```

## 锁定技术组合

| 层             | 选择                                                                | 理由                         |
| -------------- | ------------------------------------------------------------------- | ---------------------------- |
| 运行时         | Python 3.12、Node 22.22.0、pnpm 11.25.0、uv 0.9.13                  | 锁文件和一致环境             |
| 前端           | React 19.3.1、TS 5.9.3、Vite 7.3.8、Ant Design 6.1.0                | 桌面管理交互                 |
| 三维/图表/状态 | Three 0.181.2、R3F 9.8.2、ECharts 6.0.0、Zustand 5.0.9              | 程序化校园和共享状态         |
| 后端           | FastAPI 0.121.2、Pydantic 2.12.4、SQLAlchemy 2.0.44、Alembic 1.17.2 | 严格契约、同步事务与迁移     |
| 通信           | REST + 3 秒 SSE 快照，失败时 5 秒轮询                               | 单进程原型简单可恢复         |
| 验证           | pytest / Vitest / Playwright，Ruff / mypy / ESLint / Prettier       | 数据、类型、构建和浏览器测试 |

完整精确依赖以两个锁文件为准。[R3F 官方说明](https://r3f.docs.pmnd.rs/getting-started/installation) Fiber 9 配对 React 19；安装时包元数据为 React/DOM `>=19 <19.4`、Three `>=0.156`，所选组合满足。[Vite Node 要求](https://vite.dev/guide/) 为 20.19+ / 22.12+，统一选择 22.22.0。实际测试结果见 M0 报告。

## 分层

API 管协议、状态码与请求 ID；Service 管事务、幂等和状态映射；Domain 管实体、约束和适配契约；Repository 管对象、遥测及总览数据库操作；Infrastructure 管配置、连接与 UTC 类型。不增加通用仓储抽象。

同步 Session 路由由 FastAPI 线程池执行；SSE 每轮在线程中开短 Session，序列化后关闭，不持有长事务。SSE 是完整状态快照，没有事件恢复游标，重连读取当前状态。多进程、大吞吐和事件顺序不在 M0 目标内。

CI固定Ubuntu24.04，避免ubuntu-latest升级到26.04后超出Playwright1.56.1支持范围；Node与浏览器版本仍按锁定组合运行，不跳过Smoke。

## 决策

1. SQLite 默认启用外键与忙等待。模型不使用数据库专用业务 SQL。迁往 PostgreSQL 要增加 psycopg、适配原生带时区时间类型并重跑迁移和约束测试；当前不声称已支持生产 PostgreSQL。
2. 禁止 create_all，schema 全部通过 Alembic；Seed 幂等，reset 按 FK 逆序清理并同事务恢复。
3. 数字对象注册表给建筑和设备的遥测引用提供真实 FK；前端模型用同一 ID。道路为装饰，建筑位置、尺寸和业务状态从 API 获取。
4. 固定种子及模拟时钟保证重复演示，不将墙上时间冒充实时运行数据。
5. 本机与容器映射端口默认绑定 loopback。M6起增加单一演示管理员：访客默认只读，所有写API由服务端Bearer会话保护，短期可撤销，凭证只在服务端ENV；公网部署仍要求精确来源、限流和免费容量保护，不能只靠隐藏按钮。
6. 失败展示服务错误，不用前端业务假数据兜底；SSE 断开后从同一后端 REST 轮询。

成功响应 `{data,request_id}`，错误 `{error:{code,message},request_id}`。请求 ID 同时写响应头及日志，日志只含方法、路径、状态和耗时，不记录请求体或凭证。数据库错误不泄露 SQL。

## M6 访问与云适配

一个FastAPI进程仍承载全部六模块。访问依赖在路由前校验Origin、JSON类型、令牌、限流和重置确认；写会话与业务事务在同一Session上按需取得写锁，避免退出/重置竞态。SSE改为共享快照hub：仅在存在订阅时每3秒查询一次，数据不变发送heartbeat，全部断开即停止；暂停的模拟worker等待事件通知，不做数据库轮询。云端恢复模拟有短期租约，容量到顶自动暂停，不使用保活Ping。上述机制不改变采样幂等、质量/过期隔离、告警状态机、A\*与事务回滚规则。
