# CampusTwin 0.6.0 测试报告

功能/截图验收提交：9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7。最终交付提交用git rev-parse v0.6.0^{}解析；[M5 PR #6](https://github.com/Strange-Men/CampusTwin/pull/6)的当前HEAD完整CI和审查记录是远程发布门禁，不以历史CI代替。

## 实际执行结果

| 门禁           | 命令 / 范围                                                                                         | 结果与证据                                                                                                                           |
| -------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| 后端全量       | backend/.venv Python -m pytest -q                                                                   | 74通过；真实迁移/Seed临时库、约束/时区/质量/幂等/并发/回滚、告警、能耗/设备、应急/A\*、导览                                          |
| 前端全量       | pnpm test                                                                                           | 9通过；响应解包/错误码/取消/非JSON/网络错误、共享漫游状态与路线播放                                                                  |
| 浏览器全量     | pnpm test:e2e                                                                                       | 20用例，包含D01—D06、真实WebGL射线、完整处置/恢复、错误/断线/重复/慢帧/1366布局与6张高清原图                                         |
| 静态与格式     | Ruff check+format、mypy strict、ESLint、tsc、Prettier                                               | 干净检出完整check全部通过，mypy34源文件                                                                                              |
| 生产构建       | pnpm build                                                                                          | 通过；最大入口420.61kB，Three/图表/页面分包，无提高500kB警告阈值，不据此宣称FPS                                                      |
| OpenAPI        | python scripts/manage.py openapi --test                                                             | 通过；容器实际/openapi.json也与docs/openapi.json精确相等                                                                             |
| 远程CI         | 08c220c push/PR两次运行                                                                             | 47063500469与47063652219均成功；verify含OpenAPI/check/20项Playwright/runtime/Compose，postgres含真实PostgreSQL全量；CI不含真实云资源 |
| 迁移/Seed/重置 | pytest迁移往返/漂移、CLI/API reset、FK                                                              | 0004、6建筑/12设备/306遥测/288小时用量/17节点/66边，告警/事件/推演为空；已交付0001—0004历史内容未改                                  |
| 同页故障恢复   | python scripts/manage.py verify-runtime                                                             | 启动/停API/降级与错误/重启/SSE恢复/timeOrigin/持久化/重置/停止全部true；[JSON](evidence/runtime.json)                                |
| 实际Compose    | python scripts/manage.py verify-compose                                                             | 构建/healthy/生产资产代理/契约/API与DB/幂等409/重启/跨down-up卷/重置FK/生产浏览器20项全部通过；[JSON](evidence/compose.json)         |
| 干净远程安装   | 新目录git clone开发分支9faf5b5；空venv/node_modules执行setup/start/restart/stop/reset/openapi/check | 全部通过；完整check的74/9/20及静态/格式/构建，最后git status为空；[JSON](evidence/clean-install.json)                                |
| 视觉审查       | 实际浏览器1920原图逐张检查，1366六页回归、失败/空/加载/恢复状态                                     | 六张原始PNG、SHA256/尺寸/捕获时间见[manifest](screenshots/manifest.json)；未生成软件效果图                                           |

20是不同浏览器用例数；同一套用例在干净原生服务与Docker生产页面分别执行，不把重复执行计作40种用例。check依次执行所有静态、后端、前端、构建、格式和浏览器检查，任一步失败即退出。

## 环境与可重现命令

Windows本机：Python3.12.12、Node22.22.0、pnpm11.25.0、uv0.9.13；Docker Linux Engine29.9.3、Compose5.7.0、Buildx0.38.1；Playwright1.56.1 Chromium/SwiftShader，固定Seed25。干净检出复用宿主工具链和依赖缓存，项目venv/node_modules从空目录安装，不声称新装操作系统或离线安装。Linux远程结果以M5 PR当前HEAD的GitHub Actions完整门禁为准；macOS原生未验证。

先停止8000/5173服务，在安装好README工具链的项目目录执行：

```sh
python scripts/manage.py setup
python scripts/manage.py check
python scripts/manage.py openapi --test
python scripts/manage.py verify-runtime
python scripts/manage.py verify-compose
```

本机/Compose验证只操作自己创建的进程/随机项目，拒绝接管已有端口。Compose验证后删除该测试卷，跨down/up持久化在删除前已实际验证。日常docker compose down保留演示卷；不要用--volumes结束需要保留数据的个人演示。PowerShell入口为scripts/setup.ps1、start.ps1、stop.ps1、reset.ps1、test.ps1，脚本需要README所列工具可执行。

## 失败、修复与复验

1. 真实停机验证先在15秒降级断言失败，再在20秒恢复断言失败：代理可能保留失效OPEN，或错误后CLOSED不自动恢复。修复消息超时和CLOSED重建后同一页面、持久化及重置全部通过；未增加断言超时。
2. 首次新增20浏览器运行19通过/1失败：新D05用例错误地要求原值等于233.2，实际233.19202405202648。修正为路径节点及逐边代价精确相等、显示一位小数；D01/D05定向2项与实际Docker完整20项、干净检出完整20项均通过；业务规则未放宽。
3. 首次工作区check在矩阵Prettier失败，后端74/前端9/静态/构建已通过；修正格式后干净检出完整check通过。该失败执行不标为完整通过。
4. 首次Compose在创建资源前因自动化进程缺少ProgramFiles而未发现已安装插件；为该子进程设置标准目录后Compose/Buildx可用，实际构建及全部验证通过。首次等待容器门禁的干净安装只完成准备，不计作成功；新的远程检出才是最终clean-install证据。
5. Starlette测试依赖出现anyio BlockingPortal弃用警告，不影响74项结果；未隐藏警告，未删断言或跳过用例。

## 性能观测与限制

verify-runtime通过本机Vite代理串行请求snapshot40次，固定6建筑/12设备/初始模拟库，观测p50=14.86ms、p95=250.65ms。计时包含本机进程调度与代理，期间存在依赖安装活动，样本量小；不是并发/长时间生产负载基准，也不是IoT指令延迟、灾害精度或跨端帧率。相关原始观测存于runtime.json，不将原申报书指标写成已通过。

补充交付入口/打包复核：实际PowerShell setup.ps1通过锁文件安装、迁移/Seed；自动化环境补齐缺失PATHEXT后可按README前置条件解析python命令，未修改系统配置。开发缓存.mypy_cache/.pytest_cache/.ruff_cache加入Docker忽略规则后，双镜像实际复建通过；不把BuildKit缓存增量传输字节当作镜像大小或完整源码大小。最终工作区通过test.ps1调用同一manage.py check全量门禁。

## M6.2 本地双数据库回归（2026-12-02）

固定源码完整运行：真实PostgreSQL16.16/UTC **95通过**（439.19秒）；SQLite **93通过、2项PG专属跳过**（98.03秒）；Vitest **9通过**；Playwright **20通过**（3.9分钟）。manage check与openapi --test均退出0，Ruff/mypy35/ESLint/TypeScript/Prettier/生产构建通过。源码116文件验收前后SHA256一致，0001—0004未变，M5原有业务断言保留。

PG新增验证：UTC偏移及微秒、真实条件唯一索引、全库外键孤儿检查、事务回滚、重置序列回滚、确定性采样ID、并发操作/告警/事件幂等、重复读快照以及仅终止自身连接后的pre_ping恢复。每例创建随机ct_test_schema，finally仅删除该schema；不会使用开发者云端.env。

初轮SQLite专用PRAGMA在PG失败，已保留原SQLite断言并增加PG等价检查。运行中修改配置造成的一轮结果作废，随后固定源码重跑取得上述结果。云配置16项包括实际Render进程拒绝SQLite回退；详细范围见[M6报告](M6-REPORT.md)。本节不是公网、Neon实际休眠或M6最终验收证据。

## M6.3 生产启动与实际Docker验证

新的bootstrap在SQLite和真实PostgreSQL各4项定向测试通过：空库迁移/Seed、动态端口真实进程、重复启动不覆盖业务数据、实际停止/重启后保留描述标记、无数据库访问live探针及日志敏感字段排除。完整本地check为SQLite97通过+2项PG专属跳过、Vitest9、原生Playwright20，OpenAPI/静态/类型/格式/构建均通过；实际Compose生产20浏览器及backend重启、down/up卷持久化、Seed/重置/FK与幂等/冲突全部通过。122个源码与配置文件验收前后哈希一致；实际1920×1080应急截图已人工查看。

M6.2提交e960858的[CI46873209707](https://github.com/Strange-Men/CampusTwin/actions/runs/46873209707)两个作业全绿；解码日志核实PG95、SQLite93+2、Vitest9、20原生和20Compose，以及真实原生API重启/同页SSE恢复/持久化。M6.3本地证据不代表Render/Neon公网或实际休眠已经通过。

## M6.4/M6.5 本地回归（2026-12-03）

本轮在M6.4/M6.5收尾源码上执行，保留M5全部业务断言，未降低鉴权或放宽规则。

| 门禁           | 命令 / 范围                                                                 | 实际结果                                                                                                                                                                                              |
| -------------- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 后端 SQLite    | backend/.venv Python -m pytest -q                                           | 111通过、2项PG专属跳过；新增test_access 14项，覆盖访客写入拒绝、会话过期/撤销/指纹轮换、Origin/JSON/重置确认、登录/写/读/重置限流、容量回滚与暂停、云端租约、暂停worker不轮询及SSE共享/心跳/上限/故障 |
| 真实PostgreSQL | 同一pytest，CAMPUS_TEST_POSTGRES_URL指向本地PostgreSQL16.16、随机schema隔离 | 113通过（最终源码518.90秒），包含新增访问与容量测试                                                                                                                                                   |
| 前端单元       | pnpm test                                                                   | 36通过；base 12、snapshotConnection 6、adminClient 4、auth 5及原有9项                                                                                                                                 |
| 浏览器业务     | pnpm test:e2e                                                               | 20通过（约4.3分钟），D01—D06、WebGL、断连恢复与截图断言保留                                                                                                                                           |
| 静态/类型/构建 | Ruff、ruff format、mypy、ESLint、tsc、Prettier、生产构建                    | 全部通过；mypy 45源文件                                                                                                                                                                               |
| OpenAPI        | python scripts/manage.py openapi --test                                     | 通过；快照新增/auth/login、/auth/logout、/auth/session                                                                                                                                                |
| 远程CI         | 08c220c push/PR两次运行                                                     | 47063500469与47063652219均成功；verify含OpenAPI/check/20项Playwright/runtime/Compose，postgres含真实PostgreSQL全量；CI不含真实云资源                                                                  |
| 完整check      | python scripts/manage.py check                                              | 本轮通过（见下）；执行Ruff、格式、mypy、pytest、lifecycle、ESLint、TS、Vitest、构建、Prettier、20项Playwright                                                                                         |
| 同页故障恢复   | node scripts/verify-runtime.mjs                                             | 全部true：自有进程启停、API重启、同页SSE恢复、页面保留、持久化、重置、访客写拒绝；snapshot 40次串行p50=17.39ms、p95=64.58ms（含本机代理，不是生产负载基准）                                           |
| 本机跨源浏览器 | node scripts/verify-cross-origin.mjs                                        | 1通过（20.6秒）；生产静态构建http://localhost:5173直连http://127.0.0.1:8000，访客读取与SSE、管理员登录、D02写入、退出与写禁用均成功，不是Vite同源代理                                                 |
| 实际Compose    | python scripts/verify_compose.py                                            | success=true；两镜像实际构建、health、OpenAPI一致、访客写401、API/DB计数、重放/409、backend restart、down/up卷持久化、reset/FK；生产页面20项浏览器通过（2.9分钟），revision 0005                      |

机制说明：故障注入测试改用带合法管理员会话的统一`failing_client`，恢复原500注入和事务回滚断言，没有把预期改成401。`test_access`通过遍历实际写路由参数化验证未授权全部401；拒绝请求前后业务表计数不变。ESLint会话纯度修复改为存储层定时器到期清除会话，并新增单元测试证明到期后不可写。

限制：真实Pages/Render/Neon、自然休眠、公网跨源、Render restart/redeploy与公网截图均未执行；云端Playwright配置在缺少真实URL和凭证时跳过，不构成本轮通过证据。
