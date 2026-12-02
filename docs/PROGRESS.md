# 当前进度

M0 已审查并合并 [PR #1](https://github.com/Strange-Men/CampusTwin/pull/1)，合并提交fa730d9；原HEAD9538323对应完整CI46810587034通过。M1完成[PR #2](https://github.com/Strange-Men/CampusTwin/pull/2)，完整CI46824529238全绿、审查后合并3b8a9e1。当前在codex/m2-energy-operations推进M2。

- 五份原始材料已重新提取核对，原件及个人信息不入库；需求映射见REQUIREMENTS-TRACE.md。
- M1持久化模拟时钟、固定Seed、步进、运行/暂停、重置及幂等D02操作已实现。
- 统一告警去重/峰值升级/确认/风险解除后人工关闭及操作记录；建筑显示当前风险，API/DB/UI闭环通过。
- 写入事务覆盖采样/状态/告警；REST/SSE共用原子快照，前端共用数据与选择。
- 完整check通过：pytest34、Vitest5、Playwright4、Ruff、mypy、ESLint、TypeScript、Prettier、生产构建。OpenAPI --test通过。隔离worker修复后pytest34复验通过。
- D02抽屉Escape焦点问题和超容量图表截断已修复；实际截图已审阅。详见M1-REPORT.md。
- M2已接入水电小时记录/基线/质量、设备阈值与历史、D03/D04以及能耗/运维页面。完整check通过52后端/5前端/7浏览器及全部静态/格式/构建，OpenAPI --test通过。实际截图已审阅，阈值标签D04、类型和Lint定向复验通过，当前准备阶段提交；远程验收待执行。
- M3应急、M4导览/视觉、M5综合交付尚未完成；未经执行的检查均未验证。

下一步：M2统一小时能耗接入、趋势/对比/异常基线、设备规则与建议，以及D03/D04 API/DB/UI验证。用户已授权连续完成M1—M5与逐阶段合并，无需阶段确认。M4需精细化示意模型、优化布局和拆包；M5需重新执行干净安装、Compose、六场景、高清截图及最终交付。
