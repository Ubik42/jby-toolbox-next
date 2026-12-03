# 023 建模选择、UV 与命名扩展

新增模块：`features/uv_tools.py`、`features/mesh_tools.py`、`features/rename_tools.py`。验证：`validation/batch023-modeling-selection-uv.py`（Maya 2025 mayapy，PASSED 46）。

下文路径相对于 `MST5_2022_07_29_11_03_06/resource/tools/`。

## UV 传递 → `uv.transfer`

**855ad1db67d3 不同拓扑传递UV工具**：`MSTools/建模/不同拓扑传递UV工具.mel`，30 行。L5-11 对前两个选择执行 `transferAttributes -transferUVs 2 -sampleSpace 1 -searchMethod 3` 与 `transferShadingSets`，用于重拓扑后的模型。迁移为“世界空间/物体空间”采样与“同时传递材质”选项。

**620bbc8e012c 多边形uv传递工具**（老船 Animate8）：`animate8/建模/多边形uv传递工具.mel`，380 行。L48-96 载入 UV 来源；L98-184 按顶点数对应目标（L130-138）；L186-280 按 vtx[0] 世界位置最近对应（L222-232）；L291-378 一对 N，顶点数不同则跳过。三种方式都使用 `sampleSpace 5`（拓扑），目标有 tweak（蒙皮）时把 UV 写入第二个形状即原始形状，再删历史（L143-160）。迁移：载入框改为 `sources` 参数，对应方式为 `single`/`vertex_count`/`nearest`；有变形器时按历史找到上游中间形状写入，不依赖形状顺序；“层级方式·所有子层级”对应 `hierarchy`。原 L156 等处 `-searchMethod 3-flipUVs` 的拼写错误不复现。

**cf9b0ad9819e 批量传递UV**：`MSTools/建模/批量传递UV.mel`，44 行。L13-24 以最后选择的物体为来源，`polyTransfer -uv 1` 传给其他物体。迁移为默认行为（`sources` 留空时最后选择为来源），改用等价的拓扑采样 `transferAttributes`，拓扑不同的目标跳过并列出。

## UV 检查 → `uv.select_problem_faces`

**737e02da53c2 KaiJun_Fan_UV检查工具**：`MSTools/建模/KaiJun_Fan_UV检查工具.py`，35 行，调用 `MSTools/MST_DATA/scripts/check_core`（KaiJun Fan，无许可声明）。`check_uv_overlapping.py`（167 行）L101-163 对每对包围盒相交的面检查 UV 边是否严格相交；`check_functions.py`（429 行）L327-367 用 `int()` 判断面的 UV 是否跨象限。独立实现：网格分桶减少面对比较；重叠检查补充面中心在另一面内的情况（原算法遗漏完全叠放或包含的面，且 L61 把包围盒相同的面判为不相交）；跨象限改用 `floor` 加容差，负 UV 和落在整数边界上的面判断正确。

## 棋盘格材质 → `uv.checker_material`

**f21fb877078c EL_CheckerPattern**：启动脚本 3 行，实现 `MSTools/MST_DATA/scripts/EL_CheckerPattern.py`，270 行（Erik Lehmann 2019，JBY 修改，无许可文本）。L117-152 创建 surfaceShader + file + place2dTexture + SG，L154-164 指定、取消、删除，L166-188 1K–32K 设置 repeatUV 为 1–32，L98-105 切换 `allUVs` 目录中的 PNG。迁移：节点名改为 `ubikUvChecker_*`；默认使用 Maya 程序 `checker` 纹理，填写贴图路径时改用 file 节点；四种操作合为 `action`。原包 PNG 不随工程发布；关于窗口和网页按钮不迁移。

## 组件选择 → `mesh.select_components`

**9fda350e9d32 找三角面大法**：`MSTools/建模/找三角面大法.mel`，41 行。L4-22 逐面转换为顶点，少于 4 个顶点的面为三角面。

**9609b05704e9 找边缘线大法**：`MSTools/建模/找边缘线大法.mel`，36 行。L6-8 `polySelectConstraint -mode 3 -type 0x8000 -where 1` 选择边界边。

**3cfb88fd3c94 选择坏的模型**：启动脚本 5 行，实现 `MSTools/MST_DATA/scripts/SelectBadGeo.py`，217 行（MIT License，Copyright (c) 2017 Erik Lehmann）。L82-191 用 `polySelectConstraint` 选三角面、四边面、多边面、凹面、带洞面，L156-173 `polyInfo -lf` 选 Lamina，L195-212 `polyCleanupArgList` 选非流形。

三者合并为一个入口的 `kind` 选项，用 OpenMaya 的 `MItMeshPolygon`/`MItMeshEdge` 判断，不改动 Maya 全局的选择约束状态；Lamina 按面顶点集合相同判断；非流形边为连接面数大于 2 的边，非流形顶点使用 `polyInfo -nmv`。支持选择组时处理其下所有模型。

## 间隔选边 → `mesh.select_every_nth_edge`

**b6c6c38bef93 隔行选线大法**：`MSTools/建模/隔行选线大法.mel`，50 行。L13-33 由一条边取环形边（`pickWalk -type edgering`），隔一条保留，再 `SelectContiguousEdges` 扩展为循环边。迁移为 `ring_loops` 方式，间隔可调。

**0ee91be70fe9 EL_NthEdge**：启动脚本 2 行，实现 `MSTools/MST_DATA/scripts/EL_NthEdge.py`，175 行（Erik Lehmann 2019）。L85-95 调用 Maya 自带 `polySelectEdgesEveryN` 选循环、环形或边界方向每 N 条边。迁移为 `loop`/`ring`/`border` 方式，直接使用 `polySelect -everyN`。两来源合并为同一入口。

