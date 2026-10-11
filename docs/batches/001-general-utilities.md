# 第一批：控制器与通用操作

本批的目标宿主为 Maya 2025。开发者已完整阅读下列 8 项来源脚本，并以 Python 3 与 maya.cmds 独立实现公共操作。实现位于 features/general.py，共同的节点查找、跳过原因和 Undo 组织位于 host/scene.py。

| 新入口 | 原工具 | 来源标识 | 来源行为位置 |
| --- | --- | --- | --- |
| controller.color | 批量设置控制器颜色 | 7729a8c0f17e | MSTools/绑定/批量设置控制器颜色.mel:54–78 |
| controller.select_children | 选择当前所有子控制器 | b42b68baedef | MSTools/动画/选择当前所有子控制器.mel:1–19 |
| attribute.reset | 把所选择的物体属性回归默认 | b782c1919eb8 | MSTools/动画/把所选择的物体属性回归默认.py:3–24 |
| controller.scale_shape | 曲线形态缩放工具 | bf9827947146 | animate8/绑定/曲线形态缩放工具.mel:29–44 |
| node.lock | 解锁工具 | c5a1cbb5e19a | animate8/绑定/解锁工具.mel:37–59 |
| joint.display | 关节显示模式工具 | 8f6eb45d35aa | animate8/绑定/关节显示模式工具.mel:38–68 |
| attribute.add_numeric | 批量添加属性工具 | 4e74640d19a3 | animate8/绑定/批量添加属性工具.mel:47–82 |
| attribute.connect | 批量连接属性工具 | 09dc98e59918 | animate8/绑定/批量连接属性工具.mel:69–79 |

以上路径的共同前缀为 MST5_2022_07_29_11_03_06/resource/tools/。原包完整路径和指纹保存在 source-audit/tool-catalog.json 中。

颜色操作逐 shape 设置索引颜色，并处理 joint。子控制器选择包含根控制器，并对重复层级去重。属性恢复支持数值与复合数值默认值，并跳过锁定和连接属性。曲线缩放围绕本地原点修改 CV，并保留 transform；具有生成历史的曲线另记跳过原因。

节点锁定操作支持当前节点和整个子层级。关节显示提供 normal、multi-child 和 none 三种 Maya 原生模式。数值属性添加支持整数、浮点数、布尔值和有效范围，并保留已有属性。属性连接默认保留目标已有输入；用户可通过 replace 参数明确替换。

与原来源的差异：新曲线缩放使用明确的本地原点；新属性连接默认不替换已有输入；新属性恢复通过明确参数传入属性名，Channel Box 的用户输入将在 UI 阶段接入；新操作返回 changed 与 skipped 数据。开发者应在 UI 中显示这些行为与跳过原因。

animate8 的来源头部要求个人学习／创作使用，并禁止未经授权的商用和要求注明出处。本批保留该来源条件与作者线索。开发者没有复制原 MEL 界面或脚本正文，新实现使用 Maya 公共 API 独立编写。后续上游复用与发行时应继续保留逐工具来源记录。

本批的场景验证脚本位于 validation/batch001.py。报告位于 reports/validation/batch001.json。报告的 status 与逐项实际结果决定是否标为已验证。GUI 参数区和安装入口将在后续批次完成。
