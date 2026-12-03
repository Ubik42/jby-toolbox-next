# 018 绑定辅助工具

本批处理 10 个绑定类 MEL 来源。原文件均为 GBK 编码，没有开放许可声明，全部独立实现。路径相对于 `MST5_2022_07_29_11_03_06/resource/tools/`。新增模块：`features/rig_cleanup.py`、`features/face_frame.py`、`features/secondary_controls.py`、`features/hair_dynamics.py`、`features/adv_controls.py`。

## 绑定前模型清理工具（ce19683f7322）

`MSTools/绑定/绑定前模型清理工具.mel`，532 行，是 AdvancedSkeleton 的 modelCleaner。`modelCleanGreateGeo`（26–41 行）创建顶层 `geo` 组，并把顶层模型和空组放入其中。`modelCleanGo`（43–445 行）按以下顺序处理场景：修正重名（`modelCleanMakeUniqueNames`，493–530 行），删除图像平面和无效引用节点（101–107、448–462 行），把 place3dTexture 移到世界层级，删除命名空间，按变换重命名形状（126–149 行），删除历史，记录材质分配（153–186 行）并导出材质网络，记录自定义属性和平滑显示（222–285 行）。之后它逐个冻结模型，导出 OBJ，新建场景，导入 OBJ，再恢复名称、属性和材质（287–434 行）。

迁移结果：

- `mesh.geo_group` 对应 26–41 行。
- `mesh.rebuild_clean` 取代 OBJ 往返。工具删除历史、冻结变换，新建 mesh 形状，从旧形状的 `outMesh` 取得一次网格数据后断开连接，再恢复逐面材质、`doubleSided`、平滑显示和标量自定义属性，最后删除旧形状并沿用旧名称。这样做不新建场景，也不需要 objExport 插件和临时文件。旧形状上的隐藏数据和多余节点会被清除。差异：多 UV 集、顶点色和折边会保留，原工具经过 OBJ 后会丢失这些数据。
- `scene.rig_cleanup` 删除图像平面、未使用的中间模型和无效引用节点，并把三维贴图坐标移到世界层级。原工具不加检查地删除全部中间模型，本工具跳过仍被变形器使用的中间模型。
- 重名修正、形状重命名和删除命名空间由 `name.unique`、`name.shapes`、`name.strip_namespace` 实现，这三个入口同时服务下面的模型检查工具。

## 模型检查绑定工具（54a853b1e6d2）

`animate8/绑定/模型检查绑定工具.mel`，781 行。功能如下：

- 重名修正（633–691 行）和形状重命名（742–769 行），可选“选择及子物体”或“全部”。
- 删除命名空间（729–740 行），删除中间模型和 ImagePlane，把 place3dTexture 放入 `gtPlace3dTextureGrp`（694–727 行）。
- 对称检查 `gtabCheckSym`（399–549 行）以 X=0 为中心配对顶点，并选择不对称的模型。
- 中心顶点的选择与修正（361–397 行）。
- 删除一侧（299–323 行）：按物体空间删除接触 x>0.001 或 x<-0.001 顶点的面。
- 镜像合并（325–359 行）：复制物体，负缩放后与原物体 polyUnite，再按 0.01 合并顶点。
- 左右镜像（185–297 行）：用 closestPointOnMesh 找镜像位置的最近顶点并写入位置；要求两侧顶点数相同。选择两个顶点时只镜像这一对。
- 隐藏界面中按顺序载入的多顶点镜像（112–122、146–183 行）。

迁移结果：对称检查合并到已有的 `target.check_symmetry`，该工具选择不对称顶点而不是模型。场景清理和名称功能与上一来源共用入口；place3dTexture 改为移到世界层级，不创建专用组。新增 `mesh.center_vertices`、`mesh.delete_half`、`mesh.mirror_combine`、`mesh.mirror_shape`，并增加轴向参数。`mesh.mirror_combine` 冻结镜像副本后反转其法线，使合并结果法线一致，同时保留原名称和父级。`mesh.mirror_shape` 用 `core.nearest` 在目标侧顶点中查找最近点。选择顶点时它覆盖原来的单对镜像和隐藏的按顺序镜像。

