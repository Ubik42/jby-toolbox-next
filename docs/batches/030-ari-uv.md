# 030 Ari UV 工具集

本批重新处理来源 `631db94e269e`（UV工具集）。该来源原先标为 decided，理由是“只有启动器”。按工程规则，通用的 UV 与建模场景操作应当实现，所以本批读取启动器调用的全部 Ari 脚本，独立实现其中有价值的操作，状态改为 partial。

原包路径相对于 `jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/AriTools/`。脚本为 Shift-JIS（cp932）编码，启动器为 GBK 编码。

## 作者与许可

全部 25 个脚本的文件头只有 `Author : Ari` 和网址 `cgjishu.net`（部分带帮助页链接），没有许可声明。因此本批全部独立实现，未复制代码。SOURCES 文字保留作者与网址。

## 启动器

- `建模/UV工具集.mel`，475 行。实为 AriScriptLauncher：扫描 `MST_DATA/scripts` 下的 Ari*.mel，生成图标按钮，按钮执行 `source` 脚本（L360-366），右键打开帮助网页（L220、L272-280），并可用 `explorer.exe` 打开目录（L248-257）。不迁移，属于启动器与外部程序调用。

## 脚本清单与处理

按 UV/建模价值从高到低排列。行数为文件总行数，proc 为过程数。

| 脚本 | 行数 | proc | 价值 | 处理 |
|---|---|---|---|---|
| AriUVRatio.mel | 580 | 17 | 高 | `uv.ratio` |
| AriUVGridding.mel | 792 | 20 | 高 | `uv.gridding` |
| AriUVScaleChecker.mel | 1013 | 19 | 高 | `uv.edge_texel_density`（部分） |
| AriUVFit.mel | 987 | 21 | 高 | `uv.fit`、`uv.shell_transform`（部分） |
| AriUVAdsorptionMove.mel | 161 | 2 | 高 | `uv.snap_sew`（shell 方式） |
| AriUVAdsorption.mel | 105 | 1 | 中 | `uv.snap_sew`（uvs 方式） |
| AriUVPixelScale.mel | 274 | 8 | 中 | `uv.pixel_scale` |
| AriUVReversSelector.mel | 252 | 5 | 中 | `uv.select_flipped` |
| AriMirror.mel | 1163 | 21 | 中 | 跨中心面部分 → `mesh.center_crossing`；其余由已有工具覆盖 |
| AriPolygonCounter.mel | 1765 | 24 | 中 | 折痕边、平面硬边 → `mesh.select_special_edges`；其余由已有工具覆盖 |
| AriSelectEdgeRing.mel | 87 | 1 | 中 | `mesh.grow_edge_ring` |
| AriSelectMaterialAndObject.mel | 143 | 5 | 中 | `material.select_linked` |
| AriSymmetryChecker.mel | 1042 | 19 | 中 | 由已有工具覆盖，不迁移 |
| AriUVExtract.mel | 36 | 1 | 低 | 与 Maya“创建壳”相同，不迁移 |
| AriRenamer.mel | 2345 | 63 | 低（与本组无关） | `name.rename` 已覆盖 |
| AriWindowPositionReset.mel | 159 | 5 | 界面 | `workbench.recover_windows` 已覆盖 |
| AriCompactToolSettings.mel | 1359 | 34 | 界面 | 不迁移 |
| AriSceneOpener.mel | 2401 | 90 | 界面 | 不迁移 |
| AriWindowAllClose.mel | 73 | 2 | 界面 | 不迁移 |
| AriUVRatioOptions / AriUVGriddingOptions / AriUVAdsorptionOptions / AriUVAdsorptionMoveOptions / AriSelectEdgeRingOptions / AriSelectMaterialAndObjectOptions.mel | 65 / 90 / 104 / 103 / 87 / 69 | 2–4 | 界面 | optionVar 窗口，改为表单参数 |

合计 25 个脚本，15255 行。

## 实现模块

- `features/ari_uv.py`：8 个 UV 入口。公共部分 `_UvMesh` 用 OpenMaya 一次读取当前 UV 集的面-顶点 UV、UV 邻接、UV 壳和顶点位置；写入使用绝对坐标的 `polyEditUV`（同一模型的连续调用复用一个 polyTweakUV 节点，可以撤销）。
- `features/ari_modeling.py`：4 个建模/选择入口。
- 复用 `features/uv_tools.py` 的 `UvResult`、`_shape`、`_check_writable`、`_ranges`、`_mesh_transforms`。

## AriUVRatio → `uv.ratio`

