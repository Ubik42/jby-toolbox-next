# 021 拍屏与粒子

新增模块：`features/playblast.py`、`features/particle_effects.py`、`features/motion_effects.py`、`features/camera_rig.py`。验证脚本：`validation/batch021-playblast-particles.py`（mayapy，62 项）。原包路径前缀 `MST5_2022_07_29_11_03_06/resource/tools/`。所有来源只读，未执行旧代码，未加载插件，未导入 .ma。

## 拍屏

### 73c74ae899c8 劲爆羊旧版拍屏工具_v1.6 → `playblast.capture`

`MSTools/动画/劲爆羊旧版拍屏工具_v1.6.mel`，1197 行，GBK，作者劲爆羊，无许可声明。L15-106 把公司、项目、制作人写入 userPrefDir 文本文件；L126-293 保存并关闭内置 HUD；L514-626 建 7 个 HUD 块（公司、镜头名、FPS、帧范围、日期、制作人、项目）；L716-787 按图片序列（png，`输出/名称/名称`）或 QuickTime 拍屏，重名时确认覆盖；L1087-1138 分辨率预设并写 `defaultResolution`；L1140-1186 清理视图显示并关闭胶片门。

迁移：一个表单入口，参数为摄像机、宽高、帧范围、输出目录、文件名、格式（image / avi / qt）、HUD 文字和覆盖开关。HUD 改为临时创建 `ubikPlayblastHUD*`，拍屏后删除并恢复原 HUD 可见性、视图显示标志、摄像机胶片门和视图摄像机。重名文件默认拒绝。`defaultResolution` 写入在一次撤销内。差异：原窗口内嵌 modelPanel、低/中/高质量渲染器切换（旧 OpenGL 渲染器在 2025 不存在）和 QuickTime 压缩菜单不迁移；`dry_run` 只返回 playblast 参数。

后台说明：Maya 2025 mayapy 中 `playblast` 可以离屏输出图片序列（可用格式 `avi`、`image`），验证实际写出 3 帧 png。后台没有 modelPanel，因此不能切换视图摄像机，HUD 也不会出现在图像中；GUI 中按所给摄像机输出。

### f50136f30181 拍屏HUD_ShotMask、9946684cf631 拍屏HUD_ShotMask2 → `playblast.shot_mask`、`playblast.shot_mask_remove`

- `MSTools/动画/拍屏HUD_ShotMask.py`，1350 行。头部 L1-12：Chris Zurbrigg，shot_mask.py，Copyright (C) 2014，All rights reserved。L84-118 build；L150-178 两块 polyPlane 遮幅放在近裁剪面 1.1 倍处；L195-257 textCurves + planarSrf 生成文字并按六个位置摆放；L259-350 帧号为每位 0-9 十组几何体，scriptNode 切换显隐；L352 parentConstraint 到摄像机；L368-423 按 filmFit 计算画面宽高。
- `MSTools/动画/拍屏HUD_ShotMask2.py` 只有 3 行，导入 `zshotmask_ui`。实现：`MSTools/MST_DATA/scripts/zshotmask_ui.py`（665 行）与 `MSTools/MST_DATA/plug-ins/zshotmask.py`（462 行），作者 Chris Zurbrigg，Copyright (C) 2018，All rights reserved。插件 L29-181 定义 MPxLocator 节点（摄像机名、六个文字、帧号位置与位数、字体、颜色、遮幅缩放），L194-356 用 MUIDrawManager 在视口绘制。

两者均无开放许可，按“独立实现”处理并合并为一个入口：按摄像机光圈、焦距、filmFit 和 `deviceAspectRatio` 计算近裁剪面处的画面框，生成上下遮幅平面、六个文字网格（支持 `{scene}` `{camera}` `{date}` `{user}` `{focal}`）和帧号（一个表达式按 `frame` 切换数字显隐），全部挂在 `<摄像机>_shotMask` 下并父约束到摄像机，材质为两个 surfaceShader。用几何体而不用视口插件，原因是几何体在拍屏、渲染和后台都可见，且不需要加载插件。同一摄像机再次执行会替换旧遮幅；删除入口同时删除材质和表达式。差异：文字在创建时固定，不随场景名变化自动刷新；分辨率或焦距改变后需要重新执行。