## 批量改名工具1（36a822b78b22）

`MSTools/绑定/批量改名工具1.mel`，283 行。`gxb_BRrenameTool_Main`（202–277 行）提供加前缀、加后缀、替换字符、取新名加编号和形状重命名（`BRrenShap`，161–188 行，一个形状命名为“名Shape”，多个形状命名为“名Shape1..n”），范围为所选或包括子物体。前四种合并到已有的 `name.rename`，形状重命名由 `name.shapes` 实现。`name.shapes` 不重命名中间形状。

## 批量改名工具2（467a522fbd77）

`MSTools/绑定/批量改名工具2.mel`，624 行。`ap_RenameObjs_Rename`（283–365 行）按层级由深到浅处理前缀、整名、去掉末尾数字后加后缀、替换和追加编号（起始、步长、位数，369–428 行）。这些功能都由已有的 `name.rename` 覆盖。去掉末尾数字后加后缀可以用正则查找替换完成。`makeObjsUnique` 按钮（55–56 行）调用的过程不在该文件中，其功能由 `name.unique` 实现。前后缀文件弹出菜单、选择列表和 scriptJob 属于界面辅助，不迁移。

## 删除场景中音频文件（67d7b878bebe）

`MSTools/绑定/删除场景中音频文件.mel`，27 行。确认后删除全部 `audio` 节点（7–15 行），没有音频时报错。新入口为 `scene.delete_audio`，确认对话框由撤销代替，引用节点会跳过。

## 表情控制框工具（3af0c21efea0）

`animate8/绑定/表情控制框工具.mel`，671 行。`gtfaceSetupFrame`（82–108 行）创建 `名字_faceFrame`（±6 外框和 0.975 倍内框）与 `FrameHnum` 计数属性。`gtfaceSetupFrameH`（110–607 行）按方形、横向、竖向、眼睛四种类型创建子框 `faceFrameH#`、带锁定通道和 transformLimits 的圆形控制钮，以及缩小 0.2 的 Times New Roman 文字标签。方形可以斜向 45°，眼睛类型另有上下眼皮控制，范围固定。`gtfaceSetupFrameHFinal`/`Edit`（609–668 行）切换颜色 22 和模板显示。

新入口为 `controller.face_frame`、`controller.face_slider`、`controller.face_frame_display`。差异：三重节点的三次方形曲线改为一次折线；眼睛主控制的 0.75 纵向缩放直接写入 CV，不再锁定在缩放通道上；文字标签合成一个节点并以 `faceSliderLabel` 属性识别，原版依靠“最后一个子物体”识别；标签命名为“控制钮_label”，避免多个 `faceConName` 重名。已有的 `kk.slider` 只创建单个矩形滑块，没有总框、类型、文字和显示切换，因此新增入口。

## 次级绑定小工具（84f46dfb8a10）

`MSTools/绑定/次级绑定小工具.mel`，398 行，劲爆羊 SECtrl v1.1。`start_JBY`（167–396 行）复制模型，用 blendShape 让复制模型跟随原模型，再给复制模型绑定零位骨骼。按镜像选项补充镜像定位器（193–240 行）。每个定位器用 closestPointOnMesh 求 UV，生成毛囊、次级骨骼和骨骼组，用 `-ai` 以 0 权重加入 skinCluster，把 `parentInverseMatrix` 接到 `bindPreMatrix`（289–309 行），创建不参与渲染的 NURBS 球控制器并附加随机放射线（313–370 行），用父约束和缩放约束驱动骨骼（375–376 行），最后隐藏原模型。

新入口为 `rig.secondary_controls`。差异：closestPointOnMesh 读取 `worldMesh`，原模型有变换时位置仍正确；控制器组直接放在毛囊下的表面点处；控制器与骨骼同处毛囊空间，改为直接连接 t/r/s，不再使用约束；随机放射线改为固定的六向放射线。

## 骨骼动力学工具（21b94f3f396a）

