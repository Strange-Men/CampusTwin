# 可重复演示流程

所有场景均使用模拟数据和示意校园，不代表真实事故或校园运行。默认 Seed=25、初始时钟 T0=`2026-12-02T00:00:00Z`。每次演示前 `python scripts/manage.py reset`，再启动；已有服务可在重置后等待下一次SSE快照。D02—D05 场景触发接口尚未实现，下面是后续验收契约，不能在 M0 冒充已通过。

## 共享初始数据

1 校园、6 建筑、12 设备、18 遥测、288 小时用量、7 导航节点、6 边；无告警/操作/应急/推演。图书馆 ID `bld-library`，容量800，设备 `dev-library-temperature` / `dev-library-power`。具体初始人数由固定 Seed 计算，API 与数据库值为准，不在UI硬编码。

| 场景/交付阶段       | 初始数据                                   | 触发动作                                                     | 预期结果                                                       | API 验证                                                    | 数据库验证                                                            | UI 验证                                              |
| ------------------- | ------------------------------------------ | ------------------------------------------------------------ | -------------------------------------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------------------- | ---------------------------------------------------- |
| D01 总览与建筑 / M0 | 共享初始库                                 | 打开总览、选图书馆、定位、点击模型                           | ID一致，档案/人数来自后端，旋转缩放可用                        | GET buildings及单建筑200；overview数量与总和一致            | buildings=6；id/几何/人数与API一致，telemetry含基线                   | WebGL可见、列表→模型→档案联动、空白取消；Smoke截图   |
| D02 人流超限 / M1   | reset；图书馆容量800、normal               | 固定T0+1分钟触发D02，写960人；重复触发；确认；恢复基线；解决 | critical；一个活动告警；风险未解除不可解决；恢复后可解决并留痕 | POST demo/scenarios/D02；GET alerts；POST actions；冲突409  | telemetry新增；building状态；alerts去重；AlertAction转换记录          | 总览变色、安全列表/KPI同步、建议可见、确认与解决反馈 |
| D03 能耗异常 / M2   | reset；图书馆24h水电基线                   | 触发固定小时电量为基线2倍（>1.5倍阈值）                      | 同建筑异常点、趋势和异常建议；水电单位区分                     | POST D03场景；GET energy按building/kind/from/to；GET alerts | 一小时一个kind记录，异常值/基线可追溯，告警对象同ID                   | 趋势异常点、选建筑联动、统计时区/单位清楚            |
| D04 设备故障 / M2   | reset；温度26degC、功率45kW                | 固定T0+1分钟将dev-library-temperature写85degC                | fault、故障告警、检查散热/停机检查的模拟维护建议               | POST D04场景；GET devices及alerts                           | 原样本保留、新样本和device状态关联building；建议留痕                  | 台账故障标记、楼宇关联、建议与告警一致               |
| D05 火灾与A\* / M3  | reset；M3扩展后的含绕行/出口图，初始无事件 | 创建图书馆模拟火灾、设置风险半径20m，执行固定种子推演        | 风险区可视；安全疏散路径避开阻断区；不可达如实返回；应急建议   | POST emergencies/runs；GET run与navigation；结果与事件关联  | EmergencyEvent/SimulationRun持久化、路径节点/边合法；风险阻断不被穿越 | 火源、区域、路径、建议同一run；禁止伪造成功；可重置  |
| D06 导览 / M4       | reset；同一建筑与导航数据                  | 进入guide、搜索图书馆、定位、启动/暂停漫游/回位              | 相机路线确定、可中断、档案ID不漂移                             | 复用GET buildings/navigation，无独立假数据集                | 导览查询不改遥测/告警；关联节点FK有效                                 | 搜索→定位→档案；暂停/回位；其他模块状态同步          |

M0 额外链路验证可 POST 04 文档的377人样本，3秒内可在档案看到新人数；这只验证状态映射，不会生成告警。Playwright 使用独立 e2e.db 执行，不污染开发演示库。

## 数据库检查示例

在 backend 目录使用 Python sqlite3 或数据库工具查询：

```sql
SELECT id, occupancy, status FROM buildings WHERE id='bld-library';
SELECT COUNT(*) FROM telemetry;
SELECT COUNT(*) FROM energy_readings;
SELECT * FROM alerts;
SELECT * FROM alert_actions;
SELECT * FROM emergency_events;
SELECT * FROM simulation_runs;
PRAGMA foreign_key_check;
```

重置后计数恢复为18遥测/288能耗、后四表为空、FK检查无结果；接口、UI与DB全部校验后场景才能通过。当前 D01 最小流程已具备，其余以所属里程碑测试结果为准。
