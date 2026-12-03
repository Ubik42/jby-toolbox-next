# 027 建模缺口补齐

本批把 4 个 partial 来源补到 full。原包路径均相对于 `jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/MSTools/`。

## fabb0cfd94c1 KTools v1.00

- 原文件：`建模/KTools_v1.00.mel`，1129 行。作者 Klaudio Ladavac，文件头声明不得分享或修改，本工程只按功能独立实现。
- 关键行：
  - BoolSet 选择集：saveSL L771-798，ToEdges/ToInnerHE/ToPerimeter/ToFaces L800-835，DELSets L837-842。
  - 持续选择约束：HEmarquee/resetHE L306-309，DEmarquee 与 1–10° 角度 L340-354。
  - 软硬边显示：StandardEdgesD/HardSoftD L1031-1045。
  - 命名打组：MakeGroup L738-754。
  - 实例转物体：InstanceToObj1/2 L716-764。
- 迁移（`features/mesh_modeling.py`）：
  - `mesh.bool_sets`：保存时为每个模型的全部面建 `BoolSet_<名>` 集，并加 `ubikBoolSet` 标记属性。转换方式有包含边、内部硬边、边界边和完全包含的面。经验证，`polyCBoolOp` 后面集合成员关系保留在结果模型上。原工具把物体改名为 polyObjSel#/polyObj_Main，本实现不改名。
  - `mesh.edge_constraint`：使用 `polySelectConstraint -m 2`，`hard` 对应 `-sm 1`，`flat` 对应 `-a on -ab 0 N`，`off` 关闭约束。它是工具状态，没有撤销记录。
  - `mesh.edge_display`：设置 mesh 的 `displayEdges`（0 标准，1 软/硬），可以撤销；同时用 `polyOptions -np` 设置新模型的默认值。
  - `mesh.group_named`：打组、命名、枢轴居中。原工具中全场景的 `deleteEmptyGroups` 不执行。
  - `mesh.instance_to_object`：复制形状节点并替换实例路径，可选冻结旋转和缩放（原 L723）。
- 差异：HE_edit 窗口（L847-1029，先 `polySoftEdge 40` 再用滑条调角度）由 Maya 自带的 Soften/Harden Edge 和已有的 `mesh.select_edges` 代替。

## 16499c10ea6d Place_tool V2.1

- 原文件：`建模/Place_tool.py`，467 行。作者我東，无许可声明。
- 关键行：crea_run L197-228 建立 draggerContext；selSpot_2d_click/drag L310-356 计算屏幕射线和软选择半径内的多点；run_cultivate L230-293 做射线求交与复制；crea_undulate/rotate/scale L295-308；outPrint/getY_vector L364-428 做法线对齐和相对旋转。
- 迁移（新模块 `features/place_brush.py`，工具 `layout.place_brush`）：
  - 纯函数 `placement()` 由命中点和法线计算位置、旋转和缩放。
  - `place_rays()` 对射线求交并放置副本。
  - 入口 `place_brush()` 检查输入后建立 `ubikPlaceBrushCtx` 并激活。press 时打开撤销块，release 时关闭，所以一次按下到松开为一步撤销。地面可以是逗号分隔的多个模型。在 batch 模式下，入口在建立上下文之前抛出 RuntimeError。
- 差异：
  - 法线使用命中面的法线，原工具使用面顶点法线的平均值。
  - 缩放为相对原物体的倍数，原工具使用绝对 `scale`。
  - 副本放入 `placeBrush_grp` 组。
  - 原窗口里软选择开关的同步回调不迁移，直接读取 Maya 软选择状态。

## 8dd03fcf3020 arcEdgeLoop

- 原文件：`建模/arcEdgeLoop.py`，187 行。作者 Joe Wu，无许可声明。
- 关键行：arcEdgeLoop L47-104 圆弧排列（已在 batch 023 迁移），L105-127 贝塞尔曲线与 wire 变形器，arcDone L39-45。
- 迁移（`features/mesh_tools.py`）：
  - 把原 `arc_edge_loop` 拆成 `_arc_chain` 和 `_arc_move`。行为和签名不变。
  - 新增 `mesh.arc_edge_wire`，流程如下：
    1. 可选执行圆弧排列。
    2. 用 polyToCurve 生成曲线，统一曲线方向。
    3. rebuildCurve，跨度数为控制点数减 1。
    4. nurbsCurveToBezier，删除历史。
    5. 建立 wire：crossingEffect 0，localInfluence 0，dropoffDistance 取 DropOff 值。
    6. 选中中间锚点。
  - 曲线与 wire 节点带 `ubikArcWire` 标记。
  - 新增 `mesh.arc_edge_wire_finish`：按所选曲线或模型找到标记的 wire，删除模型历史，再删除控制曲线和 baseWire。
- 差异：原 DropOff 滑条通过 connectControl 实时联动，这里改为创建时的参数，之后在 wire 节点上修改。原工具固定命名 `arcCurve`，这里用 `<模型>_arcCurve`。

## 78d41345607b 从模型上提取曲线（Curves from tubes v1.0）

- 原文件：`特效/从模型上提取曲线.py`，853 行。作者 Anton Jukov，无许可声明。
- 关键行：maps L58；圆环 L346-362（在顶点 0 的两条环线中取较短的一条切开）；三价点封口 L370-426（从 star3 顶点沿环线找到另一个 star3 的路径，取最短的作为封口轮廓，切开后丢弃封口部分）；toEdgeLoop L604-633。
- 迁移（`features/curve_extract.py`，入口 `curves_from_tubes` 不变）：
  - 新增 `_walk_loop`：纯拓扑的环线行走。
  - 新增 `_cut_torus`：只在全四边面、无边界、无三价点和极点时判定为圆环。沿较短的环线切开，把一侧面上的环线顶点复制成新编号，拓扑即变为开口管。生成的曲线首尾重合，与原工具相同。
  - 新增 `_remove_quad_caps`：每个三价点保留两条最短的路径，两端都选中的路径作为封口轮廓边。以轮廓边为界划分面块；只接触一个轮廓、无边界边、无极点的面块判定为封口，删除后再执行原有的环到环行走。
- 差异：
  - 原工具对每个三价点只取全局最短的 len(star3) 条路径，本实现为每个顶点取两条，结果更稳定。
  - 管身比封口边还短时，两种方法都会误判。
  - 原工具用 polySplitEdge/polySeparate 修改模型副本，本实现只在拓扑数据上计算，不产生临时物体。
