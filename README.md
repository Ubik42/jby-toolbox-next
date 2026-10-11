# Maya 2025 统一工具工程

本工程持续迁移劲爆羊工具盒 4.3.18 的绑定与通用工具。主要支持版本为 **Maya 2025**。工程使用 Maya 自带的 Python 3.11、PySide6 与 shiboken6。

工程跟踪 225 项来源候选。开发者已完整读取 56 项来源，累计实现并验证 108 个参数化工具，完整覆盖 55 项来源，另有 KK 一项部分覆盖。中文工作台已经接入全部 108 个工具。工程还需处理 170 项未覆盖来源，并完成安装、卸载与完整交付。

第十一批已完成五项来源的迁移，新增十个工具。弹簧曲线、簇控制器、曲线点控制器、线变形与两种软修改流程共通过 41 组场景检查和 16 组工作台检查。第十二批已完成可变 FK、可变 IK、延迟跟随动画和调试清理四个工具，累计通过 23 组场景检查和八组工作台检查。第十三批已完成目标对称、形态运算、交互恢复、目标拆分与蒙皮修型，共二十个操作。该批通过 51 组场景检查和 23 组工作台检查。第十四批已完成 BB 控制器工具，新增十二个操作，复用颜色入口，并通过二十组场景和八组工作台检查。JT 已新增十个操作，并通过十九组场景和八组工作台检查。JT 的 Ribbon 已实现三种输入、五种控制方式和父骨架，并通过十六组场景与五组工作台检查。JT 的整套绑定与蒙皮镜像已通过十九组场景和六组工作台检查，包含三个平面、完整运算图、动画、约束、IK、Ribbon、路径骨骼和实际蒙皮模型。JT 已形成十二个完整入口，来源现已完整覆盖。KK 的 2086 行源码已完整读取，七个编辑与滑块操作已实现并通过十六组场景与环境检查、七组工作台检查；28 种形状与平均定位创建流程已独立实现，并通过七组场景与五组工作台检查；默认单条连续曲线和节点参数已实现并验证，帽形、手掌、脚掌及其他轮廓已修正，剩余几何差异和原始点序兼容性仍待继续；mz 的完整阅读与开发待继续。当前状态以 [config/development-state.json](config/development-state.json) 为准。长期开发要求位于 [GOAL.md](GOAL.md)。

开发者可以将本工程的 src 目录加入 Maya Python 路径，再运行以下入口打开工作台。

```python
from ubik_maya_tools.ui.window import show
show()
```

工作台包含中文分类、搜索、参数、执行结果、来源说明和撤销按钮。工具入口采用明确注册，导入工具模块时只定义函数与类型。第九批的 IK/FK 自动服务会在关闭工作台后继续运行；用户可以通过匹配配置表单停止服务。

开发与验证文档如下。

- [迁移计划](docs/MIGRATION_PLAN.md)
- [社区重构核对](docs/COMMUNITY_RESEARCH.md)
- [真实验证记录](docs/VALIDATION.md)
- [第一批通用工具](docs/batches/001-general-utilities.md)
- [第二批命名与控制器形状](docs/batches/002-rename-and-controller-shapes.md)
- [第三批 FK 与骨骼工具](docs/batches/003-fk-and-joint-tools.md)
- [第四批表面附着与绘制关节](docs/batches/004-attachments-and-drawn-joints.md)
- [第五批蒙皮与变形权重](docs/batches/005-skinning-and-weight-transfer.md)
- [第六批 FK 单关节蒙皮](docs/batches/006-fk-single-joint-skin-rig.md)
- [第七批 Bezier 权重系统](docs/batches/007-bezier-weight-system.md)
- [第八批 IK 与绑定辅助](docs/batches/008-ik-and-rigging-helpers.md)
- [第九批 IK/FK 系统](docs/batches/009-ik-fk-switch-system.md)
- [第十批分段与样条 IK](docs/batches/010-spline-ik-and-segment-stretch.md)
- [第十一批弹簧曲线与变形器控制器](docs/batches/011-curve-and-deformer-rigs.md)
- [第十二批尾巴与飘带工具](docs/batches/012-tail-and-ribbon-tools.md)
- [第十三批混合变形与修型](docs/batches/013-blendshape-and-corrective-targets.md)
- [表情运算与交互恢复](docs/batches/013-expression-operations.md)
- [局部目标拆分](docs/batches/013-blend-divider.md)
- [蒙皮修型](docs/batches/013-skinned-correctives.md)
- [第十四批控制器工具](docs/batches/014-controller-libraries.md)
- [BB 控制器流程](docs/batches/014-bb-controller-workflows.md)
- [JT 控制器与补偿跟随](docs/batches/014-jt-controller-workflows.md)
- [JT Ribbon 绑定](docs/batches/014-jt-ribbon.md)
- [JT 整套绑定与权重镜像](docs/batches/014-jt-rig-mirror.md)
- [KK 控制器完整阅读](docs/batches/014-kk-controller-reading.md)
- [KK 编辑与滑块](docs/batches/014-kk-controller-editing.md)
- [KK 形状与创建流程](docs/batches/014-kk-controller-creation.md)
- [KK 连续曲线与轮廓修正](docs/batches/014-kk-single-trace.md)
- [原始来源清单](reports/source-audit/tool-catalog.md)
- [持续来源覆盖清单](reports/migration-coverage.csv)
- [来源与新入口映射](config/migration-map.json)

原包参考目录为 D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18。开发者只读取原始文本与指纹，并保留作者和许可记录。旧安装器、启动脚本、二进制与专有载荷属于静态参考。原包调查位于 [docs/RESEARCH.md](docs/RESEARCH.md)，其中 Maya 2024 环境记录属于准备阶段历史。

工程已验证 Maya 2025。未来 Maya 版本的验证仍在后续范围中。安装与卸载入口将在后续批次提供。