- 关键行：L112-180 AriUVRatioMove 保持整条线的 UV 总长，每段 UV 长度 = UV 总长 × 该段模型边长 ÷ 模型总长，按顺序从起点累加；L127-134 拉直模式把起点到终点的方向吸附到 ±U/±V（L23-33）；L182-337 多选 UV 或边时排序成链；L338-427 沿 UV 循环行走（顶点周围 4 个 UV 且 4 个面，或边界上 3 个 UV）；L429-470 两个 UV 时取它们之间最短的循环段；L492-558 单个 UV 时处理通过它的两条循环，两条吸附到同一轴向时第二条改为垂直轴，最后按模型长度比例分配两条循环的 UV 总长。
- 差异：多选时以编号较小的端点为固定点（原工具取选择顺序中的第一个端点）。所选 UV 有分叉或闭合环时报错，原工具会得到不确定的结果。

## AriUVGridding → `uv.gridding`

- 关键行：L446-530 对四个角中三个已成直角的四边面补全第四个角；L531-577 多选 UV 时整体旋转 5 度后反复补全；L579-723 单个 UV 时先拉直十字循环，再向外逐圈补全，矩形模式（L713-718）最后恢复原包围框。
- 迁移：改为整壳网格化。从一个面出发，沿共享 UV 边给每个 UV 分配整数网格坐标；列（行）间距可取平均模型边长、平均当前 UV 间距或均匀值；在 8 种朝向中选与原布局相关性最大的一种；尺寸可保持网格边的 UV 总长（纹素密度不变），或填满原包围框（对应原矩形模式）。
- 差异：原工具的逐面补全只能处理已部分对齐的壳，本实现一次处理整个规则网格壳。含非四边面、极点或首尾相接的壳会被跳过并说明原因。原工具只移动所选 UV 的模式不保留。

## AriUVFit → `uv.fit`、`uv.shell_transform`

- 关键行：L50-97 AriUVFit_Fit 以目标壳包围框最小角为轴心缩放，再把最小角移到参考最小角；只适配 U 或 V 时另一轴不缩放不移动，等比选项让另一轴使用相同比例；L409-473 记录参考壳包围框；L264-342 FitGo（mode -1 时每个壳随机选一个参考）；L602-671 Rotate：±90 度旋转并按宽高比缩放保持原包围框，U/V 翻转，随机 90/180 度旋转与随机翻转。
- 迁移：参考范围由窗口列表改为“参考 UV”组件参数或数值范围；多个参考可以轮流或随机分配，随机种子为 0 时每次不同。
- 未迁移：参考列表窗口、贴图预览（L98-153）、SavePlane 导出参考平面（L673-708）、按固定距离移动（L580-600，Maya UV 工具包已有）。

## AriUVPixelScale → `uv.pixel_scale`

- 关键行：L69-158。每个壳按包围框计算；轴心在中间时变化量为 2 × 像素数（L128-133），新尺寸 = 原尺寸 ± 像素数 ÷ 贴图尺寸；Border Shell 模式只缩放壳边界 UV（L145-150）。
- 迁移：九宫格轴心拆为 U 轴心和 V 轴心两个选项。缩小到尺寸不为正时跳过该壳并说明。

## AriUVReversSelector → `uv.select_flipped`

- 关键行：L51-198。逐面按顶点顺序取 UV，计算每个角 cross(prev − now, next − now).z，≥ 0 记为反向角；反向角数 ≥ n−1 为翻转面，开启“扭曲”后 ≥ 2 即选中，再开启“凹陷”后 ≥ 1 即选中。
- 迁移：三种检查方式对应上述三个阈值。面积为零的角不计为反向（原工具计入）。结果总是选中面。L37-49 的翻转按钮由 `uv.shell_transform` 代替。
- 说明：Maya UV 编辑器可以选择背面 UV，这里保留“扭曲”和“反向角”两种 Maya 没有的检查，翻转检查一并提供。主开发者也可以把它合并为 `uv.select_problem_faces` 的检查选项。

## AriUVScaleChecker → `uv.edge_texel_density`

