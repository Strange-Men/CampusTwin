# 当前进度

M0 已审查并合并 [PR #1](https://github.com/Strange-Men/CampusTwin/pull/1)，合并提交fa730d9；原HEAD9538323对应完整CI46810587034通过。M1本地验收通过，当前codex/m1-data-safety待提交PR并检查远程CI，尚未标记远程退出。

- 五份原始材料已重新提取核对，原件及个人信息不入库；需求映射见REQUIREMENTS-TRACE.md。
- M1持久化模拟时钟、固定Seed、步进、运行/暂停、重置及幂等D02操作已实现。
- 统一告警去重/峰值升级/确认/风险解除后人工关闭及操作记录；建筑显示当前风险，API/DB/UI闭环通过。
- 写入事务覆盖采样/状态/告警；REST/SSE共用原子快照，前端共用数据与选择。
- 完整check通过：pytest34、Vitest5、Playwright4、Ruff、mypy、ESLint、TypeScript、Prettier、生产构建。OpenAPI --test通过。隔离worker修复后pytest34复验通过。
- D02抽屉Escape焦点问题和超容量图表截断已修复；实际截图已审阅。详见M1-REPORT.md。
- M2能耗/设备、M3应急、M4导览/视觉、M5综合交付尚未完成；未经执行的检查均未验证。

下一步：按逻辑提交M1并创建PR，检查CI和代码审查后合并，再进入M2。用户已授权连续完成M1—M5与逐阶段合并，无需阶段确认。M4需精细化示意模型、优化布局和拆包；M5需重新执行干净安装、Compose、六场景、高清截图及最终交付。
