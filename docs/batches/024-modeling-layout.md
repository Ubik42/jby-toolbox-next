# 024 建模与布局工具

原包目录为 `MST5_2022_07_29_11_03_06/resource/tools/`（下文路径相对于该目录）。本批来源都没有开放许可，全部按行为独立实现；KTools 作者声明不得分享或修改，因此只参考功能，没有复制代码。新代码位于 `features/layout.py`、`mesh_modeling.py`、`mesh_normals.py`、`curve_extract.py`、`dynamic_rope.py`、`file_obj.py`、`camera_clone.py`、`texture_warp.py`，共用 `modeling_common.py`。

## 落地插件（d158ed7ad4bc）

`MSTools/建模/落地插件.py`，92 行，Ryan Nolan 的 Snap To Ground Tool，经 Oxyry 混淆。第 31–39 行对每个所选物体从 translate 位置沿 (0,-1,0) 调用 `MFnMesh.closestIntersection`，命中后把 translateY 设为命中点 Y；第 50–87 行的射线函数还查询 UV，因此原工具要求地面有 UV。新入口 `layout.snap_to_ground` 从世界枢轴点或包围盒底部中心向下投射，按世界坐标移动，不要求 UV；地面以下的物体与原工具一样被跳过。

## 批量导入导出 OBJ（6c1df67d30b0）

`MSTools/建模/批量导入导出OBJ.mel`，620 行，Paul "MoP" Greveson 的 Multi OBJ Tool v1.1。导出（第 122–157 行）逐个选择带 mesh 的变换节点，用 `file -es -type OBJexport` 写出 `<短名>.obj`，选项来自第 56–64 行的 groups/ptgroups/materials/smoothing/normals。导入（第 73–118 行）对列表中的文件执行 `file -import -type OBJ -op "mo=…"`，mo=0 时加 `-ra true -rpr <文件名>`，名称空间选项改用 `-ns <文件名>`。新入口为 `file.obj_export` 与 `file.obj_import`，导入改为“文件夹 + 文件名过滤”。重名物体会互相覆盖，新版在导出前拒绝。文件列表浏览、删除文件、打开资源管理器属于界面辅助，没有迁移。Maya 的文件导入不能完整撤销。

## 一键处理 MD 布料（a34a164ce39d）

`MSTools/建模/一键处理MD布料.mel`，162 行。第 66–107 行在平面版片包围盒中心、Z+20 处建立 XY 平面网格，边长为版片高度的 1.2 倍，段数约每单位一段。第 125–160 行复制版片并沿 Z 挤出 30，与网格做 classification 2 的交集布尔，选出边界点，删除两侧边夹角不小于 160° 的点（第 109–122 行），再以世界空间从版片传递 UV、以 UV 空间从成型布料传递位置。新入口 `mesh.md_cloth_retopo` 一次完成全部步骤：网格同时覆盖版片宽和高，挤出后封闭底面并校正法线，只删除两条边的边界点。`transferAttributes` 传递的是物体空间位置，因此结果最后使用成型模型的世界矩阵。

## 自动绑绳子工具（8a0b44240b72）

`MSTools/建模/自动绑绳子工具.py`，352 行，BugScaner 反编译的 Python 2 文本。`CreateDynamicRope`（第 8–110 行）复制并隐藏曲线，重建为 200 段，`makeCurvesDynamic`，设置 nucleus 子步数与碰撞迭代，在首尾 CV 处建立小球并用 `createNConstraint transform` 约束，沿动力学曲线挤出圆形截面并用 `nurbsToPoly` 转为多边形，设置 hairSystem 自碰撞、阻力与 pointLock 0，其余所选物体执行 `nClothMakeCollide`，最后打组。`RestoreInitial`（第 113–119 行）、`DeleteDynamic`（第 122–127 行）、`BingoRope`（第 190–216 行）分别回到初始、删除动力学、保留结果。原版用模块全局变量记录节点，场景重开后失效；新版 `curve.dynamic_rope`、`curve.dynamic_rope_reset`、`curve.dynamic_rope_finish`、`curve.dynamic_rope_remove` 在组上用消息属性记录节点，用 `follicle.outCurve` 找输出曲线，小球记录初始位置。原界面的滑条实时调整改为创建参数，之后可在属性编辑器中修改。

## maya 多边形切割工具（53f8382b85e9）

`animate8/建模/maya多边形切割工具.mel`，201 行，老船@动画吧。`createPlane`（第 129–199 行）在物体枢轴处建立边长为最大包围盒边 1.5 倍、默认 25 段的 Y 向平面并冻结；`crackMeCode`（第 75–124 行）复制物体和平面，反转第二个平面的法线，用两次 `polyBoolOp -op 3` 得到两半，删除历史并居中枢轴。新入口 `mesh.cut_plane` 增加法线轴选择；切割合并到 `mesh.boolean_split`：开放的切割平面先沿法线加厚并封闭为实体，再分别做差集与交集，得到 `_outside` 与 `_inside`。原版固定按名称 carvingPlane 查找平面，重命名按钮因此不再需要。

