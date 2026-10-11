# 当前验证状态

工程累计完成 63 个动作，覆盖 50 项来源。第十一批的五项来源已完成场景与工作台检查。下文按批次与轮次保留历史记录，当前结果以最后一轮和 development-state.json 为准。

主要支持版本为 Maya 2025。第一批 8 个场景操作已经通过 11 项集中检查。检查包含实际场景结果、Undo、选择恢复、复合属性默认值、多 shape、锁定和连接属性、重名、引用节点、非法输入与依赖循环。

报告：reports/validation/batch001.json。可重跑脚本：validation/batch001.py。测试场景：work/validation/batch001.ma。

第二批新增 3 个操作，并通过 5 组重命名与曲线替换场景检查。报告为 reports/validation/batch002.json。开发者修改共同的选择恢复逻辑后，已重跑第一批并通过全部 11 组检查。

第三批新增 5 个工具，并通过 8 组骨骼场景检查。报告为 reports/validation/batch003.json。真实 GUI 已检查全部 16 个表单和新增工具的执行与撤销；报告为 reports/validation/ui003.json。首次失败证据保存在 batch003-first-failure.json 与 batch003-arc-failure.json。修正后的结果已经通过。

第四批新增 4 个工具，并通过 6 组表面附着场景检查、7 组真实 GUI 检查和原生笔刷输入检查。报告为 reports/validation/batch004.json、ui004.json 与 gesture004.json。检查覆盖表面变形、来源变换、其他 UV 集、曲面参数范围、保持偏移、撤销和绘制事件清理。原生笔刷检查通过局部 Qt 事件完成按下、拖动、释放，并核对生成曲线与骨骼的端点。截图与实际场景已保存。

第五批新增 6 个工具，覆盖 8 项来源，并通过 7 组场景检查。报告为 reports/validation/batch005.json。检查包含实际蒙皮与簇变形、数值权重、拓扑扩展、两个镜像方向、组件标签与对象集合、锁定骨骼及撤销。真实界面报告为 reports/validation/ui005.json。绘制入口检查会核对原生上下文、当前绘制属性和权重保留。开发者调整共同撤销接口后，已重跑第一批的全部 11 组检查并通过。

第六批完成 FK 单关节蒙皮系统，并通过 6 组场景检查、3 组 GUI 检查。报告为 reports/validation/batch006.json 和 ui006.json。检查包含完整绑定节点、曲线控制点、世界切线、实际蒙皮模型的矩阵变形、缩放、可选参数、父组变换、短链、命名空间和一次撤销。实际姿态截图位于 reports/images/fk-skin-posed-scene.png。

第七批完成 Bezier 权重系统的七种模式，并通过 12 组场景检查、5 组 GUI 检查。报告为 reports/validation/batch007.json 和 ui007.json。检查包含已知曲线值、数值权重、真实模型变形、原生软选择、绘制缓存、锁定权重、稀疏骨骼索引、断开的拓扑、单个可编辑骨骼、同名新场景和一次撤销与重做。真实界面检查覆盖全部 28 个表单、曲线拖动、Ctrl 镜像、实时更新和事件清理。失败记录与最终通过记录均已保存。

第八批新增 8 个动作，覆盖 8 项来源，并通过 11 组场景检查、6 组 GUI 检查。报告为 reports/validation/batch008.json 和 ui008.json。检查包含两种 IK 控制器连接方式、单段 IK 的实际端点与拉伸上下限、两级整体缩放补偿、旋转和缩放的平滑权重、扭曲关节重建、二元与三元属性、enum、输入替换、重名、关键错误输入和完整 Undo。独立 GUI 进程已经退出。初次 GUI 启动脚本缺少正确的 __file__；启动记录和修正后的报告均已保留。

第九批正在开发。第一组探查报告为 reports/validation/batch009-build-probe.json，脚本为 validation/batch009_probe.py。四个创建案例通过姿态、循环与节点 UUID 撤销检查。三个含 FK 的案例通过当前 IK 姿态到 FK 再回到 IK 的世界矩阵检查。报告没有覆盖其他 FK 姿态、自动切换或界面。工程尚未把本批登记为可用工具。

