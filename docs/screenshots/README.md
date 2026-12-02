# 六模块真实运行原图

以下均来自验收提交9faf5b59ca5aded13c9bfe2963641f5cd7cdb4a7，实际Docker Compose生产前端+API，Playwright Chromium/SwiftShader，1920×1080。测试通过后逐字节复制PNG，未生成或修改像素，已逐张视觉审阅。捕获真实UTC时间、尺寸和SHA256见[manifest.json](manifest.json)；界面内是模拟Asia/Shanghai时间，数据源为Seed25模拟器。

| 场景     | 高清PNG                   | 截图状态                                         |
| -------- | ------------------------- | ------------------------------------------------ |
| D01 总览 | [原图](D01-overview.png)  | 六建筑全校园视角，图书馆档案与API一致            |
| D02 安全 | [原图](D02-safety.png)    | 960/800超限，严重、持续触发、已确认              |
| D03 能耗 | [原图](D03-energy.png)    | 图书馆异常1，小时水电/参考线、时间窗口与单位     |
| D04 运维 | [原图](D04-devices.png)   | 图书馆85degC/110kW，两故障与建筑严重联动         |
| D05 应急 | [原图](D05-emergency.png) | 图书馆规则风险圈、233.2m示意绕行、保存结果与建议 |
| D06 导览 | [原图](D06-guide.png)     | 图书馆第1/6站已暂停，介绍与共享导览路线          |

复现：安装并启动自己的实例，执行pnpm exec playwright test --config playwright.external.config.ts tests/delivery.spec.ts。脚本会重置模拟数据；对现有个人演示使用前请先结束该演示。完整check由测试工具启动独立测试库，截图在test-results/delivery，不能用计划或生成图替换实际执行。

![D01 全校园总览](D01-overview.png)

![D02 安全预警](D02-safety.png)

![D03 能耗管理](D03-energy.png)

![D04 设备运维](D04-devices.png)

![D05 应急推演](D05-emergency.png)

![D06 虚拟导览](D06-guide.png)
