# M6 公网六模块原图

以下六张 PNG 来自 2026-12-03 的真实公网环境：Cloudflare Pages `https://campustwin-4t8.pages.dev` → Render `https://campustwin-api.onrender.com` → Neon Free（PostgreSQL 18.7），不是本地代理或生成图。Playwright Chromium 141 + SwiftShader，1920×1080；页面等待三维与业务面板加载完成后截取，逐张人工查看。捕获真实时间、尺寸与 SHA256 见 [manifest.json](manifest.json)。

数据为 Seed 25 模拟器、Asia/Shanghai 展示时间；页头显示 `模拟数据`、`SSE 已连接`、`访客只读`。截图在云验收用例末尾重置之前取得，但 D05 推演记录区在截图时为空；这些原图只证明六模块在真实公网可加载、渲染并共享云端数据，D02—D05 的具体断言以 `pnpm test:cloud` 的通过与结果为准。

| 场景     | 高清PNG                   | 画面状态                                                   |
| -------- | ------------------------- | ---------------------------------------------------------- |
| D01 总览 | [原图](D01-overview.png)  | 六建筑全校园视角、SSE已连接、访客只读、运营指标与用电趋势  |
| D02 安全 | [原图](D02-safety.png)    | 图书馆960/800、120%容量、严重/持续触发；统一告警与处置入口 |
| D03 能耗 | [原图](D03-energy.png)    | 校园餐厅24小时水电曲线、基线、数据覆盖与同期建筑对比       |
| D04 运维 | [原图](D04-devices.png)   | 设备台账、监测点与运维面板（Seed 25 初始状态）             |
| D05 应急 | [原图](D05-emergency.png) | 规则风险区/室外路径推演表单；本轮截图时无保留推演记录      |
| D06 导览 | [原图](D06-guide.png)     | 六站虚拟导览、共享路线与讲解入口                           |

复现：在仓库根目录配置 `CAMPUS_CLOUD_PAGE_URL`、`CAMPUS_CLOUD_API_URL`、`CAMPUS_CLOUD_ADMIN_USERNAME`、`CAMPUS_CLOUD_ADMIN_PASSWORD`，执行 `pnpm test:cloud`；仅当 `CAMPUS_CLOUD_CAPTURE=1` 时用例会写 `.runtime/cloud-shots/`。该入口关闭 trace/video/storageState，凭证不落盘。注意用例会重置云端模拟数据。

![D01 总览](D01-overview.png)

![D02 安全预警](D02-safety.png)

![D03 能耗管理](D03-energy.png)

![D04 设备运维](D04-devices.png)

![D05 应急推演](D05-emergency.png)

![D06 虚拟导览](D06-guide.png)
