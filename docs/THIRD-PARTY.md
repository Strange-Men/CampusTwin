# 第三方组件与技术参考

沿用 M0 锁定技术栈，未复制外部业务系统、模型或商业素材。校园采用代码生成的示意几何，不含外部模型资产。精确依赖与传递依赖见 pnpm-lock.yaml 和 backend/uv.lock；构建分发应保留各依赖自带许可证。

| 组件                                        | 许可证        | 官方来源 / 用途                                                                             |
| ------------------------------------------- | ------------- | ------------------------------------------------------------------------------------------- |
| React、Three.js、React Three Fiber、Zustand | MIT           | 原有 React 状态与三维运行时                                                                 |
| Ant Design                                  | MIT           | 原有表格、筛选、抽屉、时间线、反馈与确认控件                                                |
| Apache ECharts                              | Apache-2.0    | 原有业务图表；[官方 dataset 手册](https://echarts.apache.org/handbook/en/concepts/dataset/) |
| FastAPI、Pydantic、SQLAlchemy、Alembic      | MIT           | 原有协议、校验、持久化与迁移                                                                |
| SQLite                                      | Public domain | 原有本地数据库                                                                              |

2026-12-02 M1 开发查阅 [SQLite 事务语义](https://www.sqlite.org/lang_transaction.html)、[唯一部分索引](https://www.sqlite.org/lang_createindex.html)。写请求在读取前取得 BEGIN IMMEDIATE 写事务，配合采样唯一键和未关闭告警部分唯一索引；并发测试验证实际行为。参考技术文档后自行实现业务规则，没有引入外部业务代码。

后续三维相机优化参考 [Three.js OrbitControls](https://threejs.org/docs/pages/OrbitControls)，继续使用现有 MIT 组件。算法和素材的实际复用在对应阶段继续记录。

M3参考[NetworkX官方A\*文档](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.astar.astar_path.html)关于可采纳启发和边权的说明，以Python标准库heapq自行实现确定性A\*，未复制NetworkX源码或引入新依赖。独立O(V²)Dijkstra用于随机有向权图及示意校园图对照。路线/风险圈与动画使用既有Three.js几何组件，无外部消防模型或物理仿真素材。

M4查阅[React lazy/Suspense](https://react.dev/reference/react/lazy)、[R3F按需渲染](https://r3f.docs.pmnd.rs/advanced/scaling-performance)、[Three.js OrbitControls](https://threejs.org/docs/pages/OrbitControls.html)和[CanvasTexture](https://threejs.org/docs/pages/CanvasTexture.html)。按现有锁定版本本地类型及真实构建验证分包配置，未升级框架。立面、树木、道路、标牌和装饰均为本项目代码生成；无新外部模型/素材或复制商业系统，保留现有依赖许可证。

M6引入[psycopg[binary]3.3.9](https://pypi.org/project/psycopg/3.3.9/)（LGPL-3.0-only）作为PostgreSQL官方驱动，版本及分发包哈希由backend/uv.lock锁定；保留wheel内驱动与其捆绑库的许可文件。数据库采用PostgreSQL16，遵循[PostgreSQL License](https://www.postgresql.org/about/licence/)。未复制外部业务代码；Alembic方言扩展和SQLAlchemy类型按既有MIT库公开API实现。云平台技术来源见[CLOUD-DEPLOYMENT.md](CLOUD-DEPLOYMENT.md)，套餐核实不等同于已部署。