- 关键行：L321-512 Get：所选每条边取一对或两对 UV（接缝边两侧各一对），UV 长度累加，模型长度按世界或物体空间计算；密度 = 贴图尺寸 × UV 总长 ÷ 模型总长，换算为每 X 单位的像素；L144-319 shellScaleGo（verMode 1）对每个包含所选边的壳单独计算倍率并缩放，轴心可选所选范围、壳中心、壳左下角或原点，方向可选 UV、U、V，单条边时可沿边方向缩放（L281-298）。
- 迁移：测量与按壳缩放两种操作。接缝边两侧的 UV 对分别计入各自的壳。
- 未迁移：verMode 2–4（缩放模型的壳、物体或变换节点去匹配 UV 密度，L300-312），它们修改几何体而不是 UV；SelectionChanged scriptJob 实时刷新（L576-588）；按 2 的幂调整数值的按钮（L598-637，纯界面）。

## AriUVAdsorption / AriUVAdsorptionMove → `uv.snap_sew`

- 关键行：AriUVAdsorption L10-104：顶点只有两个 UV 时直接把另一个 UV 移到所选 UV（加偏移）；三个以上 UV 时只处理与其他所选顶点相连的边上的对侧 UV；L98-103 对这些顶点的全部 UV 执行 `polyMergeUV -d 0.001`。AriUVAdsorptionMove L14-111：对所选的两个相邻 UV 找接缝对侧的 UV 对，整个对侧壳平移、绕固定点旋转并按边长比缩放；L84-88 对侧在同一壳内时不移动；L153-157 合并。
- 迁移：两种方式合为一个入口；“固定侧”选项对应原 selectFix 选项。合并时只对所选顶点的 UV 执行 polyMergeUV。

## AriSelectEdgeRing → `mesh.grow_edge_ring`

- 关键行：L14-86。从所选边出发，每一步穿过四边面取对边（L52 只处理 4 条边的面），共 loop 步；第 n 步的边在 (n) % (jump+1) == 0 时保留；反向时只保留被跳过的边，不保留原选择。
- 与 `mesh.select_every_nth_edge` 的区别：后者沿整条环形边间隔选择，本工具从所选边按步数向两侧扩展。

## AriSelectMaterialAndObject → `material.select_linked`

- 关键行：L101-142 主流程；L21-38 面与材质求交；L40-88 物体与材质求交。
- 迁移：按所选内容自动判断四种情况。原工具打开 Hypershade 并把材质加入图表的选项（L109-111、L130-132）属于界面，不迁移。

## AriPolygonCounter → `mesh.select_special_edges`

- 关键行：L533-756 GetEdges：L620-631 以 `polyCrease -q -v` 判断折痕边；L710-720 硬边中两侧面夹角小于阈值的为“平ハード”（平面硬边）。
- 迁移：只实现已有工具缺少的折痕边和平面硬边，折痕用 `MFnMesh.getCreaseEdges`，夹角用两侧面法线。
- 已覆盖：三角面、四边面、多边面、Lamina、非流形、边界边由 `mesh.select_components` 覆盖；硬边、软边和角度边由 `mesh.select_edges` 覆盖；计数窗口与自动刷新为界面。

## AriMirror → `mesh.center_crossing`

- 关键行：L722-763 matagariFaceList：面中同时有大于容差和小于负容差的顶点；L765-849 matagariVertexList：两侧顶点数不同且一侧只有一个顶点时取这个顶点；L576-598 把这些顶点在本地空间移到轴心平面，最多重复 50 次；中心为物体 scalePivot（L646-647、L862-863）。
- 迁移：选择与修正两种方式，修正后选中移动过的顶点和仍然跨越中心的面。
- 已覆盖：复制镜像合并（L426-574）由 Maya“网格 > 镜像”和 `mesh.mirror_combine` 覆盖；删除一侧（L616-720）由 `mesh.delete_half` 覆盖；UV 镜像（L186-347）由 Maya 镜像的 UV 选项覆盖。

## 未迁移的其余脚本

- AriSymmetryChecker（1042 行）：检查对称（L490-800）、把非对称顶点移到对侧镜像位置、按拓扑对称化（L330-479）和 UV 对称化（L236-328）。分别由 `mesh.mirror_shape`、`mesh.center_vertices`、`target.check_symmetry` 和 Maya 自带的“对称化”覆盖。
- AriUVExtract（36 行）：L14-35 把所选面转为周边边并 `polyMapCut`，与 Maya UV 工具包“创建壳”相同。
- AriRenamer（2345 行）：文本编辑式批量重命名，由 `name.rename` 覆盖。
- AriWindowPositionReset（159 行）：把窗口移回主窗口左上角，由 `workbench.recover_windows` 覆盖。
- AriCompactToolSettings（1359 行，工具设置小窗口与自定义工具架）、AriSceneOpener（2401 行，场景浏览与缩略图）、AriWindowAllClose（73 行，关闭所有窗口）：纯界面辅助。
