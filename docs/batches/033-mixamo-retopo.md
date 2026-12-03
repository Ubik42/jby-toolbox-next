# 033 Mixamo 控制绑定、MD 手工重新拓扑与表情插件（重新评估）

三个来源在之前的批次中标为 decided。本批重新阅读原代码，按本工程结构独立实现可迁移的部分。

## 9b3c4f03c0ba Mixamo_Auto_Control_Rig_v_1_6_0（rig.mixamo、rig.mixamo_match）

- 原文件：`MSTools/绑/Mixamo_Auto_Control_Rig_v_1_6_0.py`（9 行，只导入 `MayaAutoControlRig`），实际实现在 `MST_DATA/scripts/MayaAutoControlRig/`：`DJB_Character/Character.py` 4803 行、`CharacterNode.py` 1201 行、`UI/Main_UI.py` 688 行、`Utils/General.py` 246 行。`UI/Version_Info.py` 写明 Copyright Mixamo 2012-2015，作者 Dan Babcock，没有开放许可；Python 2（cPickle、print 语句、隐式相对导入）。没有复制代码。
- 关键行号：
  - `Character.py` 43-161：Mixamo 关节名（Hips、Spine…Spine3、Neck、Neck1、Head、HeadTop_End、Left/Right Shoulder、Arm、ForeArm、Hand、手指 1-4、UpLeg、Leg、Foot、ToeBase、Toe_End）。
  - `Character.py` 781-1190 `makeControls`：躯干、肩、手指为 normal 控制器，手臂和腿同时有 FK 与 IK 控制器。
  - `CharacterNode.py` 1077-1107：ikRPsolver 手臂和腿，极向量约束；脚的 IK 控制器加 FootRoll、ToeTap、ToeSideToSide、ToeRotate、ToeRoll、HipPivot、BallPivot、ToePivot 等属性；1143-1154 Options 控制器的 FK_IK 切换属性与手指弯曲属性。
  - `Character.py` 2326/2366：脚掌到脚趾的 ikSCsolver；2403-2509：FootRoll 经 multiplyDivide 驱动踝和脚掌枢轴。
  - `Character.py` 2940-3017：每个肢体一个 reverse 节点，FK_IK 驱动绑定骨骼上 parentConstraint 的 FK/IK 权重，并切换 FK/IK 控制器和骨骼的显示。
- 迁移处理（`features/mixamo_rig.py`）：
  - 用正则 `(.*mixamorig\d*[:_])Hips` 从所选关节向上找 Hips，支持 `mixamorig:`、`mixamorig1:` 命名空间和 `mixamorig_` 前缀；不选择时查找场景中唯一的 Mixamo 骨架。缺少必需关节时列出缺少的名称。
  - 本工程的 `rig.ikfk` 要求骨骼段沿局部 X 轴且起始关节旋转为零，Mixamo 骨骼沿局部 Y 轴并带旋转，所以没有直接调用；复用其中的 `pole_position`、`_constraint_mix`、`_message/role_nodes` 和 `controller_shapes.preset`。
  - 结构：`<名称>_Rig` 下有 Global 控制器和隐藏的 `_System`。Hips 控制器父子约束 Hips；脊柱、颈、头、肩为方向约束的 FK 控制器，层级按骨骼祖先自动嵌套。手臂和腿各复制一条 FK 链和一条 IK 链（放在跟随父骨骼的系统组中），FK 控制器方向约束 FK 链，IK 用 ikRPsolver 和极向量控制器。切换控制器的 `ikfk`（0 为 FK，1 为 IK）经 `_constraint_mix` 混合到绑定骨骼，同时切换控制器显示。手指控制器放在跟随绑定手骨骼的组下。
  - 脚：IK 控制器下按 脚跟 → 脚尖 → 脚掌 / 脚趾敲击 的顺序建立枢轴组。`footRoll` 经 clamp 分成正负两部分：正值绕脚掌抬脚跟，负值绕脚跟抬脚尖。另有 toeRoll、toeTap、toeSide、heelPivot、ballPivot、toePivot。脚跟位于踝在地面上的投影，地面高度取踝、脚掌、脚尖的最低点。
  - 角色朝向由左右大腿的位置和世界 Y 轴确定；控制器形状按骨骼方向摆放。
  - `rig.mixamo_match`：原工具没有匹配命令，本入口补充 IK/FK 切换的对齐：FK 方向按 IK 骨骼计算；IK 控制器按 FK 末端骨骼计算（先把脚的属性归零），极向量按 FK 骨骼平面放置，可选打关键帧。
