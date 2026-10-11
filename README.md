# Maya 2025 统一工具工程

本工程持续迁移劲爆羊工具盒 4.3.18 的绑定与通用工具。主要支持版本为 **Maya 2025**。工程使用 Maya 自带的 Python 3.11、PySide6 与 shiboken6。

工程跟踪 225 项来源候选。开发者已完整读取 58 项来源，累计实现并验证 176 个参数化工具，完整覆盖 57 项来源，并部分覆盖 1 项来源。中文工作台已经接入全部 176 个工具。工程还有 168 项来源需要继续达到完整覆盖，其中 167 项尚无已验证入口，并完成安装、卸载与完整交付。

第十一批已完成五项来源的迁移，新增十个工具。弹簧曲线、簇控制器、曲线点控制器、线变形与两种软修改流程共通过 41 组场景检查和 16 组工作台检查。第十二批已完成可变 FK、可变 IK、延迟跟随动画和调试清理四个工具，累计通过 23 组场景检查和八组工作台检查。第十三批已完成目标对称、形态运算、交互恢复、目标拆分与蒙皮修型，共二十个操作。该批通过 51 组场景检查和 23 组工作台检查。第十四批已完成 BB 控制器工具，新增十二个操作，复用颜色入口，并通过二十组场景和八组工作台检查。JT 已新增十个操作，并通过十九组场景和八组工作台检查。JT 的 Ribbon 已实现三种输入、五种控制方式和父骨架，并通过十六组场景与五组工作台检查。JT 的整套绑定与蒙皮镜像已通过十九组场景和六组工作台检查，包含三个平面、完整运算图、动画、约束、IK、Ribbon、路径骨骼和实际蒙皮模型。JT 已形成十二个完整入口，来源现已完整覆盖。KK 的 2086 行源码已完整读取，七个编辑与滑块操作已实现并通过十六组场景与环境检查、七组工作台检查；28 种形状与平均定位创建流程已独立实现，并通过七组场景与五组工作台检查；默认创建现使用本机原始数值数据，已逐项验证 28 种原始轮廓、点序、节点参数和两种采样方式；新 Python 操作不会执行旧 MEL。KK 的八个入口已完整覆盖；原始数据文件依赖和许可继续记录在工程配置中；mz 的 3400 行源码已完整核对，新增八个入口，保留 45 种预设和 57 条曲线，以及手掌、嘴唇、双眼和爪子的子控制器层级。mz 通过十五组场景与八组工作台检查。第十四批已完成四项来源，下一批继续蒙皮编辑与权重工具。当前状态以 [config/development-state.json](config/development-state.json) 为准。长期开发要求位于 [GOAL.md](GOAL.md)。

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
- [KK 原始数据与完整流程](docs/batches/014-kk-source-geometry.md)
- [mz 控制器完整流程](docs/batches/014-mz-controller-workflows.md)
- [原始来源清单](reports/source-audit/tool-catalog.md)
- [持续来源覆盖清单](reports/migration-coverage.csv)
- [来源与新入口映射](config/migration-map.json)

原包参考目录为 D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18。开发者只读取原始文本与指纹，并保留作者和许可记录。旧安装器、启动脚本、二进制与专有载荷属于静态参考。原包调查位于 [docs/RESEARCH.md](docs/RESEARCH.md)，其中 Maya 2024 环境记录属于准备阶段历史。

工程已验证 Maya 2025。未来 Maya 版本的验证仍在后续范围中。安装与卸载入口将在后续批次提供。

KK 默认原始形状方式静态读取用户本机的原始数据文件。用户可以填写 source_file，设置 UBIK_MAYA_KK_SOURCE，或使用 config/project.json 的 reference_root。生产包没有嵌入或执行旧 MEL。原始文件缺失时，用户可以显式选择独立重建几何，其轮廓与原始形状有差异。

mz 原始几何也从用户本机数据文件静态读取。用户可以填写 source_file、设置 UBIK_MAYA_MZ_SOURCE，或使用工程参考路径。工具保留曲线次数、点序、节点参数和复合子控制器层级。安装流程还需要提供 KK 与 mz 数据文件的路径配置。

第十五批已新增八个 skinMagic 权重操作，覆盖逐顶点查看、设置与增减、归一化、裁剪、交换、复制、粘贴和影响数检查。场景检查通过十八组，工作台检查通过八组，Bezier 系统回归通过十二组。skinMagic 的其他流程和 SkinningTools 的实际工具包仍待继续迁移。详情见 [权重编辑批次](docs/batches/015-skinmagic-weight-editing.md)。

