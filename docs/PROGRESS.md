# 当前进度

M0 已审查并合并 [PR #1](https://github.com/Strange-Men/CampusTwin/pull/1)，合并提交fa730d9；原HEAD9538323对应完整CI46810587034通过。M1完成[PR #2](https://github.com/Strange-Men/CampusTwin/pull/2)，完整CI46824529238全绿、审查后合并3b8a9e1。M2完成[PR #3](https://github.com/Strange-Men/CampusTwin/pull/3)，CI46831173361全部成功、审查后合并78f93f0。当前在codex/m3-emergency-routing推进M3。

- 五份原始材料已重新提取核对，原件及个人信息不入库；需求映射见REQUIREMENTS-TRACE.md。
- M1持久化模拟时钟、固定Seed、步进、运行/暂停、重置及幂等D02操作已实现。
- 统一告警去重/峰值升级/确认/风险解除后人工关闭及操作记录；建筑显示当前风险，API/DB/UI闭环通过。
- 写入事务覆盖采样/状态/告警；REST/SSE共用原子快照，前端共用数据与选择。
- 完整check通过：pytest34、Vitest5、Playwright4、Ruff、mypy、ESLint、TypeScript、Prettier、生产构建。OpenAPI --test通过。隔离worker修复后pytest34复验通过。
- D02抽屉Escape焦点问题和超容量图表截断已修复；实际截图已审阅。详见M1-REPORT.md。
- M2已接入水电小时记录/基线/质量、设备阈值与历史、D03/D04以及能耗/运维页面。完整check通过52后端/5前端/7浏览器及全部静态/格式/构建，OpenAPI --test通过。实际截图已审阅，阈值标签D04、类型和Lint定向复验通过，阶段PR/CI/审查已完成并合并。
- M3模拟火灾、风险区/A\*、持久化结果、统一告警及三维播放已实现；完整check通过70后端/6前端/9浏览器和静态/格式/构建，OpenAPI --test通过。实际路线、不可达、错误截图已审阅并修正相机/指标布局。阶段PR/CI与审查待完成；M4/M5尚未完成。

下一步：完成M3开发分支PR、CI及审查后进入M4导览/视觉。用户已授权连续完成M1—M5与逐阶段合并，无需阶段确认。M4需精细化示意模型、优化布局和拆包；M5需重新执行干净安装、Compose、六场景、高清截图及最终交付。
