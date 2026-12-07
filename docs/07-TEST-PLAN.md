# 测试策略与验收矩阵

测试优先验证真实约束和数据链路；不为测试放宽规则，不以 mock UI 证明后端闭环。当前实际次数、范围和结果见TEST-REPORT与各阶段报告，不能把本计划当作测试已执行的证据。

| 层     | 检查                                                                | 数据隔离与证据                                   |
| ------ | ------------------------------------------------------------------- | ------------------------------------------------ |
| 数据库 | 迁移升/降/升、Alembic 漂移、FK、状态/容量/单位约束、Seed 幂等和重置 | pytest 临时数据库，不使用 create_all             |
| 后端   | 建筑/总览、请求 ID、404/422/409、幂等冲突、质量/时序隔离、OpenAPI   | TestClient 访问真实迁移/Seed库                   |
| 前端   | 响应解包、错误码/请求ID、失败不得回退假数据                         | Vitest 针对 Client 合约                          |
| 静态   | Ruff、mypy strict、ESLint、TS strict、Prettier、锁文件              | CI 与本地相同命令                                |
| E2E    | 真实API→页面、WebGL上下文、模型射线点击、档案、遥测POST与SSE        | Playwright 自动管理独立 e2e.db，截图及失败 trace |
| 部署   | 干净克隆安装、本机启停/重置、Docker构建/健康/代理/持久化            | 按 README 实际执行，记录环境限制                 |

## M0 验收对照

| 用户标准       | 实现证据                             | 验证方式                                      |
| -------------- | ------------------------------------ | --------------------------------------------- |
| 1 全新安装启动 | 锁文件、setup、Compose               | 新目录干净克隆/构建，实际结果见报告           |
| 2 前后端健康   | /health、页面、容器检查              | HTTP200、ready、Compose healthy               |
| 3 迁移和Seed   | 0001 + seed.py                       | 临时库升降级/Seed计数/幂等                    |
| 4 建筑API      | /buildings/bld-library               | API值与同库Building比较                       |
| 5 交互三维     | 数据驱动 CampusScene                 | 真实WebGL、空白取消与模型点击选择             |
| 6 最小闭环     | 稳定ID、API与档案一致                | Seed→DB→API→三维，POST映射后SSE更新           |
| 7 质量门槛     | tests与check脚本                     | 后端/前端/TS/build/Smoke均实际通过            |
| 8 文档一致     | OpenAPI快照、Alembic check、人工审查 | 导出check、迁移漂移测试、路由状态比对         |
| 9 路线与Demo   | 06/08文档                            | M1—M5目标/依赖/验收/退出、六场景API/DB/UI矩阵 |

## 后续场景退出检查

D02：人数边界、告警并发去重、操作状态机、清除再解决；D03：小时/时区边界、缺数/零值与单位、异常基线；D04：温度/功率边界、维护建议与恢复；D05：A\*与Dijkstra代价一致、风险节点/边阻断、起点出口相同、不可达与确定性；D06：定位/搜索/漫游中断、刷新直达路由、共享选择。

断线需验证 SSE→轮询→SSE，错误不得伪装健康；reset 后验证初始对象、能耗与空事件表。M5 执行全套场景并报告观测到的性能，不与申报书未测指标等同。macOS 原生启动、真实硬件及长时间负载若未执行必须标“未验证”。

## M4 实际覆盖

新增test_guide.py验证数据库建筑介绍/状态与共享入口、合法路径、只读、火灾阻断/恢复、缺入口503以及D03同小时校园12采样/完整覆盖。guide.spec.ts验证搜索、平滑相机中间/结束位置、暂停/继续/滚轮中断/下一站、活动风险、503重试及六模块1366×768无页面溢出；1920×1080实际截图需人工审阅。构建分包后另启生产preview复用D01/D06与六模块布局回归，验证实际产物可运行；完整check和远程CI仍是阶段门禁。

## M5 最终门禁

完整check包含全部后端、前端、浏览器、静态/格式/构建；OpenAPI另执行--test。新增delivery.spec.ts逐场景真实1920×1080截图，既有完整闭环断言继续保留。verify-runtime实际保持浏览器页面、停启API，覆盖代理静默断流、CLOSED重建、最后有效状态与错误、同页SSE恢复/时钟告警持久化、重置及启停。verify-compose实际构建两镜像、health、生产资产/代理、六场景API与DB、重放与409、重启及down/up卷持久化、重置/FK，然后用external配置执行同一整套浏览器测试；不启动第二套开发服务器。

干净安装从远程M5开发分支的新目录检出，确认空venv/node_modules，按锁文件setup、启停/重启/持久化/重置并执行完整check。结果、测试提交与环境记录在TEST-REPORT，CI必须实际执行runtime和Compose门禁；无法运行的系统不得写已验证。

## M8 精细校园与入口级路网

- 构建：`python scripts/build-campus-layout.py --check` 必须通过；校验 30 栋/30 入口、14 重点参考覆盖、30 栋无穿模、全图连通、6 个业务入口 ID 与 D05 第一跳。
- 后端：导航节点数等于生成文件；30 入口；24 个 `ent-` 节点 `building_id=null`；6 个业务入口从三个校门可达；任意可通行边不穿 30 栋 footprint、东湖/西湖；D05 历史边 ID 与默认起点不变；GuideService 仍为 6 站。
- 前端：Vitest 校验 30 栋 6/8/16、14 LOD2、30 入口 2m 内、无 navigation 字段、12 个非业务标签；`blockedEdges.test.ts` 校验默认只取入口/起点/出口相邻可通行边、showAll 使用实时 accessible 计数、已选 ID 不因过滤丢失。
- 应急 UI：Playwright 校验默认远端边不出现、showAll 后可搜索到全部通道、D05 触发/重跑传递 blocked_edge_ids、切换事件建筑清空并提示；场景统计、入口视角、D05 起点过滤与无 console error。
- 性能：本机硬件 GPU（生产构建预览、AMD Radeon D3D11、1920×1080）记录 60.67fps/233 calls/137,756 tris；SwiftShader 14.67fps 仅软件参考（status=unverified），不给 CI 增加 fps 硬断言。
- 门禁：`manage.py check`、`openapi --test`、`verify-runtime`（冻结 Node 22.22.0）、`verify-compose`；性能记录 draw calls/triangles/fps 并注明渲染器，不虚报。