## 粒子（`particle_effects.py`，节点类型为 Maya 2025 旧版 `particle`，读取与烘焙同时支持 `nParticle`）

### bf2f6c60ba72 粒子爆炸工具 → `particle.explosion`

`animate8/动画/粒子爆炸工具.mel`，884 行，老船 · Animate8，仅声明“仅供学习研究和个人创作使用”。L47-104 火花层（三个方向发射器、发射率关键帧、重力/扰乱/阻力、运行时寿命表达式）；L106-248 从火花粒子发射的火焰层（cloud 渲染、radiusPP 表达式、rgb/opacity/incandescence/glow ramp、particleCloud 材质）；L250-415 火球层；L417-553 烟雾层（关键帧位移、空气场、重力关键帧）；L561-794 碎块层（solidShatter 碎块、粒子实例、Fire 特效、刚体）；L800-860 选中物体作碰撞并加 event。

迁移：火花、火焰、火球、烟雾四层按原数值重建，碎块层改为对一个隐藏方块做粒子实例（随机旋转、缩放、旋转速度）。所选曲面作为碰撞体。未迁移：solidShatter、Fire 特效、旧版刚体；`event -die 0` 也去掉，原因是 `event` 命令会截断撤销块（mayapy 中验证：撤销后粒子仍在）。

### 39ffa2a3c70e 粒子灯光工具 → `particle.lights`

`animate8/动画/粒子灯光工具.mel`，199 行。L46-183 为每个粒子 ID 建点光源（随机 RGB 与亮度），创建/运行时表达式用 setAttr 跟随粒子位置，event 后按 lightHold 隐藏；L185-197 另行烘焙位移与显隐。迁移：一步解算并直接烘焙，`hold` 选项对应 lightHold。

### 35958e2a86c9 粒子轨迹生成曲线动画工具 → `particle.trail_curves`

`animate8/动画/粒子轨迹生成曲线动画工具.mel`，71 行。L40-70 要求用户粘贴原有表达式，临时改写创建/运行时表达式在播放时 `curve -a` 追加点，最后恢复。迁移：逐帧读取 `particleId` 与 `worldPosition`，每个 ID 生成一条曲线，不修改粒子表达式。

### 2a71424391f9 粒子龙卷风工具 → `particle.tornado`

`animate8/动画/粒子龙卷风工具.mel`，191 行。L43-63 随机引导曲线加簇；L65-102 圆形总控与方盒控制器；L105-131 发射器、多点粒子、pointOnCurveInfo 与控制属性；L134-176 粒子沿曲线按 `sin(1.57*age/lifespan)` 上升并以 `rootRadius+pow(age/topGrow,3.6)` 螺旋。迁移：公式相同，加入随机种子。

### 9d371485e060 物体发射粒子工具 → `particle.speed_emission`

`animate8/动画/物体发射粒子工具.mel`，96 行。L54-93 在粒子上加 gtRate 等五个属性，表达式按物体上一帧到当前帧的 translate 距离设置发射率和三种速度。迁移：距离改用世界矩阵；没有发射器时可新建发射器与粒子。

### 55afc9240c6a 粒子替换浮雕工具 → `particle.texture_relief`

`animate8/动画/粒子替换浮雕工具.mel`，348 行。L80-118 文件纹理；L122-194 目标粒子以 goalU/V 在平面排成网格；L202-226 粒子实例按 `colorAtPoint` 缩放；L236-291 可选为每个格点复制物体并各建一个表达式驱动 scaleY（`亮度*multiH+0.1`）与显隐。迁移：直接在网格/NURBS 曲面 UV 网格取点和法线，实例替换物体，每帧用一次 `colorAtPoint` 批量取色后烘焙 scaleY 与显隐；纹理可以是现有节点或图片路径（序列帧自动加 frameExtension 表达式）。差异：不保留 multiH / cut / show* 实时控制属性，不保留粒子实例模式。

