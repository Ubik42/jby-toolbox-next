# 批次 032 硬表面建模

本批重新打开此前判为“大型第三方套件、不在范围内”的六个来源，按“通用 Maya 场景操作应实现”的规则，提取其中的倒角、折痕、细分、镜像、布尔切割栈、边环整形和切缝功能。全部按行为独立实现，只使用 `maya.cmds` 与 `maya.api.OpenMaya`，不使用 PyMEL，不加载原插件节点。

模块：

- `features/hard_surface.py`：倒角、折痕、细分、实时镜像、布尔运算切换、硬边 UV、曲线工具、曲线切片。
- `features/hard_surface_cutters.py`：speedCut 式切割栈。
- `features/hard_surface_loops.py`：NitroPoly 的边环整形、倒角剖面、智能连接与删除、合并分离、枢轴。
- `features/hard_surface_slit.py`：切缝纯函数与视图工具。

## dd4bbd641e74 creasePlus（MEL 版）

原文件：`MSTools/建模/creasePlus.mel` 只有一行 `source "creasePlus.mel"`，实际实现为 `MST_DATA/scripts/CreasePlus.mel`（1143 行）与 `CreasePlus_Extension1.mel`（451 行）。作者 Baidhir Hidair，文件头写明不得修改、不得分发，因此不复制代码。

- `cpHbevel`（415-526）：物体取全部硬边（`polySelectConstraint -t 0x8000 -sm 1`），边选择取反向后的硬边，`polyBevel3 -af 1 -oaf 0 -c 1 -sg 1 -sn 1 -sa 180 -o 0`，在物体上新建 `hOffset/hDivisions/hMitering` 并连到倒角节点。→ `mesh.hard_bevel`。原版先删除物体上全部自定义属性，这里只替换这三个属性。
- `spPhysicalCrease`（Extension1 372-448）：同上但 `-c 0`。→ `mesh.hard_bevel` 关闭“倒角”。
- `cpTransferBevel`（857-891）→ `mesh.hard_bevel_copy`。
- `spCreasePreset`（196-272，折痕 2.0/3.3/4.0）、`spNoCrease`（78-106）、`spLevel` 3/4（310-363）、`spSmartLvl`（28-51，smoothLevel = ceil(最大折痕)+1）→ `mesh.crease_edges`。预设 3.3 改为与 2.8 版一致的 3.0；“提高/降低”对未设置折痕的边从 0 起算。
- `spSmoothOs`（109-148）、`smoothSg`（150-194，硬边折痕 5，两次 polySmooth，属性 baseDiv/smoothDiv）→ `mesh.subd_smooth`。属性改名为 `hsBaseDivisions/hsSmoothDivisions`，避免与形状节点的 smoothLevel 混淆。
- `cpMirror`（528-596）：`polyMirrorFace` 加合并，属性 mirrorSide/mPosition/mAxis → `mesh.live_mirror`。
- `cpDisplayBool`/`cpKeepBool`（305-413）的 BoolOp 属性切换 → `mesh.boolean_operation`；布尔创建本身已由 `mesh.boolean`（保留切割体）覆盖，`cpPanelBool`（598-624）由 `mesh.boolean_split` 覆盖。
- `cpMeshSlicer`（626-682）：曲线按摄像机主方向挤出后做面板布尔 → `mesh.curve_slice`，挤出轴改为参数，切分复用 `mesh.boolean_split`。
- `cpmakeUV`（782-825）：平面投影、沿硬边 `polyMapCut`、`u3dUnfold -ite 10 -p 1 -bi 1 -tf 1 -ms 1024 -rs 0` → `mesh.hard_edge_uv`。投影改为最佳平面，以便无视图运行。
- `cpCurveCham`（827-855）、`cpAttachCurve`（964-974）、`cpCurveBool`（976-983）、`cpCloseCurve`（985-1010）、`cpCurveMultiply`（1012-1027）→ `curve.corner_bevel` 与 `curve.hard_surface_edit`。`cutCurvePreset` 在 Python 中不可用，交点切断改为 `curveIntersect` + `detachCurve`。
- `cpTglBox`/`cpTglBoolv`（684-713）→ `mesh.cutter_display`。
- 合并到已有工具：`cpHedgeSel`（715-725）→ `mesh.select_edges`；`cpQsmooth`（761-776，软边 30°）→ `mesh.normal_state`；`cpHardDisplay`（778-780）→ `mesh.edge_display`。
- 未迁移：`cpNodBaker`（156-202）、`cpInstanceBool`（919-962）、`cpCleanAttrs`、`cpAttrSwitch` 的拖动上下文循环（205-303）；`cpGoz`/`cpShapeShifter` 调用外部 GoZ 和 ShapeShifter。

