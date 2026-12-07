# M8 精细校园与入口级路网截图

00—05 为 2026-12-07 本机实际页面、1920×1080，CampusTwin demo seed 25；其中 00/01/05 使用生产构建 `vite preview` 与本机硬件加速 Chrome（AMD Radeon D3D11），02/03/04 沿用同轮页面。07 为生产 `campustwin-4t8.pages.dev` 实拍，1270×932。截图未合成、未修改像素；界面内为模拟 Asia/Shanghai 时间。

| 文件                                                                         | 内容                                                                                                         |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| [00-overview-1920.png](00-overview-1920.png)                                 | 总览：30 栋建筑、6 业务 + 8 地标 + 16 背景、30 入口标签、东湖/西湖/田径场；标签已缩小                        |
| [01-library-entrance-1920.png](01-library-entrance-1920.png)                 | 图书馆“入口视角”：门廊、台阶、入口标签与业务档案；相机已后移/侧偏                                            |
| [02-guide-south-axis-1920.png](02-guide-south-axis-1920.png)                 | 导览页南门轴线，6 站面板与 LOD2 教学楼                                                                       |
| [03-emergency-route-1920.png](03-emergency-route-1920.png)                   | D05 默认路径、风险快照与绕行节点文本                                                                         |
| [04-replica-notes-1920.png](04-replica-notes-1920.png)                       | M8 复刻说明：30 栋分层、入口级路网、参考来源                                                                 |
| [05-emergency-blocked-filter-1920.png](05-emergency-blocked-filter-1920.png) | 临时阻断通道：默认“周边通道 8 条 / 全部通道 560 条”，只列入口/起点/出口相邻边                                |
| [07-production-overview.png](07-production-overview.png)                     | 生产 `campustwin-4t8.pages.dev` M8 总览实拍：1270×932，30 栋建筑与 6 栋业务面板                              |
| [performance-gpu.json](performance-gpu.json)                                 | 硬件 GPU 复测：AMD Radeon D3D11、生产构建预览、233 draw calls、137,756 triangles、60.67 fps、console error 0 |
| [performance.json](performance.json)                                         | SwiftShader 软件参考：233 draw calls、137,756 triangles、14.67 fps、status=unverified                        |

性能口径：`performance-gpu.json` 是本机硬件 D3D11 实测，未在 Render Free、其他显卡或其他机器验证；`performance.json` 是软件光栅化参考，不能据此宣称 30fps 达标。完整说明见 [M8 报告](../../M8-REPORT.md)。00—05 截图由 `.runtime` 本地脚本生成（不入库），07 为生产页面浏览器截图，页面无 console error。