第十五批第二轮新增权重 JSON 保存、导入、文件查看、来源记录、最近顶点复制、来源清除、拓扑选择和影响骨骼选择八个入口。本轮通过十九组场景检查和九组工作台检查。原流程的对象空间最近复制保持为默认选项，工具还支持世界空间。来源缓存和权重写入支持撤销。详情见 [文件与选择流程](docs/batches/015-skinmagic-files-and-selection.md)。第十五批累计十六个入口、三十七组场景检查和十七组工作台检查。旧 pickle 文件兼容等流程仍待继续。

第十五批第三轮完成绑定空间的全部及局部蒙皮权重镜像。工具支持三个平面、两个方向和双四元数混合权重，同时保留原场景当前姿态与时间。本轮通过十八组场景检查和五组工作台检查，并重新通过四十九组已有场景检查。本批累计十七个入口、五十五组场景检查和二十二组工作台检查。详情见 [绑定空间权重镜像](docs/batches/015-skinmagic-mirror.md)。

第十五批第四轮完成 Maya 原生笔刷权重平滑。工具支持名称顺序、用户指定顺序、次数、强度和锁定选项，采用临时模型计算和原模型撤销命令写入。本轮通过十七组真实 Maya 2025 图形会话中的场景检查、五组工作台检查和六十七组已有场景回归。本批累计十八个入口、七十二组场景检查和二十七组工作台检查。详情见 [原生权重平滑](docs/batches/015-skinmagic-native-smoothing.md)。后续继续选中顶点的自动重新绑定。

第十五批第五轮完成骨骼记录、选定顶点自动重新绑定和清除记录三个入口。工具保留完整精度，按当前模型形状和骨骼层次执行原生绑定，支持局部写回、新增影响骨骼、场景记录和整次撤销。本轮通过二十一组独立场景检查、三组图形会话场景检查、五组工作台检查和六十七组已有场景回归。本批累计二十一个入口、九十六组场景检查和三十二组工作台检查。详情见 [选定顶点重新绑定](docs/batches/015-skinmagic-rebinding.md)。后续继续权重颜色代理和 LoD。

第十五批第六轮完成实时权重颜色代理的创建、切换骨骼和清理三个入口。代理会跟随原模型变形、父级变换和权重编辑，清理会恢复原显示设置。本轮通过十四组独立场景检查、两组图形会话场景检查和五组工作台检查。本批累计二十四个入口、一百一十二组场景检查和三十七组工作台检查。详情见 [实时权重颜色代理](docs/batches/015-skinmagic-color-proxy.md)。后续继续 LoD。

第十五批第七轮完成 LoD 骨骼映射和权重转移八个入口。工具支持父级接收、子级单独映射、场景记录、JSON 与旧 BoneList 名称字典、原模型转移和不同拓扑目标的原生蒙皮复制。工具保留骨架、来源模型和目标已有变形历史。本轮通过十五组独立场景检查、两组图形会话场景检查和五组工作台检查。本批累计三十二个入口、一百二十九组场景检查和四十二组工作台检查。详情见 [LoD 映射与权重转移](docs/batches/015-skinmagic-lod.md)。后续继续接缝模型和绑定辅助；LoD 的删除骨架、来源和未使用材质选项仍待处理。

第十五批第八轮完成接缝蒙皮和绑定预设八个入口。工具支持整条骨架绑定、来源蒙皮复制、场景来源与目标记录、目标历史重置与变换冻结，以及保留目标已有蒙皮和历史。工具会恢复原双四元数混合权重、笔刷目标和组件高亮。本轮通过十三组独立场景检查、两组图形场景检查和五组工作台检查，并通过两组 LoD 绘制回归检查。本批累计四十个入口、一百四十四组场景检查和四十七组工作台检查。详情见 [接缝与绑定工具](docs/batches/015-skinmagic-seams-and-binding.md)。后续继续动画转换、烘焙和姿态工具；Gore 与 LoD 的可选场景清理仍待完成。

