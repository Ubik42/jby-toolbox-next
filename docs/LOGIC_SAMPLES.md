# 代表工具的逻辑阅读

本记录覆盖 12 个候选入口或短脚本。下表中的“完整短脚本”表示已从头读到尾。“入口”表示仍需读取实际实现模块。Maya 场景功能均待验证。

所有来源路径以 `MST5_2022_07_29_11_03_06/resource/tools/MSTools/` 为前缀。展开根目录位于 `D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18`。来源标识与 SHA-256 保存在工具清单中。

| 工具 | 阅读范围 | 原逻辑与新实现要求 |
| --- | --- | --- |
| 批量设置控制器颜色 | 完整短脚本；绑定/批量设置控制器颜色.mel:1–82 | 原脚本提供 0–31 索引颜色。第 54–78 行修改 joint 或 shape 的 overrideEnabled 与 overrideColor。原脚本在循环中使用 pickWalk 改动整个选择，并用原索引访问新选择。新实现应逐对象查询 shape，处理多 shape，并保留选择。 |
| 选择当前所有子控制器 | 完整短脚本；动画/选择当前所有子控制器.mel:1–19 | 原脚本展开选中节点的层级，收集 nurbsCurve 的父 transform。新实现应使用完整路径、去重，并处理空结果。 |
| 把所选择的物体属性回归默认 | 完整短脚本；动画/把所选择的物体属性回归默认.py:1–24 | 原脚本读取 Channel Box 的选中属性。用户未指定属性时，脚本处理全部可动画属性。脚本只取默认值的第一项，并直接写入。新实现应处理多值、锁定、连接和默认值缺失，并给出跳过结果。 |
| 创建Rivet | 完整短脚本；绑定/创建Rivet.mel:1–120 | 两条多边形边通过两个 curveFromMeshEdge、一个 loft 和一个 pointOnSurfaceInfo 产生附着位置。曲面参数点直接连接 pointOnSurfaceInfo。脚本将位置、法线和 V 切线连接 locator 与 aimConstraint。新实现应核对两边是否属于同一 mesh，使用完整 shape 路径，并验证朝向、缩放与撤销。 |
| 增加骨骼段数大法 | 完整短脚本；绑定/增加骨骼段数大法.mel:1–57 | 原脚本取选中节点的第一个子节点，在父子世界位置之间等距插入关节，再恢复链条层级。新实现应明确选择 child joint，验证分支、数量、朝向、缩放和 skinCluster 影响。 |
| 批量复制蒙皮权重 | 完整短脚本；绑定/批量复制蒙皮权重.mel:1–46 | 原脚本把第一个选择当作来源，将最后一个选择的子层级 mesh 当作目标。脚本按 closestPoint 和骨骼匹配复制。新实现应显式识别 source／target skinCluster，并核对多源、空选择和未绑定目标。 |
| 新复制权重大法 | 完整短脚本；绑定/新复制权重大法.py:1–81 | 原脚本递归收集后续选择的 transform，查找来源历史中的 joint 与 skinCluster，再为未绑定目标创建 skinCluster 并复制权重。脚本使用 Python 2 的迭代器 next 方法。新实现应从 skinCluster 查询影响骨骼，限制目标为有效 mesh，并处理多个 skinCluster。 |
| 重命名工具-主任推荐版 | 入口；建模/重命名工具-主任推荐版.py:1–3 | 入口导入 ig_EzRename，执行 reload，再打开 UI。实际源码位于 MST_DATA/scripts/ig_EzRename.py。开发者下一步应读取重命名规则与冲突处理。 |
| bezier权重工具 | 入口；绑定/bezier权重工具.py:1–2 | 入口执行 weights.ui.show。实际实现位于 MST_DATA/scripts/weights。开发者下一步应读取 UI、Bezier 算法和权重写入。 |
| 一键拉伸绑定工具 | 入口；绑定/一键拉伸绑定工具.py:1–2 | 入口打开 ao_ribbonizer.UI。实际源码位于 MST_DATA/scripts/ao_ribbonizer.py。开发者下一步应读取曲面、骨骼、控制器与缩放关系。 |
| 尾巴飘带绑定工具 | 入口；绑定/尾巴飘带绑定工具.py:1–2 | 入口调用 rigtools.variableKinematics.build_ui。实际源码位于 MST_DATA/scripts/rigtools/variableKinematics.py。开发者下一步应读取绑定图与辅助模块。 |
| ngSkinTools | 入口；绑定/ngSkinTools.py:1–11 | 入口按当前 Maya 版本拼接插件目录，加载 ngSkinTools，再打开其 UI。原包缺少 2024 插件目录。开发者应核对 Maya 2024 对应版本和新版 API，并为旧场景数据确定处理方式。 |

这些样本支持第一批从控制器和小型通用操作开始。复杂权重与绑定工具的主要工作位于入口背后的模块。