第二轮增加 batch009-poses.json、batch009-stretch.json 和 ui009-events.json。两个不同 FK 姿态与段长案例通过；三段普通 RP 案例仍未完成，错误切换已验证回滚。拉伸、肘部固定和跟随的三组检查通过。自动枚举、一次撤销、专用选择和所属事件清理的四组真实 GUI 检查通过。整体工作台表单、场景重开和多段 RP 的完整匹配仍需完成。

Qt 与工程基础检查位于 reports/preparation-pyside6.json。检查已使用 Maya 2025 自带的 Python 3.11.4、PySide6 6.5.3 和 Qt 6.5.3。最新入口核对位于 reports/validation/batch011-integration.json；src 下 39 个 Python 文件通过语法检查，52 个注册入口已经解析为可调用对象。

中文工作台已在独立 Maya 2025 GUI 进程中通过参数表单与关键按钮检查。报告为 reports/validation/ui002.json；脚本为 validation/gui002.py 与 validation/ui002.py。截图位于 reports/images。GUI 检查包含 11 个表单构建、颜色操作、名称预览与应用、撤销、错误输入、搜索恢复和来源载入。GUI 检查与各操作的场景检查分开记录。安装卸载与后续工具仍待验证。

首次 standalone 检查在初始化阶段停留。开发者核对本任务进程后终止该进程，预先建立项目 MAYA_APP_DIR，并将 maya.cmds 的导入放到 standalone.initialize 之后。后续两次场景检查均在约 5 秒内正常完成，进程已经退出。

原包扫描现已使用 Maya 2025 的 mayapy 重跑。source-audit/summary.json 记录解释器和语法解析结果。早期 Maya 2024 检查记录保留为准备阶段历史。

第三轮新增 batch009-multisegment.json 和两个 recovery GUI 报告。原 batch009-poses.json 的三个案例已全部通过。多段报告的四个普通 RP 案例通过；三个空间弹簧案例仍失败，报告整体保持 failed。自动失败恢复和重开场景的检查使用原生事件；脚本还核对原有独立撤销历史。新增检查仍未完成手掌模式、父级变换、外部绑定、关键帧与工作台接入。可用工具数量保持 36。

追加的独立历史检查使 ui009-spring-recovery.json 保持 failed：场景值已恢复，但回调后的撤销历史为空。开发者保存了 history-failure 报告。原先对空历史调用 Undo 的检查不能证明它保留其他操作；当前检查已加入独立编辑。该问题仍待修复。

第四轮使用实际独立命令与 Undo/Redo 更正了早期撤销名称检查。当前 spring-recovery 报告通过五项检查；旧“历史清空”的结论不再成立。新增 keys 报告通过两段与三段的两帧播放及 Undo/Redo；environment 报告通过三个命名空间、父级变换与手掌模式案例；external 报告通过四项独立外部绑定检查。空间弹簧匹配报告仍失败，本批可用工具数量保持 36。

第五轮的 multisegment 报告七个案例全部通过；原空间弹簧失败已解决。keys 报告增加空间弹簧两帧播放与 Undo/Redo；controls 报告通过五组边界、扭转和整体缩放检查；reference 报告通过四项引用角色检查；failure-restore 报告通过两条真实恢复路径。GUI spring-recovery 报告使用额外旋转驱动的失败场景，五项检查通过。工作台表单和自动服务接入仍待完成，本批尚未登记为可用工具。

第六轮完成第九批。ui009.json 的八组实际工作台检查、ui009-events.json 的四组自动事件检查，以及 ui009-spring-recovery.json 的五组失败恢复检查全部通过。工作台关闭后，自动服务继续运行；场景重开会重建事件；停止服务保留其他 Maya 事件。第九批新增三个动作，覆盖两项来源。