- 差异与未迁移：原工具的核心卖点是动画数据层（AnimData 骨骼、AnimDataMult、在不烘焙的情况下跟随导入的 Mixamo 动画），以及 FBX 导入导出、批处理、烘焙到控制器、ZV 动力学链和 FacePlus。本工程只做控制绑定：绑定骨骼已有关键帧或输入连接时拒绝执行。动画重定向可用 Maya HumanIK，动力学链使用 spring/overlap 工具。

## df713ef8d2cf DS_Marvelous_Designer_Retopo_Toolkit_Maya2022（mesh.md_* 、mesh.zipper_edges、mesh.relax_interior）

- 原文件：`MSTools/建模/DS_Marvelous_Designer_Retopo_Toolkit_Maya2022.py`（1220 行，Derrick Sesson，1.0.0，只有作者头，没有许可文本；PySide2 窗口、maya.OpenMayaUI）。没有复制代码。
- 与已有工具的分工：`mesh.md_cloth_retopo`（批次 024）是自动路线，生成均匀网格并包裹。本工具是手工路线：版片边界曲线 → 调整段数 → NURBS 面片 → 四边面 → 包裹到 3D 布料。新模块 `features/md_retopo.py` 只实现手工路线中的操作。
- 关键行号与对应入口：
  - `createBorderCurves` 367-434 → `mesh.md_border_curves`：原工具对每条边界边用 `polySelectConstraint(propagate=4, m2a=angle)` 扩展成段，再 `polyToCurve`。本工程用 OpenMaya 读取边界环，在转角大于阈值处断开，结果相同但不依赖选择约束。曲线带段数注释（`create_annotation` 1138-1156），随机颜色（`random_color` 1122-1135）改为按黄金角取色，结果可复现。
  - `rebuildCurve` 492-511、`normalizeCurves` 469-489、`mergeCurves` 437-466、`splitCurve` 513-612 → `mesh.md_edit_curves` 的四种模式。拆分时先保持控制点重建为一阶，再在 `u[n]` 处断开（可从末端计数，或使用所选的单个控制点）。
  - `createSurface3` 678-692、`createSurface4` 694-708 → `mesh.md_patch_surfaces`（3 条曲线为双轨面，4 条为边界面，随后重建为一阶面片）。原版固定重建为 4×4 段，本工程默认 4×4，段数为 0 时保留曲线控制点。
  - `reverseSurfaceDirection` 711-726、`splitSurfaceU/V` 729-879 → `mesh.md_edit_surfaces`。拆分后的两块保留原段数，不再统一重建为 4×4。
  - `convertToPoly` 881-911、`mergePolyMeshes` 914-937、`mergeVertices` 940-956 → `mesh.md_surfaces_to_mesh`（nurbsToPoly 按控制点生成四边面、polyUnite、polyMergeVertex）。
  - `transfer` 1014-1082 → `mesh.md_wrap_retopo`：2D 版片 UV 按世界空间传给重新拓扑模型，2D 版片 UV 按拓扑传给 3D 布料，再在 UV 空间传递位置。原版第二步直接改写 3D 布料的 UV；本工程在 3D 布料的临时副本上进行，原模型不变。两份版片拓扑不一致时拒绝。
  - `zipper` 1100-1119、`en_zipperEdge` 1161-1210（原注释说明来自未知作者）→ `mesh.zipper_edges`。原版用 `polyMergeVertex d=10000` 合并两端顶点，再找新顶点的两条边界边继续；循环模式靠异常退出，会一直合并到外轮廓。本工程按位置找回合并后的顶点，在下一对边夹角大于 `max_angle`（默认 60°）或两边同属一个面时停止。
  - `relaxVertices` 987-1011 → `mesh.relax_interior`（排除边界顶点后 polyAverageVertex）。
  - `transferUvs` 959-984 与已有 `uv.transfer` 重复，不另建入口；`displayTotalCVs` 348-364 只是界面计数。

