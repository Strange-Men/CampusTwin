# M7 校园复刻截图

全部截图为 1920×1080，使用本机开发服务（`python scripts/manage.py start`，SQLite）与 Playwright Chromium（SwiftShader 软件渲染）实拍，未做拼接或后期修饰。采集前执行一次管理员重置，使模拟时钟回到 `2026-12-02T00:00:00Z`（界面北京时间 08:00）。

| 文件                    | 内容            | 说明                                          |
| ----------------------- | --------------- | --------------------------------------------- |
| 00-overview.png         | 孪生总览        | 全校区示意复刻、6 业务建筑与 30 个静态体块    |
| 01-south-axis.png       | 南门轴线        | 相机预设：从官渡路侧沿南门轴线向北            |
| 02-library-westlake.png | 图书馆—西湖     | 相机预设：西湖前景、图书馆与第一教学楼同框    |
| 03-track-east-dorm.png  | 田径场—东区宿舍 | 相机预设：田径场、学生宿舍一区与东区体块      |
| 04-object-panel.png     | 对象面板        | 搜索“图书馆”后定位，显示容量 320/800 与档案   |
| 05-emergency-route.png  | 应急路线        | D05 图书馆火灾（半径 30 m），A\* 路线 664.8 m |
| 06-replica-notes.png    | 复刻说明        | 页头弹窗：声明、分层、复刻前后对比、数据来源  |

复刻前后的两张缩略图分别取 `docs/screenshots/D01-overview.png`（M5/M6 旧场景）与本次 `00-overview.png`，随前端静态资源放在 `frontend/public/campus/replica-before.png` 与 `replica-after.png`，供“复刻说明”弹窗直接引用（自建截图，不含外部图片）。

本目录所有画面均为**展示级示意复刻，非测绘成果**，不得用于工程、导航或消防用途。