## Arrange_tool（656c041bcbb7）

`MSTools/建模/Arrange_tool.py`，386 行，我東 V1.2。`get_sort_lis`（第 286–326 行）按所选平面上的包围盒面积从小到大排序；`crea_run`（第 134–284 行）把第一列中心放到原点，同行按半宽加横向间隔推进，`crea_sort`（第 328–343 行）按每行最高物体加竖向间隔计算行位置，深度方向归零。原版同行后续位置读取 translateX，与包围盒中心不一致时会偏移；余数行的行高也只取个别物体。新入口 `layout.arrange_grid` 统一使用包围盒中心和每行最大高度，可选按选择顺序排列；每行个数超过物体数时按物体数处理。还原按钮由撤销代替。

## Place_tool（16499c10ea6d）

`MSTools/建模/Place_tool.py`，467 行，我東 V2.1（Python 2 语法）。第 197–228 行建立 `draggerContext`，点击或拖动时把屏幕点转成射线（软选择开启时在半径内随机多条，第 310–356 行），`run_cultivate`（第 230–293 行）在地面命中点复制随机一个放置物体，再执行升降（第 295–298 行）、物体空间 Y 随机旋转（第 300–303 行）、随机统一缩放（第 305–308 行）和法线对齐（第 364–428 行，相对模式叠加原旋转）。新入口 `layout.scatter_on_surface` 保留这些参数，取点方式改为在整个地面上按三角形面积均匀随机，结果放入 `<地面>_scatter_grp`。交互式笔刷没有迁移，状态为 partial。

## EL_Distribute（db0fcef256ac）

启动脚本 2 行，实现为 `MSTools/MST_DATA/scripts/EL_Distribute.py`，285 行，Erik Lehmann 2019。`elDistributeMethod`（第 144–204 行）按选择顺序累加包围盒长度与间距，对每个物体做相对移动，并按相邻长度差的一半修正，前提是物体起初叠在同一位置。新入口 `layout.distribute` 以第一个物体的包围盒为基准计算每个物体的绝对位置，结果与原版在叠放情况下相同，且不依赖初始位置；包围盒改用世界精确包围盒。关于窗口和网页按钮不迁移。

## 法线编辑助手（2ce6ef7df84d）

`MSTools/建模/法线编辑助手.py`，453 行，Bread。按钮包括锁定/解锁（第 114–118 行）、软硬边（第 120–126 行）、模型间传递法线和顶点位置（第 128–135 行）、设为面法线（第 149 行）、按所选面平均（第 151–194 行）、复制粘贴法线（第 197–204 行）、按距离平均（第 207–210 行）、六个方向（第 212–228 行）、分量加减 0.1/0.5（第 230–264 行）、分量乘 1.1/1.5（第 267–319 行）、球形发散（第 333–373 行），以及朝向或背离名为 Create 的定位器（第 375–449 行）。新入口为 `mesh.normal_state`、`mesh.normal_direction`、`mesh.normal_copy`、`mesh.normal_paste`、`mesh.transfer_attributes`，加减和乘法改为数值参数，定位器改为任意目标物体。原版的球形和朝向操作通过 `MFnMesh.setVertexNormal` 写入，不能撤销；新版全部用 `polyNormalPerVertex` 等命令写入。显示顶点法线、平滑笔刷、法线编辑工具、删除历史和创建定位器只是打开 Maya 自带功能，没有单独迁移。

## 从模型上提取曲线（78d41345607b）

`MSTools/特效/从模型上提取曲线.py`，853 行，Anton Jukov 的 Curves from tubes v1.0（Python 2 + PyMEL）。`createCurvesFromTubes`（第 229–602 行）复制并分离壳，按价数统计 star5、star3、边界和 star2 判断拓扑（映射表在第 58 行），切掉极点或三价点封口，再从一端边界环用 `RingByRing`（第 635–645 行）逐环走到另一端，以 `CentralPosition`（第 647–655 行）求环中心建曲线，删除距离小于阈值的 CV，枢轴设到起点；wire 模式加线变形（第 509–521 行），joints 模式按数量或步长重建曲线并建骨骼（第 525–566 行）。新入口 `curve.from_tubes` 直接在拓扑数据上计算，不复制或分离模型：去掉 n 边形面和接触内部极点的面后，要求恰好两个边界环，再逐环行走。三价点封口和圆环没有实现，结果中列为跳过；骨骼模式由已有的 `joint.from_curve` 代替，“删除垃圾”按钮不再需要。

## 曲线的枢轴点归于起点（7053a57c6d20）

`MSTools/特效/曲线的枢轴点归于起点.mel`，30 行。`mccv`（第 1–15 行）把每条所选曲线的 scalePivot 与 rotatePivot 移到 `cv[0]`。新入口 `curve.pivot_to_start` 行为相同，使用世界坐标。

## 提取多边形的线大法（82fc0404d1fc）

