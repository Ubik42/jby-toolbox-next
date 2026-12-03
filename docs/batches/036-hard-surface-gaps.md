# 批次 036 硬表面缺口

本批补完批次 032 中仍为部分迁移的六个来源。全部按行为独立实现，只使用 `maya.cmds` 与 `maya.api.OpenMaya`，不使用 PyMEL，不复制原代码，不加载原插件节点。原有函数签名不变，新增关键字参数都有默认值。

新模块：

- `features/hard_surface_cutter_tools.py`：视图画切割体、对齐、面板缝隙、刮削、合并、换基、倒角烘焙。
- `features/hard_surface_connect.py`：NitroPoly 的 45 度角、边延伸、特殊连接、切割缝合、视图压平、拓扑选择。

修改模块：`features/hard_surface.py`（实时硬边倒角、历史节点烘焙、清理自定义属性）、`features/hard_surface_slit.py`（吸附变体、端点三角清理、切环模式）。

## dd4bbd641e74 creasePlus（MEL 版）

原文件 `MST_DATA/scripts/CreasePlus.mel`（1143 行）。`cpNodBaker`（156-202）在选中历史节点之后断开下游、复制中间网格并删除历史，使该节点之前的历史固化。→ `mesh.bake_history_node`：在节点输出处插入一份烘焙网格，再对该网格执行 `delete -ch`，下游节点保留。`cpCleanAttrs`（893-905）删除物体全部用户属性。→ `mesh.clear_custom_attrs`：跳过锁定属性与复合属性的子属性。`cpInstanceBool`（919-962）用实例化切割体做布尔；其行为已由 `mesh.boolean` 的实时模式与 `mesh.boolean_operation` 覆盖，不另设工具。GoZ 相关调用属于外部程序，排除。状态改为完整。

## 1bbb67a540f7 creasePlus_2.8

原文件 `CreasePlusCore.py`（2125 行）与插件 `CreasePlusNodes.py`（507 行）。`HBevelLive`（1059-1194）把原网格作为笼体，经插件节点 `CpHeIds`（Nodes 379-465）实时输出硬边编号给 polyBevel3；`BakeHBL`（856-900）烘焙结果并删除笼体；`cPisbevelCage`（1028）判断笼体。→ `mesh.hard_bevel_live`（create/bake/remove）。Maya 2025 的 polyBevel3 自带 `filterHardEdges`，以 `e[*]` 为输入即可随拓扑和硬边变化实时更新，因此不需要插件节点。结果物体 `<名称>_hbLive` 位于世界层级，offsetParentMatrix 由笼体 worldMatrix 驱动；笼体显示为线框，`hOffset/hDivisions/hMitering` 属性驱动倒角。ShapeShifter 与 GoZ 属于外部程序，排除。状态改为完整。

## d5d5cee45824 speedCut-1.62

原文件 `speedCut-1.62.py`（5054 行）。

- 绘制切割体：`goPressCutter`/`onDragCutter`（4392-4788）在表面按网格画矩形或棱柱，`getFaceAngle`（4790）求表面朝向，网格绘制见 3256-3661。→ 纯函数 `mesh.cutter_draw`（输入点列、形状、边数、旋转、深度、网格细分、法线方向）与视图工具 `mesh.cutter_draw_tool`（draggerContext `ubikCutterDrawCtx`，Shift 拖动旋转棱柱）。坐标系用 `MQuaternion(Y, n)`，网格间距为基础网格包围盒平均边长除以细分数。
- 对齐（2577-2826）→ `mesh.cutter_align`：对齐到最后选择、最新切割体、基础网格网格点，以及等距分布。
- `combineSelCutters`（2827-2876）→ `mesh.cutter_combine`。
- `makeGap`（3678-3715）把切割体挤出成薄壳以切出面板缝。→ `mesh.cutter_gap`：对封闭切割体全部面执行 `polyExtrudeFacet`，厚度属性 `hsPanelGap` 经 multiplyDivide 除以 scaleX；`cap=False` 时先删除端盖面。
- `scrapeCutter`（4313-4369）→ `mesh.cutter_scrape`：生成“切割体减去向内收缩 depth 的自身”的 `<名称>_scrape`，原切割体隐藏。原版保持实时，这里为静态结果。
- `reTarget`（4806-4868）→ `mesh.cutter_retarget`：把切割栈的连接属性迁移到新基础网格。
- 倒角管理器（1109-1776）烘焙布尔、清理拓扑并倒角。→ `mesh.cutter_bevel_bake`：输出 `<基础>_bevelled`，隐藏栈组；原版的锁定面改为关闭倒角的支撑环。
- `checkBaseMeshList`（4904）多基础网格菜单只是 optionMenu 界面，排除。状态改为完整。

