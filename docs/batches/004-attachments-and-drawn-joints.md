# 第四批：表面附着与绘制关节

本批新增 4 个工具，覆盖 4 项来源候选。工程累计提供 20 个工具，覆盖 19／225 项来源。开发者已完整阅读 21 项候选的实际逻辑；另外 4 项仍只读取了入口。

| 新工具 | 来源标识 | 完整阅读范围 |
| --- | --- | --- |
| attachment.rivet | b0cf50ccb9e2 | MSTools/绑定/创建Rivet.mel:1–120 |
| attachment.tracking_joints | 6ad59aa3b024 | MSTools/绑定/批量建立跟踪骨骼.mel:1–48 |
| attachment.follicle | 7c6134ff2415 | animate8/绑定/毛囊附着绑定工具.mel:1–167 |
| joint.draw | 0e364c97a9b3 | animate8/绑定/关节绘制工具.mel:1–90 |

共同路径前缀为 MST5_2022_07_29_11_03_06/resource/tools/。原跟踪工具调用宿主 doCreatePointOnPolyConstraintArgList。开发者已核对 Maya 2025 对应脚本；脚本组装并调用原生 pointOnPolyConstraint。新实现直接使用 Python 命令，并设置本工具创建的 UV 控制属性。

Rivet 保留两边附着和 NURBS 参数点附着。两边模式使用 curveFromMeshEdge、loft 和 pointOnSurfaceInfo，曲面点模式直接连接世界曲面。新工具把法线作为 Y 轴，把 V 切线整理为 Z 轴，并通过矩阵得到附着朝向。工具使用世界模型数据，支持来源的旋转与缩放。工具报告不同模型、重复边、实例路径、参数越界和退化曲面。输出位置与旋转采用世界坐标；输出节点关闭 inheritsTransform，以避免父组带来的重复变换。

跟踪骨骼保留每个顶点一个关节、一个偏移组和 pointOnPolyConstraint 的行为。新工具使用明确的 UV 集，并拒绝缺失 UV 或具有多组 UV 的接缝顶点。工具核对初始附着位置与顶点位置；重叠 UV 导致位置不符时，工具会撤销本次创建并显示原因。

毛囊工具保留模型与曲面来源、最近表面位置、父约束和保持原位置选项。模型模式通过 API 查询世界位置对应的 UV；曲面模式使用最近点节点，并把原生参数换为毛囊的归一化参数。新工具支持其他 UV 集与非 0–1 曲面参数范围。保持原位置会保留目标初始变换；关闭此项会把目标移到表面，并保留初始朝向。工具通过父约束保持偏移，用户原有 pivot 保持原值。工具拒绝已有输入、锁定和会形成依赖循环的目标。

绘制工具使用 Maya 原生 PencilCurveTool。会话记录已有曲线的 UUID，只处理启动后出现的新曲线。工具等待鼠标释放和曲线稳定，再按参数位置生成骨骼链。用户可以在会话中调整下一条曲线的段数、名称和半径，并选择是否删除曲线。工具把生成与删除放到一次撤销中。撤销恢复的曲线会保留原 UUID，因此工具不会再次转换它。

绘制会话拥有自己的三个 scriptJob 和一个 Qt 计时器。停止、离开工具、换场景或关闭工作台都会停止计时器并清理这些事件。Maya 正在执行的 scriptJob 无法立即删除；工具会在回调返回后清理该事件。工具不会移除其他脚本的事件。

场景报告为 reports/validation/batch004.json，共 6 组检查。真实 GUI 报告为 reports/validation/ui004.json，共 7 组检查，覆盖全部 20 个表单、附着按钮、绘制转换、原曲线保留、动态参数、撤销和事件生命周期。原生笔刷输入另由 validation/gesture004.py 检查。该检查向本任务的视图发送局部 Qt 鼠标事件；检查不移动系统光标。原生绘制报告为 reports/validation/gesture004.json。

开发者保留了首次失败记录。场景检查首先修正了测试查询产生的额外撤销记录，随后发现原生点约束的 UV 属性已经连接到工具创建的组。新实现改为修改该组上的 UV 控制属性。GUI 检查发现已有曲线 UUID 收集方式不正确，开发者改为逐 shape 查询，并验证已有曲线保持原值。GUI 检查还发现事件回调内的删除限制，开发者增加了延后清理。最终报告的 status 决定本批是否已验证。

Rivet 文件标注版本 20070620；该副本没有完整作者与许可说明。大肥羊跟踪工具也没有完整许可说明。Animate8 文件头要求注明来源，并限制未经授权的商业使用。工程保留这些记录。新代码没有复制原 MEL 界面或正文。

原生节点参考：[pointOnPolyConstraint](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-Tech-Docs/Nodes/pointOnPolyConstraint.html)、[follicle](https://help.autodesk.com/cloudhelp/2023/CHS/Maya-Tech-Docs/Nodes/follicle.html)。来源副本、源码指纹与阅读范围保存在 config/source-reading.json 与 config/migration-map.json。

下一批将继续处理已读取的蒙皮复制工具与权重操作。安装卸载、复杂绑定和其他来源仍待开发。