## 1bbb67a540f7 creasePlus_2.8

启动脚本 `MSTools/建模/creasePlus_2.8.py`（7 行）调用 `CreasePlusMain.start()` 并加载 `CreasePlusNodes.py` 插件。实际实现：`MST_DATA/scripts/CreasePlus/CreasePlusCore.py`（2125 行）、`CreasePlusBase.py`（492 行）、`CreasePlusNodes.py`（507 行）。附 EULA，不复制代码。

- 与 MEL 版对应的函数（`creasePlusHBevel` 904-988、`cPdoPolyBevel` 248-282、`creasePlusMirror` 446-475、`creasePlusCreasePreset` 1964-2043、`creasePlusSmoothGroupsSubD` 1803-1831、`creasePlusSubDpreset` 1833-1852、`creasePlusMakeUv` 1700-1741、`creasePlusCurveSlice` 1552-1688、`creasePlusTransferHBevel` 2095-2118）迁移到相同工具。
- `creasePlusCurveDoubleCvs`（1285-1320）→ `curve.hard_surface_edit` 的“控制点加倍”。
- 插件节点 `CpCurveBevel`（Nodes 78-268，二次贝塞尔圆角）与 `CpCurveToPoly`（270-377）改为一次性改写曲线与一次性生成多边形面：`curve.corner_bevel`、`curve.hard_surface_edit` 的“转为多边形面”。
- `creasePlusToggleEdgeSmooth`（210-246）合并到 `mesh.normal_state` 的软边/硬边。
- 未迁移：`creasePlusHBevelLive`（1059-1194）依赖插件节点 `CpHeIds`（Nodes 379-465）实时输出硬边编号，原生节点无法替代；`creasePlusBakeHBL` 随之不迁移。`creasePlusCurveRebuild`（1363-1427）原实现只生成定位器，未完成。

## d5d5cee45824 speedCut-1.62

原文件：`MSTools/建模/speedCut-1.62.py`，5054 行，作者 Joe Wu（im3djoe.com），无许可声明，PyMEL 仅用于界面。

- `setCutterBaseMesh`（4960-5052）隐藏基础模型，串联三个 polyCBoolOp（减去 → 合并 → 后切），每个节点挂一个 0.0001 的占位方块。mayapy 实测 polyCBoolOp 只有一个输入时输出为空，且链中任一节点为空，后续全空；占位方块位于模型内部时会在差集中留下微小空腔。本工程改为：布尔节点只在有切割体时存在，`_rewire` 按顺序重新串联；没有切割体时用 `transformGeometry` 把基础模型以世界空间直通给结果。后续节点的 `inputMat[0]` 连接到恒等 `fourByFourMatrix`，因为直接 setAttr 的多重元素在撤销时会被删除，导致结果变空（验证中发现）。→ `mesh.cutter_stack`。
- `fixBoolNodeConnection`（1922-1982）把切割体的 outMesh 与 worldMatrix[实例号] 接到对应布尔节点；`cutterType`（1888-1920）改方式与颜色 → `mesh.cutter_add`，另加“断开”。
- `hideAllCutter`/`showAllCutter`/`hideUnSelectedCutters`（3717-3790）→ `mesh.cutter_display`。
- `instLinearAdd`（505-593）、`instRadAdd`（688-800）→ `mesh.cutter_array`。原版用表达式和 ArrayGrp 保持可调，这里生成静态副本（可选实例），副本按相同方式接入布尔。环形阵列用矩阵绕基础模型中心旋转（mayapy 中 `cmds.rotate -r -ws -p` 没有把副本移到预期位置）。
- `cutterMirrorOver`（3828-3857）→ `mesh.cutter_mirror`；`cutterMirror`（3859-3975）对跨中线切割体做对称，改用 `mesh.live_mirror`。
- `bakeCutter`（2944-3102）、`freeResultMesh`（3239-3254）→ `mesh.cutter_bake`。结果通过逆世界矩阵写回基础模型形状；`restoreCutter`（3137-3219）由撤销代替。
- `QBoxBevel`（4185-4282）→ `mesh.hard_bevel`；`QBoxSmooth`（4141-4183）→ `mesh.subd_smooth`；`boolSymmetry`（2359-2515）→ `mesh.live_mirror`（cutMesh、合并、再次执行移除）。
- 未迁移：视图拖动绘制切割盒与吸附网格（`goPressCutter` 4392-4508、`onDragCutter` 4515-4707、`makeDrawBlock` 3260-3343、`snapGridCamera` 3559-3661）、对齐工具（2577-2826）、`makeGap`（3691-3715）、`scrapeCutter`（4313-4369）、倒角管理器预览（1109-1776）、`combineSelCutters`、多基础模型菜单与 `reTarget`。

