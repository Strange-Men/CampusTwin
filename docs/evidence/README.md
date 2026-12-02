# M5 结构化执行证据

功能验收提交9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7。以下JSON由实际验证程序成功执行产生，再附源提交；不含数据库、原始材料、凭据或个人目录。最终Git/CI/发布以[M5 PR #6当前HEAD](https://github.com/Strange-Men/CampusTwin/pull/6/checks)和v0.6.0标签为准，完整解释见[测试报告](../TEST-REPORT.md)。

- [runtime.json](runtime.json)：独立库、自有进程、保持同页停API/降级/错误/重启/恢复，模拟时钟/告警持久化、重置和释放端口；40次串行本机快照计时仅演示观测。
- [compose.json](compose.json)：实际双镜像/health/生产资产/代理/OpenAPI、DB基线/FK、重放409、restart及down/up卷保留、重置、生产浏览器20项全部成功。
- [clean-install.json](clean-install.json)：从远程9faf5b5新目录、空venv/node_modules安装、启停/重启/重置/API与DB/OpenAPI、完整check成功、工作区干净。
- [API停机原图](runtime-api-down.png)与[同页恢复并重置原图](runtime-recovered.png)：真实本机服务停启，明确错误与最后有效值，恢复后空告警/08:00初始状态。

六模块1920×1080原始PNG及校验另见[screenshots](../screenshots/README.md)。CI上传测试结果/失败trace及两项验证JSON，保留7天；本目录与六张原图用于版本内长期证据。JSON的true表示对应脚本断言实际通过，不能据此推断真实IoT、并发长时负载、灾害物理精度或所有操作系统已验证。
