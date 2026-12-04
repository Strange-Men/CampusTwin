# M8 精细校园与入口级路网截图

全部为 2026-12-04 本机 Playwright Chromium 实际页面，1920×1080，CampusTwin demo seed 25，Vite 开发服务器；Chromium 使用 `--use-angle=swiftshader` 软件光栅化。截图未合成、未修改像素；界面内为模拟 Asia/Shanghai 时间。

| 文件                                                         | 内容                                                                                         |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| [00-overview-1920.png](00-overview-1920.png)                 | 总览：30 栋建筑、6 业务 + 8 地标 + 16 背景、30 入口标签、东湖/西湖/田径场                    |
| [01-library-entrance-1920.png](01-library-entrance-1920.png) | 图书馆“入口视角”：门廊、台阶、入口标签与业务档案                                             |
| [02-guide-south-axis-1920.png](02-guide-south-axis-1920.png) | 导览页南门轴线，6 站面板与 LOD2 教学楼                                                       |
| [03-emergency-route-1920.png](03-emergency-route-1920.png)   | D05 默认路径、风险快照与绕行节点文本                                                         |
| [04-replica-notes-1920.png](04-replica-notes-1920.png)       | M8 复刻说明：30 栋分层、入口级路网、参考来源                                                 |
| [performance.json](performance.json)                         | 实测 draw calls 233、triangles 137,756、SwiftShader 1.5s 相机过渡 14.67 fps、console error 0 |

性能口径：以上为软件光栅化开发服务器实测，不是硬件 GPU、生产构建或 Render 结论；14.67 fps 未达到 1080p ≥30 fps 目标，不能外推。完整说明见 [M8 报告](../../M8-REPORT.md)。截图由 `.runtime/m8-shots.mjs`（本地脚本，不入库）生成，页面无 console error。