第十五批第九轮完成逐帧形状、动画烘焙和姿态记录八个入口。工具支持世界形状采样、负数范围、单帧、重复播放、原生烘焙、本地姿态、当前帧设置关键帧、场景记录和 JSON 文件。本轮通过十六组独立场景检查、两组图形场景检查和五组工作台检查。本批累计四十八个入口、一百六十二组场景检查和五十二组工作台检查。详情见 [动画与姿态工具](docs/batches/015-skinmagic-animation-and-pose.md)。后续继续通用场景与骨骼清理、旧权重数据兼容和可选场景清理。

第十五批第十轮完成骨骼、模型与场景清理八个入口。工具支持骨骼本地位置、自定义属性检查与删除、未知节点检查与删除、模型法线与历史整理，以及未使用材质网络清理。本轮通过十四组独立场景检查、两组图形场景检查和五组工作台检查。节点身份检查已改为显式 UUID 查询，并重新验证十三组接缝与十六组动画场景。本批累计五十六个入口、一百七十八组场景检查和五十七组工作台检查。详情见 [骨骼与场景整理](docs/batches/015-skinmagic-scene-preparation.md)。后续继续原重命名选项、整体与组件权重复制、旧权重文件，以及主流程的可选清理接入。

第十五批第十一轮扩展既有重命名与蒙皮复制两个入口。重命名已补齐模板、数字步长、字母起点、插入和大小写／正则查找；蒙皮复制已补齐原关联预设，并恢复完整双四元数混合权重撤销。已有剪贴板和最近顶点复制已对照原流程验证。本轮通过十七组独立场景检查、两组图形场景检查和五组工作台检查，并重新通过第二批与第五批十二组检查。工程仍有 172 个统一入口；第十五批现在覆盖五十八个入口，其中五十六个为本批新增，两个为既有入口扩展。本批累计一百九十七组场景检查和六十二组工作台检查。详情见 [重命名与权重复制覆盖](docs/batches/015-skinmagic-rename-and-transfer.md)。

第十五批第十二轮完成旧 VertexWeight 数据读取，新增 JSON 转换入口，并扩展文件查看与导入流程。工具直接解析普通数据与 PyNode 名称，保留旧顶点编号和舍入精度。本轮通过十一组场景检查、五组工作台检查，原文件工具十九组检查重新通过。全部 173 个入口的表单、帮助和来源已核对。本批累计二百零八组场景检查和六十七组工作台检查。详情见 [旧 VertexWeight 文件兼容](docs/batches/015-skinmagic-legacy-vertex-files.md)。

第十五批第十三轮接入 LoD 与 Gore 的可选骨骼、来源和未使用材质清理。删除与权重操作共同撤销，后续失败会恢复全部数据。工具也修正了两种权重绘制上下文类型的识别。本轮通过十组独立场景、两组图形场景和四组工作台检查；原 LoD 与接缝二十八组场景重新通过，绑定与接缝另通过两组图形和五组工作台回归。工程仍有 173 个入口，本批累计二百二十组场景和七十一组工作台检查。独立 springMagic 实现已定位，完整迁移仍待开展。详情见 [可选清理与弹簧入口关系](docs/batches/015-skinmagic-optional-cleanup.md)。

第十五批第十四轮新增工作台工具架入口，支持安装、更新、查看、移除和偏好保存。入口保存后已在后续 Maya 会话验证载入与移除。材质清理已按实际分类扩展，并通过本机 Maya2025 lookdevKit 全部18种节点检查。本轮通过七组场景和七组界面／工具架检查，原准备与可选清理二十四组重新通过。工程有174个入口，本批累计二百二十七组场景和七十八组工作台检查。其他渲染器仍需对应兼容插件验证，skinMagic完整来源覆盖仍待闭合核对。详情见 [工具架与插件节点](docs/batches/015-skinmagic-shelf-and-render-nodes.md)。

第十五批第十五轮新增整张模型零权重影响清理和顶点显示设置。权重查看增加正权重、指定影响和名称过滤。本轮通过九组场景、一组活动笔刷场景和四组工作台检查，原权重编辑十八组重新通过。工程有176个已验证入口。本批累计237组场景和82组工作台检查。61个XML按钮回调已逐项记录，其中54项功能回调已映射，7项作者链接与语言操作已记录范围决定。选择变化后的自动刷新、骨骼列表与视口联动仍待实现，skinMagic保持部分覆盖。详情见 [显示清理与回调核对](docs/batches/015-skinmagic-inspection-and-callback-audit.md)。