### 5c54fd296da1 粒子替换烘焙工具 → `particle.bake_instances`

`animate8/动画/粒子替换烘焙工具.mel`，515 行。L68-449 按 instancer 的 position / rotation / scale / aim 映射逐粒子复制物体并打关键帧；L478-512 结束时清空粒子初始状态。迁移：用 `MFnInstancer.instancesForParticle` 取实际实例矩阵，自动覆盖所有映射；按粒子 ID（不是索引）对应复制物体，出生前和死亡后打显隐关键帧。不迁移清空初始状态的副作用。

## 动画效果（`motion_effects.py`）

### a848d41093f5 路径生长动力学动画工具 → `animation.path_growth`

`animate8/动画/路径生长动力学动画工具.mel`，480 行。L179-198 重建曲线；L199-220 复制物体做路径动画（随机起止帧）；L222-252 截面沿曲线挤出，subCurve.maxValue 连 uValue；L281-286 拖尾表达式；L293-419 可选“飘动”：旧版软体、扰乱场、弹簧。迁移：生长与拖尾完整；`pathAnimation` 改为手动建 motionPath 节点，原因是 `pathAnimation` 命令会截断撤销块。未迁移：飘动（旧版软体）和 grow_edit 重新随机表达式。

### 8e0e2552d404 像素方盒子动画工具 → `animation.pixel_boxes`

`animate8/动画/像素方盒子动画工具.mel`，215 行。L40-130 包围盒网格上用 nearestPointOnMesh 插件判断内外，生成表层或实心方块并写 RenderMan 属性 rmanCmyColor；L132-210 每个方块建毛囊附着。原工具 `gtfakeBrickProc` 为非 global proc，按钮无法调用（L30）。迁移：改用 OpenMaya 最近点与法线；属性改名 pixelNormalColor；方块直接放在毛囊下；采样点超过 200 万时拒绝。

### 2160309b3589 pfx成长插件 → `animation.pfx_tubes`、`animation.pfx_timing`

`MSTools/动画/pfx成长插件.mel`，918 行，PFX v1.2.2，Dariusz Lacheta（Destroyer），无许可声明。L405-611 开始时间、整组偏移、改速度保持进度、反转顺序；L617-650 用笔刷预设给曲线挂笔触；L272-400、L787-880 宽度、密度、截面数、屏幕空间宽度和随机化；L697-707 反转曲线。迁移：笔触与笔刷直接用 createNode 建立（预设中的关键属性），时间与笔刷控制合为一个按操作选择的入口。不迁移：转多边形（Maya 菜单功能）、视口笔触/曲线显示开关、选择全部、工具架按钮。

## 摄像机

### c23695f5be36 神级真实摄像机 → `camera.crane_rig`

`MSTools/动画/神级真实摄像机.py`，11 行，用 pymel 从 `moduleInfo(MS_Toolkit)/scripts/camRig.ma` 导入，命名空间 Cam_0001。资产在包内：`MST5_2022_07_29_11_03_06/resource/scripts/camRig.ma`（2105 行，Maya 2018 ASCII，`requires stereoCamera`，`__arthur__` 字段为空，无许可）。结构：L171-1006 控制链 whole_move → cam_pan → cam_up → arm_roll_hor → arm_roll_ver → arm_roll_zoom → zoom → tip_fix；L181-212 control_crv 上的抖动与镜头属性；L1452 噪声抖动表达式；L1739-1760 lookAt 瞄准；L1765-1769 焦距与裁剪面连接；另有 bend 变形 NURBS 环与 pointOnSurfaceInfo 组成的环形轨道。

迁移：不导入 .ma，按同一控制链独立重建摇臂摄像机（平移、升降、摇臂三轴、臂上推拉、机头、瞄准目标、焦距/裁剪面属性、噪声抖动、高级控制显隐）。未重建环形轨道和关节臂显示。已有 `camera.shake` 是独立的抖动工具，本入口的抖动只作用于摇臂内部。