`MSTools/绑定/骨骼动力学工具.mel`，616 行。

- `soul2`（487–574 行）给非末端骨骼加圆环形状，并用 t/r 数值创建 `_grp` 组。
- `FY_MakeJointChainDynamic`（196–435 行）沿骨骼创建一次曲线，调用 makeCurvesDynamicHairs，把毛囊、根骨骼和 hairSystem 放到 `LOC_根骨骼` 下，用输出曲线建立样条 IK，再创建 implicitSphere 控制球。控制球的属性连接 hairSystem（377–392 行），`active` 同时驱动 simulationMethod 和 ikBlend。可选尾端约束使用 Rubber Band 毛发约束，其 glueStrength 由 tipPin 驱动（404–417 行）。
- 其余过程：碰撞球（453–468 行）、碰撞关系（440–451 行）、带噪波表达式的 air 场（98–190 行）、动力场连接（472–484 行）、烘焙（63–94 行）、删除（2–61 行）。

新入口为 `joint.curve_shapes`、`rig.hair_chain`、`rig.hair_collider`、`rig.hair_air`、`rig.hair_connect`、`rig.hair_bake`、`rig.hair_remove`。差异：

- nucleus、hairSystem、毛囊和输出曲线按 makeCurvesDynamic 的连接方式直接建立，不依赖选择状态和自动生成的组。
- `LOC_..._grp` 放在根骨骼原父级下；删除系统时骨骼链移回原父级，原版移到世界层级。
- 输出曲线关闭 inheritsTransform，避免双重变换。
- 原版创建了 `strength` 属性但没有连接，现在接入 `turbulenceStrength`；未使用的 `turbulenceCtrl` 属性不创建。
- 碰撞球和尾端约束接入下一个空闲的 `inputHairPin`，原版强制占用索引 0，会覆盖尾端约束。
- 系统节点通过控制球上的 message 属性记录，原版沿 `.mass` 连接逐级查找。
- 骨骼偏移组按世界矩阵对齐后清零平移、旋转和骨骼方向，修正原版忽略骨骼方向的问题。

## adv 表情曲线控制器绑定工具（297725cd9397）

`animate8/绑定/adv表情曲线控制器绑定工具.mel`，146 行。`gtAdvReplaceConProc`（27–114 行）检查控制器是否带有 `tgNew` 属性。带有时恢复原控制器；不带时清零平移和旋转，按包围盒 X 尺寸创建方盒（0.8 倍）或三圆环球（0.9 倍）曲线，用两个簇和点约束把曲线移到几何中心，冻结后驱动原控制器的 t/r/s，隐藏并锁定原控制器可见性，再交换名称。新入口为 `controller.curve_proxy`，几何中心直接按点的包围盒计算，不再借助簇。该逻辑适用于任何模型或曲面控制器，不依赖 ADV 命名。

## adv 手掌轴向编辑工具（488cecdc7c5c）

`animate8/绑定/adv手掌轴向编辑工具.mel`，302 行。`gtAdvHandOrientProc`（50–299 行）的处理顺序：把控制器子物体移出，记录并删除以控制器为目标的父约束和方向约束（118–146 行），在控制器上方建立 `控制器rotOffsetGrp`，使其朝向末端骨骼（局部）或世界坐标（148–169 行）；位移反向对称时把组的缩放设为 -1（170–178 行）。之后放回子物体，并以保持偏移方式重建约束（180–205 行）。“adv专用”分支（97–117、206–296 行）读取 ADV IK/FK 切换的多目标父约束，建立固定命名的 A/B 组并重连切换权重。

新入口为 `rig.ik_control_orient`，实现通用部分。组的旋转按末端骨骼世界矩阵设置。遇到多目标约束时工具拒绝执行，不迁移 ADV 专用分支，因此该来源记为 partial。替代方法：先用 ADV 自带的重建功能处理 IK/FK 切换，或手动删除切换约束后使用本工具。

## 验证

`validation/batch018-rig-utilities.py` 在 Maya 2025 中通过 60 项检查，报告为 `reports/validation/batch018-rig-utilities.json`。