## ba98c37ce2d0 speedCut+1.0.2-CN

原文件：`MSTools/建模/speedCut+1.0.2-CN.py`，3013 行，同一作者的 1.0.2 版汉化。函数列表（`setCutterBaseMesh` 2746、`fixBoolNodeConnection` 1457、`instAdd` 1514、`instRadAdd` 1201、`bakeCutter` 929、`cutterMirror` 2267、`QBoxBevel` 2488 等）是 1.62 的子集，迁移到同一组工具。`makeSelPanel`（2019-2048）面板切割与视图绘制未迁移。

## c0a69133c98c NitroPoly 2.0

原文件：`MSTools/建模/NitroPoly 2.0.py`，2041 行，作者 Srivignesh，无许可声明。此前记录的“调用外部程序”只有帮助按钮 `os.startfile` 打开网页（2032 行）。

- `spaceloop`（1801-1857）、`straightloop`（1859-1884）、`circle`（1886-1928）、`geoPoly`（1930-1961）、`makePlanar`（1994-2018）、`centerloop`（2020-2023）、`relaxLoop`（2025-2029）→ `mesh.edge_loop_shape`。排成圆改为最佳拟合平面上的等角排列（原版只做径向归一再均匀间距）。
- `bevelModifier`（1250-1336）：两端固定，首尾段延长线交点为拐角，按 1±diff 插值 → `mesh.bevel_profile`。原版用三平面求交，这里取两直线最近点中点。
- `UniConnector`（952-1027）、`softEdgeConnect`（1338-1353）、`flowConnect`（1721-1735）→ `mesh.smart_connect`；`UniRemover`（1029-1069）→ `mesh.smart_remove`。交互工具分支（多切工具、目标焊接）不迁移。
- `CombineClean`（884-910）、`detatchClean`（912-950）→ `mesh.combine_detach`。合并前先把第一个模型移到世界层级，避免 polyUnite 删除空父组。
- `basepivot`、`worldPivot`、`UnFreezeTranslate`、`moveToOrigin`（1071-1107）→ `mesh.quick_pivot`。
- 合并：`dotLoop/dotRing`（698-744）→ `mesh.select_every_nth_edge`；`hardEdge`（746-753）→ `mesh.select_edges`；grow/shrink 与组件模式为 Maya 自带命令。
- 未迁移：`corner45`、`edgeExtend`、`cutAndStitch`、`endConnect`、`cornerConnect`、`distConnect`、`vertexToEdge`、`connectToVertex`、`viewPlanar`、UV 边与面边界选择。

## 638455e24648 边隙绘制插件（DMC_DrawSlitEdgeCtx）

启动脚本 `MSTools/建模/边隙绘制插件.py`（2 行），实现为 `MST_DATA/scripts/DMC_DrawSlitEdgeCtx.py`（769 行，日文注释，无许可声明）。

- `DrawSlitEdgeCtx`（15-19）建立 draggerContext；`DSlE_B`（52-64）按拖动添加曲线点；`DSlE_C`（66-149）从摄像机把曲线投到模型；`Split_by_CV`（195-363）沿曲线记录最近面变化处，求最近边与比例，`polySplit -ip`；`slitEdgeB`（464-610）`polySplitEdge` 后用软选择把两侧推开。
- 拆成两个入口：`mesh.slit_edges` 接受世界坐标笔画，按密集采样求最近面，相邻两面共用的边即为经过的边，比例在 2% 内吸附端点，`polySplit` 后可选拆开并让边界顶点朝所属面中心移动半个缝宽；`mesh.slit_draw_tool` 只负责在视图中用射线命中采点，松开时调用前者，每一笔一次撤销，mayapy 中拒绝启动。
- 未迁移：修饰键吸附与加环边变体、曲线端点外推、闭合切缝删除较小一侧及端部三角面重排（577-609）。