## 5085df9c7437 萌芽神级表情插件（rig.face_jaw、rig.face_curve_joints、rig.eye_aim）

- 原文件：`MSTools/绑/萌芽神级表情插件.py`（2 行，`import face`），实现在 `MST_DATA/scripts/face/`：17 个 Python 2 / pymel 文件，约 3600 行（`lip.py` 635、`eye.py` 535、`actions.py` 437、`weight.py` 272、`selection.py` 229、`brow.py` 213、`ui.py` 214 等），另有 `controls/*.json` 控制器形状、`weights/*.json` 预设权重和图片按钮。没有作者与许可声明。
- 判断：核心是一套通用的引导式骨骼面部绑定。用户在任意头部模型上选择边线或顶点作为 Selection* 引导（`selection.py` 25-140），`build.py` 13-34 依次构建下颌、嘴唇、鼻子、鼓腮、眼睛、脸颊和眉毛。输入不依赖外部绑定系统的命名，但构建过程依赖约 30 个固定的内部节点名（`actions.find_node_by_name`、`|FaceGroup|…` 绝对路径），嘴唇部分依赖固定的形变数值和固定拓扑面片上的预设权重。因此改为 partial：独立实现通用部件，其余部分写明原因。
- 已实现（`features/face_rig.py`）：
  - `rig.face_jaw`，对应 `jaw.py` 128-179：控制器位于下巴，`tx/长度` 驱动偏航、`-ty/长度` 驱动开合，tz、rz 直通；上颌组只在合拢方向跟随（rotateX 上限 0，原版限制 -45 到 0），并跟随一半偏航。原版用 unitConversion 直接把长度换成弧度，本工程用 multDoubleLinear 换成度数，结果相同。原版把转轴强制放到 X=0，本工程保留选择点的 X。输出 Jaw_JNT 和 JawUp_JNT。
  - `rig.face_curve_joints`，对应 `selection.py` 25-77（边线转一阶曲线；环形边在最左、最右点分为上下两条；曲线统一从 -X 指向 +X）以及 `lip.py`、`brow.py` 中沿曲线分布的次级控制。原版用 loft 曲面、毛囊和预设权重驱动，本工程重建曲线后调用已有 `curve.cv_controls`（簇控制器），再用 pointOnCurveInfo 沿曲线均匀放置关节。
  - `rig.eye_aim`，对应 `eye.py` 409-489：眼球关节瞄准单眼控制器，单眼控制器都在总瞄准控制器下。原版的眼睛 SDK 控制器与 follow 权重切换没有迁移。
- 未迁移：`lip.py` 311-606 的 24 个嘴型 blendShape 目标及其固定驱动关键帧数值；`weights/*.json` 预设权重（只适用于工具自己生成的固定拓扑面片）；鼓腮与脸颊体积（`bulge.py`、`check.py`）；眼睑曲面、上下眼睑碰撞与跟随（`eye.py` 44-320、489-505）；舌头和牙齿（`jaw.py` 8-127）；`targes.py` 拆分嘴型；图片按钮界面（`ui.py`）。替代方案：次级控制用 `rig.secondary_controls`，嘴型修正用 corrective/blendShape 相关工具，表情面板用 `controller.face_frame`。
