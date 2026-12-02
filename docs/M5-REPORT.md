# M5 集成验收与最终交付报告

版本0.6.0，功能验收提交[9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7](https://github.com/Strange-Men/CampusTwin/commit/9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7)。本机、干净远程检出和实际Compose门禁均已执行通过。最终远程CI与合并记录以[M5 PR #6的Checks](https://github.com/Strange-Men/CampusTwin/pull/6/checks)为准，发布标签v0.6.0解析最终交付提交；只有当前HEAD完整CI通过并完成审查后才合并、打标签。

## 实际交付

| 场景     | 完成行为                                                                           | 代码与API                                                             | API / 数据库 / UI证据                                                                                                                      |
| -------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| D01 总览 | 六建筑、道路/绿化/广场/设备点，旋转缩放平移/定位/射线选中，人数/水电/设备/告警共享 | CampusService、CampusScene、GET buildings/overview/snapshot           | test_baseline.py、smoke.spec.ts、delivery.spec.ts；真实WebGL与ID/数值联动                                                                  |
| D02 安全 | 容量比风险、活动告警去重/升级、确认、恢复后关闭及时间线；三维当前风险联动          | AlertService、SimulatorService、SafetyCenter、alerts/actions、D02     | test_safety.py、safety.spec.ts；960/800、一个活动告警、风险仍在时409、恢复/关闭记录                                                        |
| D03 能耗 | 小时水电趋势/窗口/建筑对比、覆盖与缺失、历史基线异常/建议及统一告警                | EnergyService、EnergyCenter、GET energy、D03                          | test_energy_devices.py、test_guide.py、energy-devices.spec.ts；图书馆电量2倍、全校同小时12采样、恢复保留历史                               |
| D04 运维 | 台账/归属、温度与功率阈值、故障/维护建议、详情与历史质量                           | DeviceService、DeviceCenter、GET devices、D04                         | test_energy_devices.py、energy-devices.spec.ts；85degC/110kW两故障，坏质量仅存档，74.95不误标75                                            |
| D05 应急 | 规则火灾/风险圈、A\*阻断/绕行/不可达、建议/结果持久化、三维路线及播放              | EmergencyService、domain/routing.py、EmergencyLayer、emergencies/runs | test_emergencies.py、test_routing.py、emergency.spec.ts；独立最短路对照，默认路径原值233.19202405202648m、显示233.2m；失败空路径与播放禁用 |
| D06 导览 | 建筑搜索/介绍、预设与平滑相机、六站漫游/暂停继续/下一站/手动中断，风险影响共享路线 | GuideService、GuideCenter、CameraRig、GET guide                       | test_guide.py、guide.spec.ts；慢帧按单调时间完成、恢复命名站点、浏览器返回退出漫游、503重试                                                |

统一链路为Mock IoT → 适配/持久化 → 当前状态/风险规则 → 统一告警与处置 → REST/SSE → 三维和六页面。稳定ID贯穿建筑、设备、遥测、告警、导航和推演。API边界、Service业务、Domain契约、专用Repository查询、Infrastructure配置保持模块化单体。UTC持久化、时区输入校验、Asia/Shanghai显示；坏质量/旧采样不覆盖当前值，小时用量与瞬时功率分开。

## 已执行门禁

- 干净远程clone9faf5b5：确认空venv/node_modules，锁文件安装、迁移/Seed、启停、D02 API/DB写入、API重启保留960人、重置/FK/OpenAPI、完整check通过：pytest74、Vitest9、Playwright20、Ruff/mypy/ESLint/TypeScript/Prettier/生产构建；结束git工作区干净。见[evidence/clean-install.json](evidence/clean-install.json)。
- 本机独立数据库、自有进程、同一浏览器页面停启API：超时降级/中文错误/最后有效数据、SSE主动恢复、timeOrigin不变、时钟与告警持久化、恢复/重置/端口释放全部通过。见[evidence/runtime.json](evidence/runtime.json)。
- 实际Docker双镜像构建、healthy、生产资产/代理、容器OpenAPI与快照精确一致、数据库计数/FK、D02—D05重放/冲突和导览、API restart与down/up保留卷、重置、同一套生产页面20项浏览器回归全部通过；仅清理本次随机测试项目及其卷。见[evidence/compose.json](evidence/compose.json)。
- 0001—0004与其各自已验收阶段提交逐文件比较无变化；模型漂移、迁移往返、Seed与事务约束由全量后端测试验证。
- 六张实际Compose生产页面1920×1080原始PNG逐张审阅，未修改像素；[截图索引与SHA256](screenshots/README.md)。另保留[真实停机](evidence/runtime-api-down.png)与[同页恢复并重置](evidence/runtime-recovered.png)原图。1366×768六页面布局也在生产浏览器回归中验证。

完整命令、计数、环境、失败修复和门禁范围见[TEST-REPORT.md](TEST-REPORT.md)。演示按钮与预期见根目录[DEMO-PLAYBOOK.md](../DEMO-PLAYBOOK.md)。数据库由14张领域表的Alembic迁移与确定性Seed生成，初始化6建筑/12设备/306采样/288小时水电/17节点/66有向边，不提交运行数据库。

## 本阶段发现与修复

真实断连首次验证暴露代理保留OPEN失效流、后续CLOSED不自动恢复两种情况，分别在降级与重连断言失败。已增加9秒消息超时/CLOSED主动重建和5秒REST降级，保留原15/20秒断言并实际复验通过。网络/非JSON响应为中文错误，取消请求保留AbortError语义。

实图发现告警级别窄列竖排，已修正列宽和短标签不换行。新增D05截图测试误把显示一位小数当作保存原值；修正为固定路径节点、逐边代价精确相等、显示与原值toFixed(1)一致，业务计算不改。需求矩阵格式检查失败已格式化修复，干净检出完整check复验通过。Docker首次启动前因自动化子进程缺少ProgramFiles无法发现已安装插件；只为该验证子进程补齐标准目录，实际Compose/Buildx可用后全套通过，未更改系统配置或应用业务。

## 五份材料最终核对

2026-12-02重新提取读取原始申报书、结项汇总、成果汇总、结题申请和结题验收报告。原件、提取正文、人员信息与原件哈希仅在私有审计目录；未进入公开仓库。验收报告核心为六模块模拟数据Web原型，汇总/申请表为一套软件原型、无获奖/论文/专利/软著/转化，实际交付与该范围一致。逐项映射见[REQUIREMENTS-TRACE.md](REQUIREMENTS-TRACE.md)。材料中的历史分工、日期与完成陈述不作为本仓库Git或测试证据。

原申报书的真实IoT/设备反控、厘米级BIM/GIS、AI/CFD/多智能体、VR/AR、真实校园试点及知识产权扩展未交付，不影响上述模拟Web原型范围。风险解除后建筑恢复当前颜色，已确认告警由操作员关闭留痕；该可验证闭环与原申报书自动取消的设想差异已记录。

## 已知限制

示意模型/坐标/室外图无实测精度；风险圈是规则区域，不模拟烟气、热力、建筑结构或人员运动，路线及播放不作实际消防指引。无真实IoT/视频/气象/地震、设备反控、真实部署或用户试点。未验证灾害误差、真实指令延迟、跨端FPS、并发与长时间生产负载；40次串行本机API计时仅是演示观测。桌面1920×1080/1366×768为验收目标；移动/VR及macOS原生启动未验证。Vite preview用于本地原型，认证/TLS及公网正式部署属于后续工作。来源和许可证见[THIRD-PARTY.md](THIRD-PARTY.md)。

交付封装后排除了Docker上下文中的开发检查缓存并实际复建双镜像；六张PNG和三份JSON的功能验收源提交仍为9faf5b5，后续交付整理不改变功能代码。最终远程CI会在当前PR HEAD重新执行完整check、真实同页恢复和实际Compose浏览器门禁。