第十批已完成三项来源的 2,663 行完整阅读，并新增三个动作。batch010.json 通过五组拉伸、布局、扭转、FK、Undo/Redo 和输入检查；batch010-environment.json 通过六组空间曲线、真实蒙皮、负向 X、父级变换、命名空间、场景重开、工具输入边界与分段无缝匹配检查；ui010.json 通过五组实际工作台检查。第九批创建探查因共享创建器修改而重跑并通过。本批累计工具数与覆盖数均为 42，测试进程已退出。

第十一批已完整读取五项来源的 1,395 行。弹簧曲线的三个动作通过九组场景检查和五组 GUI 检查。报告为 batch011-spring.json 与 ui011-spring.json。检查验证数值、时间轴反复拖动、路径变换与曲线点编辑、帧率变化、场景重开、改名、命名空间、选择恢复、固定节点归属和撤销重做。工程累计完整读取 47 项来源、提供 45 个工具、覆盖 43 项来源。四项变形器来源尚未实现，仍在第十一批待办中。两个失败报告保留了修复前的表达式语法与命名空间问题。新 GUI 进程已正常退出。

第十一批第二轮新增五个簇与线变形工具。batch011-deformers.json 通过七组基础检查，batch011-deformers-environment.json 通过九组环境与边界检查，batch011-spring-deformer-workflow.json 通过三组组合流程检查。ui011-deformers.json 在真实 Maya GUI 会话中通过六组按钮、模型载入、权重笔刷填充与撤销、错误反馈和布局检查。当前系统缺少副屏，工作台以隐藏部件渲染运行，截图已经保存。共享簇权重检查与弹簧场景检查均已重跑并通过。工程累计提供 50 个工具、覆盖 45 项来源，剩余 180 项。两项软修改仍在第十一批待办中。

第十一批第三轮完成两种软修改工具，新增 13 组场景检查和五组工作台检查。报告为 batch011-softmods.json、batch011-softmods-environment.json 与 ui011-softmods.json。工作台已检查全部 52 个参数表单。GUI 会话以隐藏部件渲染运行，测试进程 9856 已退出。第十一批累计通过 41 组场景检查和 16 组 GUI 检查。工程当前提供 52 个工具，覆盖 47 项来源，剩余 178 项来源待处理。第十二批计划读取尾巴与飘带工具。
第十二批完成可变 FK 与可变 IK，batch012-variable.json 通过六组检查，batch012-variable-environment.json 通过四组检查，ui012-variable.json 通过四组工作台检查。来源变换、总控制器均匀缩放、实际蒙皮、拉伸和场景重开均已检查。缩放初次失败证据已保留。GUI 使用隐藏部件渲染，进程 39352 已退出。当前完整读取 49 项来源，验证 54 个工具，覆盖 48 项来源。Overlapper 已读源码，动画功能继续开发。

第十二批第二轮新增延迟跟随与调试清理工具。batch012-overlap.json 通过六组检查，batch012-overlap-environment.json 通过七组检查，ui012-overlap.json 通过四组工作台检查。原约束、原动画层、帧范围外曲线、锁定轴、层级分支、风和循环已验证。两份失败报告已保留。GUI 使用隐藏部件渲染，进程 45452 已退出。第十二批累计通过 23 组场景和八组 GUI 检查。工程提供 56 个工具，覆盖 49 项来源，剩余 176 项来源待处理。

第十三批第一轮完成目标对称七个操作。batch013-symmetry.json 和 batch013-symmetry-environment.json 共通过 12 组场景检查。ui013-symmetry.json 通过五组工作台检查，并遍历全部 63 个表单。基础配对持久化、实际 blendShape 变形、三轴双向镜像、不同模型变换、拓扑变化、顶点锁定和失败恢复均有检查。GUI 使用隐藏部件渲染，进程 23864 已退出。工程完整读取并覆盖 50 项来源，提供 63 个已验证操作，剩余 175 项来源。第十三批继续开发。
