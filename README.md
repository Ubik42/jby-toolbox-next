# Maya 2025 统一工具工程

本工程持续迁移劲爆羊工具盒 4.3.18 的绑定与通用工具。用户已将主要支持版本确定为 **Maya 2025**，工程使用宿主 Python 3.11、PySide6 与 shiboken6。

长期目标位于 [GOAL.md](GOAL.md)。当前批次状态以 [config/development-state.json](config/development-state.json) 为准。工程共跟踪 225 项来源候选。前十批累计实现 42 个参数化工具，覆盖 42 项来源。工具已经通过 Maya 2025 的实际场景与 Undo 检查。中文 PySide6 工作台已经接入全部 42 个工具，并完成真实 GUI 检查。绘制关节流程还通过了原生视图中的笔刷输入检查。

- [迁移计划](docs/MIGRATION_PLAN.md)
- [社区重构核对](docs/COMMUNITY_RESEARCH.md)
- [第一批逻辑与实现](docs/batches/001-general-utilities.md)
- [第二批逻辑与界面](docs/batches/002-rename-and-controller-shapes.md)
- [第三批 FK 与骨骼工具](docs/batches/003-fk-and-joint-tools.md)
- [第四批表面附着与绘制关节](docs/batches/004-attachments-and-drawn-joints.md)
- [第五批蒙皮复制与变形权重](docs/batches/005-skinning-and-weight-transfer.md)
- [第六批 FK 单关节蒙皮系统](docs/batches/006-fk-single-joint-skin-rig.md)
- [第七批 Bezier 权重系统](docs/batches/007-bezier-weight-system.md)
- [第八批 IK 与绑定辅助工具](docs/batches/008-ik-and-rigging-helpers.md)
- [第九批 IK/FK 系统开发记录](docs/batches/009-ik-fk-switch-system.md)
- [第十批分段与样条 IK](docs/batches/010-spline-ik-and-segment-stretch.md)
- [来源清单](reports/source-audit/tool-catalog.md)
- [原包调研](docs/RESEARCH.md)：其中 Maya 2024 环境记录属于准备阶段历史。

原包参考目录为 D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18。原包仅作静态对照。新工具导入时只定义函数和类型，工具注册器采用明确入口。

开发者可以将本工程 src 目录加入 Maya Python 路径，再运行 `from ubik_maya_tools.ui.window import show; show()` 打开工作台。安装与卸载入口将在后续批次提供。

工程下一批将处理弹簧曲线、簇、线变形与软修改控制器。工程随后将继续完成复杂绑定、动画、模型与场景操作，并持续保存 Maya 2025 的真实验证结果。

第九批已经开始。开发者累计完整阅读 39 项来源，已实现的绑定生成与手动匹配代码正在接受集中验证。四种创建组合和三个当前姿态的双向匹配已通过第一组数值探查。该批仍需自动切换、更多姿态、界面和完整验证，当前可用工具计数保持 36。

已迁移来源与新入口的对应关系位于 config/migration-map.json。source-audit 的清单保存原始调查结果；持续开发状态以 development-state.json 与 migration-map.json 为准。

第九批第三轮已通过三至五段普通 RP 的四个独立姿态案例，并补充自动失败恢复与场景重开检查。三个空间弹簧姿态仍有误差，报告已保留。开发者继续处理这些姿态和完整界面接入；可用工具计数保持 36。

第九批第四轮已补齐两帧关键帧播放、Undo/Redo、三个父级与命名空间案例和四项独立外部绑定检查。新的实际撤销检查更正了早期的“历史清空”判断。空间弹簧姿态和统一界面接入仍未完成，当前可用工具计数保持 36。

第九批第五轮已通过三至五段空间弹簧、十段弹簧、单段 IK/FK、极向量扭转、整体缩放和引用角色检查。关键帧与恢复流程已经保存弹簧休息极向量。统一工作台与自动服务接入仍在开发，可用工具计数保持 36。

第九批已完成 IK/FK 生成、无缝匹配配置和关键帧切换。自动服务在关闭工作台后继续运行。用户可以在匹配配置表单中停止服务；重开工作台会重新启动服务并读取场景配置。服务仅在当前 Maya 会话内运行。完整工作台的八组检查已通过，当前累计为 39 个动作与 39 项来源。

第十批完成了指定段拉伸与两种样条控制器布局。场景报告通过 11 组检查，真实工作台通过 5 组检查。弯曲模型通过实际蒙皮与矩阵对照。工程累计提供 42 个动作，覆盖 42 项来源。
