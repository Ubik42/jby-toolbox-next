# 035 Ari UV 工具集补全

本批补全来源 `631db94e269e`（UV工具集）在 030 批中没有迁移的场景操作，状态由 partial 改为 full。原包路径相对于 `jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/AriTools/MST_DATA/scripts/`，脚本为 Shift-JIS（cp932）编码。文件头只有 `Author : Ari` 和网址 `cgjishu.net`，没有许可声明，本批全部独立实现。

## 新增与修改的入口

| 入口 | 类型 | 来源 |
|---|---|---|
| `uv.gridding` 新增 `scope='selected'` | 表单更新 | AriUVGridding.mel |
| `uv.edge_texel_density` 新增三种模型缩放、`mesh_pivot`、`ignore_seams` | 表单更新 | AriUVScaleChecker.mel |
| `uv.shell_move` | 新工具 | AriUVFit.mel |
| `uv.export_reference_plane` | 新工具 | AriUVFit.mel |
| `uv.symmetry` | 新工具 | AriSymmetryChecker.mel |
| `mesh.select_irregular_quads` | 新工具 | AriPolygonCounter.mel |

已有入口的原有参数和默认值不变，新参数都有默认值。

## AriUVGridding.mel（792 行）：只移动所选 UV

- 关键行：L446-530 `AriUVGridding_FaceAlignment` 依次检查四边面的每个角，前一角与本角 U 相同（容差 0.00001）且本角与后一角 V 相同（或反之）时，把对角移到矩形的第四个角；mode 0 时只移动在选择中的对角。L531-578 `AriUVGridding_L` 反复处理所有相关面，直到处理过的面数不再增加。L774-785 驱动：同一壳内选了多个 UV 时，先把所选 UV 绕原点旋转 5 度，使它们不再与网格对齐，再补全，没有移动的 UV 旋转回来；L787 最后选中没有移动的 UV。
- 迁移：`_complete_selected` 把所选 UV 当作未知点。四边面中只有一个未知角、其余三个角排成直角时，把这个角移到矩形对角位置，补全后的 UV 作为后续面的基准，循环到不再变化。最后选中无法补全的 UV。
- 差异：原工具用旋转 5 度的方法排除所选 UV，本实现直接把它们标为未知点，不会因为旋转后偶然对齐而误判。单个 UV 的十字展开模式（L579-723）已由 030 的整壳网格化覆盖。

## AriUVScaleChecker.mel（1013 行）：按密度缩放模型

- 关键行：L321-447 `AriUVScaleChecker_Get` 收集所选边的 UV 对和顶点对；L351-369 Invalid Border 选项只统计只有两个 UV 的边（两侧 UV 相连）；L448-451 按钮 2–4 调用 `shellScaleGo` 的 verMode 2–4。L144-312 `shellScaleGo`：倍率 nowbai = 目标密度 ÷ 当前密度（L203-207）；verMode 2 用 `polyConvertToShell` 取相连的几何体块（L185），verMode 3 取整个模型的顶点（L187-191），两者以 `scale -r -p` 按 1/nowbai 缩放顶点（L309-310），轴心为所选范围中心、块中心或物体轴心（L211-276，世界空间包围框）；verMode 4 对变换节点 `scale -r` 1/nowbai（L302-307）。L576-588 与 L1008 的 SelectionChanged scriptJob 在选择变化时自动重新测量。
- 迁移：`uv.edge_texel_density` 的操作增加“缩放模型块”“缩放整个模型”“缩放变换节点”。模型块用面顶点并查集求相连部分，只缩放包含所选边的块；轴心选项为所选边的中心、模型块或模型的中心、物体缩放轴心。变换节点方式在缩放属性锁定或有输入连接时拒绝执行。新增“忽略 UV 接缝边”选项对应 Invalid Border。
- 差异：原 verMode 4 对每个所选顶点重复缩放变换节点（L186 之后没有转换为整个物体，`processedUvList` 只记录一个顶点），所选边多于一条时会重复缩放；本实现每个变换节点只按全部所选边的密度缩放一次。实时刷新改为每次执行一次测量（本工程的表单不注册 scriptJob）。物体轴心方式使用变换节点的世界缩放轴心，原工具省略 `-p`，由 Maya 默认轴心决定。

## AriUVFit.mel（987 行）：定距移动与导出参考平面