`MSTools/特效/提取多边形的线大法.mel`，36 行。`sel_curve_for_hair`（第 1–19 行）把所选边走到环形边，再对每条环形边选循环边并执行 `CreateCurveFromPoly`。新入口 `curve.from_edge_loops` 用 `polySelect -edgeRing/-edgeLoop` 取得索引，去掉重复循环，逐条执行 `polyToCurve -form 2 -degree 3` 并删除历史。

## 一键提取模型交界曲线（41f35cb01768）

`MSTools/特效/一键提取模型交界曲线.mel`，55 行。`get_J_curve`（第 1–37 行）对所选模型执行 `assignNewPfxToon`，只开启 intersectionLines，`doPaintEffectsToCurve` 后重命名为 `J_curve_<模型>_n`，放入 `all_curve_<模型>` 组并删除卡通线。新入口 `curve.mesh_intersection` 步骤相同，额外删除曲线历史，使曲线在删除卡通线后保持不变，并清理转换产生的空组。

## 克隆摄像机（6497cc872d22）

`MSTools/特效/克隆摄像机.mel`，201 行。`copy_cam`（第 1–178 行）建立 `copy_<摄像机>`，点约束和方向约束到原摄像机，连接焦距、胶片背、镜头挤压比和快门角度，`BakeSimulation` 后删除约束；立体摄像机通过 horizontalFilmAperture 的连接找到左右摄像机一并克隆。原版只烘焙变换，镜头属性仍连接原摄像机。新入口 `camera.clone_bake` 用 `bakeResults -simulation` 同时烘焙变换和五个镜头属性，结果不再依赖原摄像机，帧范围默认取播放范围。

## mayaWarpImg_03（f476f35539da）

`MSTools/建模/mayaWarpImg_03.py`，659 行，MineClever 0.0.4（Python 2 + PyMEL，使用已移除的 `compiler.ast`）。用途为 UV 换套后的贴图重排：`warpImg`（第 495–548 行）对每个同时具有基础 UV 和工作 UV 的物体复制临时 UV 集，`__get_fileSource`（第 440–490 行）收集 lambert/phong/phongE/blinn 上直接连接或经 bump2d 连接的 file 节点，`__doWarp`（第 419–438 行）调用 Maya 自带的 `polyWarpImage` 输出 `<物体>_<file>_warp.<格式>`；`mayaWarp_UV_Prefix`（第 551–656 行）设置当前 UV 集或复制 UV 集。`polyWarpImage` 在 Maya 2025 中可用，不依赖外部图像库，因此迁移。新入口 `mesh.warp_textures` 直接指定输入与输出 UV 集，接受任意材质上游的 file 节点；`mesh.uv_sets` 对应 UV 预处理。原版切换构建历史开关的步骤没有保留。

## KTools_v1.00（fabb0cfd94c1）

`MSTools/建模/KTools_v1.00.mel`，1129 行，Klaudio Ladavac。逐项处理如下。

- 差集布尔 `Difference_D`（第 26–36 行）与实时布尔 `DifBox`/`DifBoxEdit`（第 47–123 行）：合并为 `mesh.boolean`，保留历史时切割物体以包围盒显示并打组。原版通过 `transform*` 名称匹配和重命名寻找切割物体，新版直接使用输入节点。
- `ClearBox`（第 128–158 行）：`mesh.boolean_bake`，从 polyCBoolOp 的输入找到切割物体并删除。
- 差集加交集 `BooleanDIF_INT`（第 172–197 行）、Quick Slicer（第 1049–1127 行）、`ReBool`（第 199–254 行）：合并到 `mesh.boolean_split`，可选保留切割物体。
- 硬边选择 `HardEdges`（第 268–294 行）与溶解边选择 `DisolveEdges`（第 316–354 行，0–10°）：`mesh.select_edges`，角度可任意设置。持续开启的选择约束（marquee）模式没有迁移。
- X/Y/Z 归零 `move1/2/3`（第 389–391 行）：`layout.zero_axis`。
- `BakePivot`（第 397–442 行）：`mesh.bake_pivot`，不再把物体重命名为 polyMesh#。
- 世界翻转、镜像复制 `buttonCmdX/Y/Z`（第 502–615 行），局部翻转 `L_FlipX/Y/Z`（第 617–663 行），镜像实例 `InstanceX/Y/Z`（第 665–714 行）：`mesh.flip_mirror`，用世界矩阵反射代替临时打组，可选镜像中心。
- 未迁移：`saveSL` 等 BoolSet 选择集（第 771–841 行，依赖固定命名）、硬边编辑窗口与软硬边显示切换（第 847–1043 行，软硬边角度由 `mesh.normal_state` 的“按角度设置软硬边”代替）、命名打组 `MakeGroup` 与实例转物体（Maya 自带 Group 和 Convert Instance to Object）。

## 验证

`validation/batch024-modeling-layout.py` 在 Maya 2025 中通过 70 项检查，报告为 `reports/validation/batch024-modeling-layout.json`。
