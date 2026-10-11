# 第十四批：控制器形状与创建流程

本批已完成 BB、JT、KK 和 mz 四项来源。开发者完整读取 7442 行源码，新增 40 个统一操作，并复用一个颜色入口。本批形成 41 个来源与入口映射，累计通过 121 组场景与环境检查、49 组工作台检查。工程已有 116 个操作，完整读取并覆盖 57 项来源，剩余 168 项来源。

| 来源编号 | 原入口 | 行数 | 作者与许可证据 | 完成范围 |
| --- | --- | ---: | --- | --- |
| 36640bee7f95 | BB控制器创建工具.mel | 712 | LiuBen；文件头记录 2016–2020 年修改 | 十二个新入口与颜色复用 |
| 9ccd0726928f | JT_Controller_Tools_Ver_2.0.py | 1244 | professor Li；文件头允许使用和修改 | 十个控制器入口、Ribbon、整套绑定与权重镜像 |
| b305c24b58c2 | KK牌控制器创建工具.mel | 2086 | Karim Kashefy；KK 1.8；文件头没有明确开源许可 | 八个入口，28 种默认原始形状 |
| 64e2a8805552 | mz控制器工具.py | 3400 | Mingquan Zhou；mz 1.0.0；参考 KK 1.7；文件头没有明确开源许可 | 八个入口，45 种预设和复合子控制器 |

BB 记录位于 [BB 控制器流程](014-bb-controller-workflows.md)。JT 记录位于 [JT 控制器与补偿跟随](014-jt-controller-workflows.md)、[JT Ribbon](014-jt-ribbon.md)和 [JT 整套绑定与权重镜像](014-jt-rig-mirror.md)。JT 镜像保留完整运算图、动画、约束、IK、路径骨骼、Ribbon 和实际蒙皮模型的验证证据。

KK 当前默认创建方式读取本机原始数字数据，保留轮廓、点序、节点参数和采样。工程保留可选独立几何方式及其差异报告。当前记录位于 [KK 原始数据与完整流程](014-kk-source-geometry.md)。[KK 阅读](014-kk-controller-reading.md)、[编辑与滑块](014-kk-controller-editing.md)、[创建流程](014-kk-controller-creation.md)和 [连续曲线](014-kk-single-trace.md)保存各轮依据。

mz 保留 45 种预设中的 57 条曲线，包括一次、二次和三次曲线。手掌、嘴唇、双眼和爪子保留可单独编辑的子控制器。八个入口覆盖创建、多层组、原位镜像、颜色、多对象形状合并、轴心居中、冻结和九通道解锁。记录位于 [mz 完整流程](014-mz-controller-workflows.md)。

KK 和 mz 的默认原始几何依赖用户本机来源文件。读取器只提取数字数据；新工具不会执行或导入旧代码。生产代码没有嵌入原始控制点表。安装流程还需要提供数据路径配置，并保留来源许可记录。

本批工作台检查使用真实 Qt 控件和按钮。当前机器只有主屏，检查采用隐藏部件渲染。可见鼠标操作仍待验证。

当前状态保存在 config/development-state.json、config/migration-map.json、config/source-reading.json 和 reports/migration-coverage.csv。下一批继续处理蒙皮编辑与权重工作流程。整体 goal 继续包含全部剩余来源、安装、卸载和完整交付验收。