## 反向平滑 → `mesh.unsmooth`

**58a0e72ec07b 反向smooth模型**：`MSTools/建模/反向smooth模型.py`，54 行。L8-27 从 `vtx[顶点数]`（越界编号）出发取相连边，反复 `SelectEdgeLoopSp` + `polySelect -er -en 2` 扩展，最后 `polyDelEdge -cv`。独立实现：一次细分后的全四边面网格中，顶点可分为原始点、边点、面中心点；边图二着色分出边点，再按四边面对角关系分出原始点与面中心点（Maya 平滑后原始点编号在前，按 vtx[0] 判断，可用 `flip` 交换），删除连到面中心点的边并清理二价顶点。执行后校验顶点数等于原始点数，不符时报错并整体撤销。非四边面或非连续网格在写入前拒绝。

## 圆弧排列 → `mesh.arc_edge_loop`

**8dd03fcf3020 arcEdgeLoop**：`MSTools/建模/arcEdgeLoop.py`，187 行（Joe Wu，im3djoe.com，2020，无许可声明）。L129-186 把所选边排成有序顶点链；L47-104 用 `makeThreePointCircularArc` 经过首、中、尾三点建圆弧，按均匀或原边长比例把中间顶点移到圆弧上；L105-127 再建贝塞尔曲线和 wire 变形器供交互调整，`arcDone` 删除历史。迁移圆弧排列：直接计算外接圆，不建临时曲线，也不复现 L57 对中间边的 0.01 偏移；三点共线时排成直线。贝塞尔 + wire 交互阶段未迁移（partial）。

## 曲线生成管道 → `mesh.curve_to_tube`

**50810041d9d0 线生成poly大法**：`MSTools/建模/线生成poly大法.mel`，66 行。L7 选中边时 `polyToCurve -form 2 -degree 1`；L10-23 建半径 0.1 的圆截面，`extrude -et 2 -ucp 1 -fpt 1` 成管，`nurbsToPoly` 转多边形；L29-44 在 nurbsTessellate 节点上加 radius/angle 属性驱动截面缩放和 Y 旋转。迁移：半径和段数作为参数；`tubeRadius`、`profileAngle` 放在生成的模型上；细分沿用原参数，但 U/V 改为每个曲面段一条等参线（原 L22 的整面 U5/V2 在折角处过粗）。

## 贴图自动刷新 → `mesh.texture_thumbnail_update`

**785c6f803ecd 贴图自动刷新开关**：`MSTools/建模/贴图自动刷新开关.mel`，16 行。L1-13 切换 `renderThumbnailUpdate`。迁移为切换/开启/关闭三种操作。

## 命名

**d9105e1fb3ed 重命名工具**：`MSTools/建模/重命名工具.mel`，708 行，即 reName It 2.1.0（Brian Escribano，Highend3d 2007）。
- L361-488 `rNameIt`：前段 + 变量（[a-z]/[A-Z]/[0-9]/无）+ 后段，可替换、加前缀或加后缀；L396-404 自动补零；L459-463 超过 25 个节点时使用两位字母。→ `name.compose`。
- L605-618 Swap：两个选择中，把第一个名称做一次替换后命名第二个。→ `name.from_reference`。
- L546-604 查找替换（层级/所选/全部）与已有 `name.rename` 的 replace 方式相同，合并。
- L225-252 属性改名 → `name.attribute_rename`（`renameAttr`）。
- L155-216 属性上下移动：原方法逐个 `renameAttr` 改名，在 Maya 2025 中实测不改变顺序；功能合并到 022 批已有的 `attribute.move_user`。

**dc98c4e4be85 EL_CompactRenamer**：启动脚本 2 行，实现 `MSTools/MST_DATA/scripts/EL_CompactRenamer.py`，272 行（Erik Lehmann 2019）。L94-128 名称加 1–3 位编号（只有一个节点时不加编号），L86-92 改名后用 `reorder -front` 排序；L130-175 前缀、后缀；L177-191 查找替换。Name/All 模式合并到 `name.compose`（`single_plain`、`reorder` 选项）；前缀、后缀、查找替换合并到 `name.rename`。

`name.compose` 与 `name.from_reference` 复用 `features.rename` 的 `RenamePlan`/`apply_rename`，按 UUID 改名并检查名称冲突。

**caa5273d12d7 去除重复的物体名**：`MSTools/建模/去除重复的物体名.mel`，256 行（zj_v14）。L95-207 对短名称不唯一的节点按层级由深到浅改名，形状命名为父级名 + Shape + 编号，其他节点去掉末尾数字后加编号，引用/锁定节点列为失败。与 022 批已注册的 `name.fix_duplicates`（来源 4893cc7c8ba2）逻辑相同，状态为 decided，合并到该工具。

## 范围决定

**631db94e269e UV工具集**：`AriTools/建模/UV工具集.mel`，475 行，实际是 AriScriptLauncher（Ari，cgjishu.net）。L226-247 列出 `AriTools/MST_DATA/scripts/Ari*.mel`，L205-225 添加工具架按钮，L248-258 调用 `explorer.exe` 打开目录，L272-280 用 `launch -web`/`os.startfile` 打开帮助网页，L360-366 source 脚本。启动器本身没有 UV 逻辑，外部程序和网页部分不迁移（decided）。目录中的 25 个 Ari 脚本（约 15000 行，UV 相关有 AriUVRatio 580 行、AriUVGridding 792 行、AriUVFit 987 行、AriUVScaleChecker 1013 行、AriUVPixelScale 274 行、AriUVReversSelector 252 行、AriUVAdsorption/Move 约 270 行、AriUVExtract 36 行）未在来源清单中单列，需要另建批次迁移。