- 关键行：L580-601 `AriUVFit_Move` 把所选内容所在的 UV 壳向上、下、左、右移动固定值，数值来自小数或分数（分子 ÷ 分母，L586-587）；L536-565 与 L710-750 是设置窗口。L673-708 `AriUVFit_SavePlane`：对列表中选中的每个参考范围创建 1×1 平面，用 FitGo 把平面 UV 适配到范围，再把每个顶点移到 (u, 0, -v)，多个平面 `polyUnite` 后命名为 AriUVFitSavePlane 并删除历史。L409-474 `AriUVFit_Get` 以 0.00001 容差去掉重复范围。
- 迁移：`uv.shell_move` 的距离参数接受 `0.25` 或 `1/3`。`uv.export_reference_plane` 的范围来自所选 UV 所在壳的包围框（同样去重）和可选的数值范围（每 4 个数一组），每个范围生成一个四边面，直接设置 UV 和顶点位置，不经过 FitGo。生成的模型可以作为 `uv.fit` 的参考 UV。
- 未迁移：参考范围列表窗口、贴图预览（L98-153）、像素/UV 显示切换（L513-535）、设置窗口中的“反向旋转”开关（由 `uv.shell_transform` 的顺/逆时针选项代替）。

## AriSymmetryChecker.mel（1042 行）：UV 模式

- 关键行：L490-800 `AriSymmetryChecker_Go`：UV 模式下以 U 或 V 中心线把 UV 分为中心、正、负三组（L582-622），中心范围内的 UV 在修正时吸附到中心线（L594-608）；正侧每个 UV 与负侧 UV 的镜像位置逐个比较，三个坐标都在容差内即为对应（L147-155、L642-689），对应数为 1 的 UV 为对称；按距离修正时把对应数为 1 的一侧移到另一侧的精确镜像位置（L690-704）；最后选中不对称的 UV（L785-786）。L330-479 `GoSymmetryTP`：交替按边和按面取不对称集合外圈的 UV，找出外圈中已经对称的 UV 对，对侧外圈 UV 周围只有一个不对称 UV 时，把它移到固定侧对应 UV 的镜像位置，循环到数量不变。L236-328 `GoSymmetryUVfromVer`：对不对称的 UV，用物体空间顶点（以缩放轴心为中心）的左右对应关系找对侧顶点，对侧顶点只有一个 UV 时把它移到 UV 镜像位置。L210-234 Get 按钮取所选 UV 包围框中点作为中心线。
- 迁移：`uv.symmetry` 提供检查、中心吸附、按距离、按拓扑、按模型顶点五种操作，中心线留空时自动取所选 UV 包围框中点。比较使用网格分桶，不再逐对扫描。
- 差异：拓扑外圈只沿 UV 边或 UV 面扩展，不经过共享顶点跨越接缝（原 `polyListComponentConversion` 会包含接缝另一侧的 UV）。对称判断容差默认值为 0.0001（原 0.00001），原因是表单浮点字段只显示 4 位小数。
- 已覆盖：顶点模式由 `mesh.mirror_shape`、`mesh.center_vertices`、`target.check_symmetry` 与 Maya“网格>对称化”覆盖。L729-734 的中心顶点法线修正（mode 3）没有界面按钮调用，不迁移。

## AriPolygonCounter.mel（1765 行）：异形四边面

- 关键行：L100-109 `tyokusenTen` 求点到直线的垂足；L408-488 对每个四边面（物体空间）：任一角大于广角阈值（默认 160 度，L1468）记为广角；沿对角线 1-3 和 0-2，把另外两个顶点到对角线的垂直向量求夹角，夹角在（不平面阈值, 180 − 阈值）之间记为不平面（默认 50 度，L1469），小于 90 度记为凹面；广角结果同时包含凹面（L475）。
- 迁移：`mesh.select_irregular_quads` 按上述规则选中广角、不平面或凹四边面。顶点落在对角线上（向量长度为零）时跳过这条对角线。
- 已覆盖：三角面、四边面、多边面、Lamina、非流形由 `mesh.select_components` 覆盖；硬边、软边由 `mesh.select_edges` 覆盖；折痕边与平面硬边由 030 的 `mesh.select_special_edges` 覆盖。

## 仍然排除的部分

- 纯界面：AriUVFit 的列表窗口、预览图、数值显示切换；AriUVScaleChecker 的 2 的幂调整按钮、读取 file 节点尺寸按钮、数值反推按钮（L589-673）；各脚本的进度条与 optionVar 保存；AriCompactToolSettings、AriSceneOpener、AriWindowAllClose 与各 *Options.mel；启动器 `建模/UV工具集.mel`（只 source 脚本、打开网页和资源管理器）。
- 已由 Maya 或已有工具覆盖：AriUVExtract（Maya UV 工具包“创建壳”）；AriMirror 的镜像合并、删除一侧、UV 镜像与 L365-425 父级空间镜像复制（Maya“网格>镜像”、`mesh.mirror_combine`、`mesh.delete_half`、`mesh.flip_mirror`）；AriRenamer（`name.rename`）；AriWindowPositionReset（`workbench.recover_windows`）。