## ba98c37ce2d0 speedCut+1.0.2-CN

原文件 `speedCut+1.0.2-CN.py`（3013 行）。批次 032 未迁移的 `makeSelPanel`（1936-2048）按选中面生成面板切割，行为与 1.62 的绘制和 `makeGap` 相同，由 `mesh.cutter_draw` 与 `mesh.cutter_gap` 覆盖。其余函数是 1.62 的子集。状态改为完整。

## c0a69133c98c NitroPoly 2.0

原文件 `NitroPoly 2.0.py`（2041 行）。

- `corner45`（1109）→ `mesh.corner_45`：把选中面倾斜到 45 度。
- `edgeExtend`（1160）→ `mesh.edge_extend`：点模式用 `polyAppendVertex` 补面，边模式用 `polyBridgeEdge`，结果按距离合并。
- `cornerConnect`（1355-1517）、`endConnect`（1637）、`distConnect`（1687）、`vertexToEdge`（1737）、`connectToVertex`（1775）→ `mesh.special_connect`（corner/end/ring/vertex_to_edge/to_vertex）。corner 与 end 重新设计为干净的三四边形拆分（end 用 polyPoke 后删除部分辐射边），布线与原版不同。
- `cutAndStitch`（1519-1635）→ `mesh.cut_and_stitch`：用 polySubdivideEdge 在源边上插点，按顺序与目标顶点配对并可焊接。
- `viewPlanar`（1963）→ `mesh.view_planar`：沿相机或坐标轴压平。
- `uvEdge`（755）、`pointTopoint`（780）、`faceBorderSel`（794）→ `mesh.topology_select`（uv_border/shortest_path/face_rect）。

帮助按钮打开网页（2032）属于界面，排除。状态改为完整。

## 638455e24648 边隙绘制插件（DMC_DrawSlitEdgeCtx）

原文件 `DMC_DrawSlitEdgeCtx.py`（769 行）。`DSlE_C`（66-154）在释放鼠标时读修饰键选择吸附方式；`Split_by_CV`（195-363，吸附规则 283-299）沿笔画求交；`slitEdgeB`（464-610，闭合分支 577-609）开缝并清理端点。→ `mesh.slit_edges` 新增 `snap`（near/ends/vertex/none）、`mode`（slit/loop）、`extend_ends`、`remove_smaller`、`clean_ngons`；`crossing_points` 新增 `ends_snap`、`vertex`、`extend_ends`，笔画起止在网格外时补一条边界入口边。执行顺序为切分、删除较小部分、清理多边形端点三角、开缝。视图工具 `mesh.slit_draw_tool` 的修饰键：Ctrl+Shift 吸附顶点，Ctrl 不吸附，Shift 切环。状态改为完整。

## 限制

- `mesh.cutter_scrape` 为静态结果。
- `mesh.cutter_gap` 的厚度只按 scaleX 换算，非等比缩放时有偏差。
- `mesh.special_connect` 的 corner/end 布线与原版不同。
- `mesh.cutter_draw_tool` 与 `mesh.slit_draw_tool` 的视图交互未在 GUI Maya 中测试，批处理模式下调用会抛出 RuntimeError。
