# 019 绑定系统：载具、履带、曲面带、裙摆、表情与 Mixamo

新增模块 `features/vehicle_rigs.py`、`features/track_rigs.py`、`features/surface_chain_rigs.py`。Maya 2025 场景脚本为 `validation/batch019-rig-systems.py`，报告为 `reports/validation/batch019-rig-systems.json`。

## 汽车载具工具（b30eb019506c）

原文件 `animate8/绑定/汽车载具工具.mel`，967 行，GBK 编码，作者老船@动画吧（Animate8），声明不得商用，无开放许可，因此独立实现。

原工具先生成固定命名的模板（85-130 行：根骨、车身骨、每对轮胎骨），再一次装配全部功能（132-780 行）。主要逻辑如下：

- 轮胎滚动（320-393 行）：表达式每帧计算轮胎控制器位置与上一帧位置的距离，按 `距离 / (π × 直径) × 360` 累加 `rotateY`，方向由控制器局部 Z 的符号决定。
- 路径动画（164-252 行）：主控制器、沿 +Z 的十段曲线、`pathAnimation`，`arcLengthDimension` 把运动参数换算为行驶距离 `dis`。
- 地面附着（784-877 行）：定位器 `geometryConstraint` 到地面，`stickGround` 混合附着和原位置，起始帧用表达式复位。
- 车身颠簸（554-740 行）：左右两组轮胎点约束到车身两侧控制器，再用 IK 与极向量让车身随轮胎俯仰和侧倾。
- 前轮转向（880-964 行）：`tangentConstraint` 的两个目标分别是路径曲线和转向控制器下的直线，`autoSteer` 经 `setRange` 与 `reverse` 分配权重。

迁移为五个入口，均作用于用户自己的层级：

- `vehicle.wheel_roll`：保留累加表达式，改为只计算沿前进方向的有符号位移，转动轴、前进方向、复位帧可选，直径默认取包围盒。
- `vehicle.path_drive`：手动创建 `motionPath` 并在播放范围设置关键帧（`pathAnimation` 会打断本工程的撤销块），距离用独立的 `arcLengthDimension` 节点。
- `vehicle.front_steer`：保留双目标切线约束与 `autoSteer` 权重；约束的 aim/up 向量按父组当前朝向计算，静止时不改变车轮朝向。
- `vehicle.ground_contact`：用 `closestPointOnMesh` / `closestPointOnSurface` 代替几何约束，结果不依赖播放顺序，因此不需要起始帧复位表达式；偏移写到新插入的单位矩阵组，不修改车轮通道。
- `vehicle.body_follow`：用中心、前侧、左侧三个点约束辅助节点，加点约束和目标约束代替原版的 IK 与极向量结构。

固定命名模板与地面平面没有迁移，状态为 partial。

## MAYA链条履带绑定工具（05f9ec9cfd4e）

原文件 `animate8/绑定/MAYA链条履带绑定工具.mel`，630 行，作者与许可同上。

- 闭合曲线（431-454 行）：按选择顺序取链节中心生成曲线，闭合后按链节数重建。迁移为 `vehicle.track_curve`，直接创建周期曲线并重建。
- 履带（108-370 行）：曲线复制并放大 1.2 倍作为控制器，表达式累加控制器位移到 `dis`；单个链节时按 `曲线长度 / (链节 Z 向长度 + 间距)` 复制，多个链节时创建等距定位器，再由 372-429 行把每个链节父化到最近的定位器；每个链节的 `uValue = (偏移 + roll/100 + dis/length) % 1`。迁移为 `vehicle.track`：多链节时直接按每个链节在曲线上的最近弧长位置附着，保持原位；取余改为 `v - floor(v)`，负向行驶时不会出现负参数；运动路径上方向使用曲线平面法线（原版为世界 Y，竖直环形履带会退化）。
- 齿轮（456-596 行）：按履带距离或主动齿轮旋转驱动，为每个齿轮建关节并蒙皮。迁移为 `vehicle.gear_roll`，直接用 `multDoubleLinear` 驱动齿轮旋转通道，比例写在可调的 `gearRatio` 属性上；啮合齿轮默认反向。
- 链节骨骼（598-627 行）：迁移为 `vehicle.track_joints`，骨骼通过矩阵跟随链节。

原版用 `scriptNode` 在场景打开时关闭 cycleCheck；本实现不形成依赖循环，不需要此节点。

## 一键拉伸绑定工具（ca29f265f828）

入口 2 行，导入 `MST_DATA/scripts/ao_ribbonizer.py`（639 行，Orkhan Ashrafov 2018，只有版权声明，没有许可文本）。`ribbonize`（213-571 行）：冻结曲面，U 短于 V 时交换方向（240-245 行），按弧长分布控制器和毛囊骨骼，控制骨骼蒙皮曲面（或 wire），可选 FK 层（511-548 行）。

已有 `jt.ribbon` 的曲面模式覆盖曲面、毛囊、驱动骨骼和蒙皮。新增 `rig.ribbonize` 只补充两项：长方向判断（`reverseSurface` 交换 UV）和 FK 控制链（最后一个 IK 控制器保持偏移跟随最后一个 FK）。周期曲面和 wire 模式没有迁移，状态为 partial。

## skirtRigTool（4cedb4101547）

入口 3 行，界面 `skirtRig.py`（161 行），实现 `createCtrl.py`（339 行），作者 ChenLiang.Miao，无许可声明。`getUV`（104-150 行）按 U/V 数量生成参数网格，闭合方向用 1/n 间距；`skirtBuildCtrl` 用 `pointOnSurfaceInfo` 取点（41-82 行），`aimConstraint` 对准下一点、以曲面法线为上方向（196-249 行），控制器偏移组读取相邻目标节点的相对矩阵（156-172、252-273 行），蒙皮骨骼最终约束到控制骨骼（326-339 行）。

迁移为 `rig.skirt`：同样的结构直接用矩阵节点实现，省去中间的 ctrlIKJnt、ctrlJnt、DJnt 三层骨骼。闭合方向从曲面 form 自动判断。原版 Mesh 模式的 follicle 没有设置 UV 参数，不完整，没有迁移，状态为 partial。

## 萌芽神级表情插件（5085df9c7437）

入口 2 行 `import face; face.ui.show()`。实现目录 `MST_DATA/scripts/face` 共 17 个 Python 2 文件，约 3645 行，无作者与许可。`build.py` 依赖 `FaceSelectionGroup` 和固定命名的 Selection* 引导；`lip.py`（635 行）、`eye.py`（535 行）以硬编码 SDK 数值构建嘴唇、眼睑系统；`ui.py` 用 playblast 生成按钮背景。判断为大型专有模板系统，写 decided。替代：`deformer_rigs`、`jt.ribbon`、`rig.ribbonize` 与修型工具；完整面部系统使用 Advanced Skeleton 或 mGear。

## Mixamo_Auto_Control_Rig_v_1_6_0（9b3c4f03c0ba）

入口 9 行，实现 `MST_DATA/scripts/MayaAutoControlRig`，约 8832 行（`Character.py` 4803 行）。`UI/Version_Info.py` 写明 Copyright Mixamo 2012-2015、作者 Dan Babcock，含 Paolo Dominici 的 ZV Dynamics，无开放许可。代码为 Python 2，只识别 Mixamo 自动绑定命名，导入时加载 fbxmaya 并关闭 cycleCheck。Mixamo 没有 Python 3 / Maya 2025 上游版本。写 decided。替代：Maya HumanIK，或本工程 `rig.ikfk`、`rig.ikfk_switch`、`rig.fk`、`rig.spline_ik` 与 spring/overlap 工具。
