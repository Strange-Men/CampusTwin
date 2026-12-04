# CampusTwin 交付进度

M5 已封板：main/v0.6.0=772abe31d58b416f69aca8685d902138429172d7，[合并后完整CI46861326120](https://github.com/Strange-Men/CampusTwin/actions/runs/46861326120) 全部通过，PR#6已合并。

**当前 M7：已合并 main 并上线（2026-12-04）**，`main` HEAD `ec214ee`（M6 `bdfc435`、M7 `ec214ee`），标签 `v0.7.0`/`v0.8.0` 已推送。Cloudflare Pages 生产分支已切 `main`，生产部署 `9d5991d4` 成功（2分41秒）；Render 已切 `main`，手动部署 `ec214ee` 成功（41.1秒），health `revision 0005`。生产数据原为 M6：已一次性校正 6 栋建筑名称/坐标、20 个导航节点，删除 46 条旧边，最终 20 节点/46 边/3 条不可通行边，保留遥测、告警与 occupancy；公网 API 已返回 M7 名称与导航规模。公网入口 `https://campustwin-4t8.pages.dev`，页头右上角“管理员登录”。未重新跑完整公网六场景；M7 本地/Compose/CI 证据见[M7报告](M7-REPORT.md)，上线详情见[云部署说明](CLOUD-DEPLOYMENT.md)。

**M8：开发完成，分支已推送，PR 未创建（认证不可用），未部署（2026-12-04）**。开发分支 `codex/m8-detailed-campus`，基于 `main` `79e5cac`，已推送 `origin`；本机 GitHub CLI 未登录，按约定不伪造 PR。创建链接：https://github.com/Strange-Men/CampusTwin/compare/main...codex/m8-detailed-campus?expand=1 。PR 正文见 [M8-PR-BODY.md](M8-PR-BODY.md)。30 栋建筑按 6 业务 / 8 建筑地标 / 16 背景分层，30/30 有入口；6 个业务入口 ID 保持 `nav-library`/`nav-teaching`/`nav-lab`/`nav-sports`/`nav-canteen`/`nav-dorm`，24 个静态入口为 `ent-{building_id}` 且 `building_id=null`。统一导航图 280 节点 / 584 条有向边（560 可通行、24 历史/停用边），30/30 入口从至少一个校门可达，6 个业务入口从三个校门可达；任意可通行边不穿 30 栋 footprint、东湖或西湖。D05 默认起点、3 个集合点、6 条历史边 ID 与 D01—D06 规则不变；因校验背景 footprint，默认路径绕开第二教学楼/中专楼/办公楼组。`python scripts/build-campus-layout.py --check`、`manage.py check`、`openapi --test`、`verify-runtime`（Node 22.22.0）、`verify-compose` 均通过；后端 113 通过 + 2 项 PG 专属跳过、Vitest 41、Playwright 22（含新增 M8 2 项）通过。M8 截图与性能记录见 [M8 报告](M8-REPORT.md) 和 [screenshots/m8](screenshots/m8/README.md)；远程 CI `5255120` 已通过（[run 47343493054](https://github.com/Strange-Men/CampusTwin/actions/runs/47343493054)），最新文档提交 `20d971e` 的 run 47346551705 在报告时仍 in_progress。公网部署不在本阶段，未合并 `main`。

**M6：COMPLETED / ACCEPTED（2026-12-03 真实公网验收通过）**，开发分支 codex/m6-cloud-deployment，PR #7 待按发布流程合并。公开演示 Pages `https://campustwin-4t8.pages.dev` → Render `https://campustwin-api.onrender.com` → Neon Free（PostgreSQL 18.7）。按用户M6授权，在保留六模块和D01—D06的基础上完成Cloudflare Pages Free、Render Free和Neon Free部署与公网验收；v0.7.0由合并后的标签发布。详见[M6阶段记录](M6-REPORT.md)与[云部署说明](CLOUD-DEPLOYMENT.md)。

M6.1审计已提交054a7c9；M6.2本地双数据库门禁通过：真实PostgreSQL16.16的95项、SQLite93项+2项PG专属跳过、Vitest9和Playwright20，以及完整check/OpenAPI/构建均通过。116个源码文件在验收前后哈希一致，历史迁移未改。M6.2提交e960858已推开发分支，完整CI46873209707已全绿，PG95/SQLite93+2/9/20原生/20Compose及真实恢复日志已核实。M6.3本地生产启动验收完成：SQLite/PG各4项真实启动测试、完整check（97+2/9/20）、OpenAPI、实际Compose生产20及重启/卷持久化通过，122源码哈希一致。M6.3提交0039ac3已推送开发分支，CI运行47055027396的verify与postgres两作业均成功。M6.4/M6.5本地实现与回归已完成：访客只读、管理员短期可撤销会话、Bearer写保护、Origin/JSON/重置确认、登录/写/读/重置限流、容量上限与自动暂停、云端模拟租约、SSE共享快照与心跳、暂停worker零轮询、页面隐藏/闲置断连、统一HTTPS API地址与75秒冷启动反馈；SQLite 111通过+2项PG专属跳过、真实PostgreSQL 113通过、Vitest 36、Playwright 20；完整check与OpenAPI退出码0，本机跨源生产构建1项通过，verify-runtime全项true，实际Compose生产20项与重启/卷持久化/reset/FK通过。代码提交08c220c的push与PR两次CI（47063500469、47063652219）verify/postgres均成功；PR #7已创建，未合并。真实Pages/Render/Neon、休眠恢复与公网截图在 M6.4/M6.5 时点仍未执行，整体当时保持CLOUD_PENDING；M6.6/M6.7 已于2026-12-03完成，见下段。

M6.6/M6.7 已完成并实测：`python scripts/manage.py check` 退出码0（Ruff、格式、mypy 45文件、SQLite 111通过+2项PG专属跳过、lifecycle 6、ESLint、tsc、Vitest 36、生产构建、Prettier、Playwright 20）；真实PostgreSQL 113通过（518.90秒，随机schema隔离）；`openapi --test` 退出码0（含 `/auth/login`、`/auth/logout`、`/auth/session`）；verify-runtime全true；本机跨源1项；实际Compose 20项 success；远程CI 47055027396、47063500469、47063652219、47065794950、47065801500均成功；新增test_access 14项。2026-12-03三平台Free资源实际创建：Pages `campustwin`（https://campustwin-4t8.pages.dev，生产分支codex/m6-cloud-deployment，提交5dc101b）、Render `campustwin-api`（srv-dc8j2mui0phs73crsqe0，Free/Oregon/Docker/单实例）、Neon `campustwin`（PostgreSQL 18.7）。公网 `pnpm test:cloud` **1 passed，49.4秒**；health `revision 0005`；Render restart（17:40）与redeploy（32.6秒）后D02告警`alt-7d5e91…`保留；空闲18.5分钟后Neon `ENDPOINT INACTIVE`，首次唤醒28.02秒、health 0.69秒；六张1920×1080原图见[docs/screenshots/cloud-m6](screenshots/cloud-m6/README.md)。Render账单为Hobby、`No card on file`、免费小时0.55/750，未产生费用。剩余发布动作：合并PR #7、切换Pages生产分支到main并重新部署、发布v0.7.0；未执行前不宣称已合并或已发布。

功能验收提交9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7，六模块共享数据/告警/三维，M5本机、实际Docker、干净远程检出全部门禁已通过。最终远程CI、审查、合并和版本发布以[M5 PR #6当前HEAD的Checks](https://github.com/Strange-Men/CampusTwin/pull/6/checks)及标签v0.6.0为准；这些发布动作必须在完整门禁通过后执行。

| 阶段 | 实际验收与远程记录                                                                                                                                                 |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| M0   | PR#1，HEAD9538323完整CI46810587034，合并fa730d9                                                                                                                    |
| M1   | 34后端/5前端/4浏览器，PR#2，CI46824529238，合并3b8a9e1                                                                                                             |
| M2   | 52后端/5前端/7浏览器，PR#3，CI46831173361，合并78f93f0                                                                                                             |
| M3   | 70后端/6前端/9浏览器，PR#4，CI46836495379，合并0254d01                                                                                                             |
| M4   | 最终74后端/6前端/14浏览器，PR#5，修复后CI46846688111全绿，合并9995ec9                                                                                              |
| M5   | 74后端/9前端/20浏览器、静态/格式/构建/OpenAPI；同页真实API断连恢复；实际Compose生产20浏览器、持久化/重置；全新远程安装完整check通过，最终远程记录见M5 PR与发布标签 |
| M8   | 30栋/30入口/280节点/584边；build --check、manage check、OpenAPI、verify-runtime、verify-compose通过；后端113+2跳过、Vitest 41、Playwright 22；PR待创建，未部署     |

M4首次CI46844214965暴露低帧率动画累计问题，修复37ac763并保持原5秒断言，最终本地74/6/14和完整CI46846688111通过后才合并。M5真实断连暴露OPEN静默失效及CLOSED不恢复，已修复并实测同页恢复/持久化；新增路径精度断言、矩阵格式和本机插件环境问题均修复复验，详细失败记录见TEST-REPORT。

五份原始材料已最终重新提取读取并核对，结题核心六模块模拟Web范围与交付一致；原件/提取正文/个人信息不入库，扩展与未测指标不冒充成果。需求、代码/API/DB/测试映射见[REQUIREMENTS-TRACE.md](REQUIREMENTS-TRACE.md)。迁移0001—0004与其验收提交逐文件比较未改。

交付索引：[M5报告](M5-REPORT.md)、[测试报告](TEST-REPORT.md)、[逐按钮演示手册](../DEMO-PLAYBOOK.md)、[六张高清原图](screenshots/README.md)、[结构化验证证据](evidence/README.md)。上下文恢复时先读AGENTS、本页和当前实际Git/PR/测试结果，不用规划或历史材料替代证据。用户已授权M1—M5连续开发与通过门禁后的自主合并，无需阶段确认。
