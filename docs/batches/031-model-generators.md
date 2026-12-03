# 031 建模生成器

本批重新打开 7 个此前按“超出绑定与通用工具范围”标为 decided 的建模来源。按工程规则，通用 Maya 场景操作应当实现，所以本批把它们改为生成器工具。原包路径相对于 `jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/MSTools/`。所有来源均无开放许可，本工程只读原文件，独立实现，不复制原包的模型库。

新模块：`features/model_generators.py`（曲线类生成器）、`features/model_parts.py`（法线放置与机械零件）。生成器保留构造历史或控制属性，入口返回创建的组（`changed`）和主要节点（`details`）。

## e2eb9769f1f5 braid 编织插件

- 原文件：`建模/braid 编织插件.py`（2 行启动脚本），实现在 `MST_DATA/scripts/JUM/braid.py`，249 行，界面 `braid.ui`。作者 Alexandre Jum（chokram@gmail.com），无许可声明。
- 关键行：`__makeEight` L49-74 用 3×2×3 晶格把圆压成 8 字形；`__braid` L169-218 按每圈 16 步沿路径移动 8 字形，三股取 8 字形上相位相差 1/3 的点（L204-206），半径从较大值递减到较小值（L180-211）；`__next` L76-95 用 `angleBetween` 把截面从 +Y 转到切线，随机缩放为 (1-随机)~1；`__makeMesh` L103-153 沿每股挤出圆并转多边形；“反转” L193-195 直接 `reverseCurve` 原曲线。
- 迁移（`model.braid`，`create_braid`）：8 字形改为解析式 x = R·sin a，y = R/2·sin 2a（Gerono 双纽线），三股相位差 1/3，每圈采样数可调（默认 16）。半径从半径 A 线性过渡到半径 B。截面标架改为沿曲线平行移动，避免 `angleBetween` 在转弯处翻转。管道模型用原生 `sweepMeshCreator`，收细比例为 B/A，保留历史，编辑编织曲线后模型跟随。
- 差异：反转只反转取样方向，不修改原曲线；原工具生成模型后删除曲线，这里保留曲线（隐藏）作为模型历史输入。

## af1b07502182 spiral 螺旋插件

- 原文件：`建模/spiral 螺旋插件.py`（2 行），实现在 `MST_DATA/scripts/JUM/spiral.py`，134 行。作者 Alexandre Jum，无许可声明。
- 关键行：`__makeCircle` L48-55 建 `smooth` 段的 1 次圆并绕 Y 旋转“偏移”；`__espiral` L84-106 共 smooth×循环数 步，每步把圆放到路径上并记录第 i % smooth 个 CV；勾选“反转”时倒序遍历（L90-93），螺旋旋向相反。
- 迁移（`model.spiral`，`create_spiral`）：解析计算每步角度 2πi/点数 + 偏移，点放在平行移动标架的法线/副法线平面上；随机量和原版相同；“反向旋转”对应原“反转”。增加可选管道模型（`sweepMeshCreator`）。

## 6d0d41fd27cb 加载 Wire 线缆工具

- 原文件：`建模/加载 Wire 线缆工具.py`（4 行，加载插件），实现在 `MST_DATA/plug-ins/wire.py`（205 行）与 `wiresrc/`（2513 行）。作者 Piotr Makal（`MFnPlugin(..., "Piotr Makal", "0.2")`，wire.py L51），无许可声明。
- 关键行：`wireMeshCreatorNode.py` L641-731 生成正多边形/星形、线形和图案（多个子截面按圆形或直线排列）截面；L734-973 定义截面类型、边数、内半径、图案数量/缩放/覆盖、插值方式与步数、缩放、旋转、扭转、法线属性；`wireMeshFromCurveCommand.py` L105-205 为所选曲线建节点和 mesh。
- 迁移（`model.cable`，`create_cable`）：Maya 2025 原生 `sweepMeshCreator`（sweep 插件，Autodesk 自带）与原节点属性结构相同。每条曲线一个节点：截面（圆/星形/圆角矩形/扁平带）、半径、边数、股数（patternEnable 径向排列）、单股缩放、扭转、末端缩放、长度分段（插值“起点到终点”）。按任务要求增加端点模式：按顺序选两个或多个非曲线物体时，相邻两物体枢轴之间生成 3 次曲线，中点沿 -Y 下垂指定距离（抛物线 4t(1-t)）。
- 差异：不加载原插件和菜单；自定义截面由原生节点的属性编辑器提供，表单不重复。

## 4461c8a22d2f 曲线生成毛发面片

- 原文件：`建模/曲线生成毛发面片.py`，6 行，加载 `hairStripsGen.py` 并调用 `hairStripsGen` 命令。`MST_DATA/plug-ins/hairStripsGen.py`（23 行）只注册命令，作者 Abhishek Karmakar（L10）。实际实现只有 `hairStripsGenSource.pyc`。
- 行为来源：按任务要求不反编译。行为根据命令名、插件外壳以及字节码中可见的字符串常量推断：提示“Please select Hair Curve(s) & one ScalpMesh”，使用 `closestPointOnMesh`，一条沿 Z 的 3 次基础曲线，`nonLinear` bend 的 `curvature`/`lowBound`/`highBound`，`extrude` 的 `rotation`/`scale`，`nurbsTessellate` 的 `uNumber`/`vNumber`/`polygonType`/`format`，结果组 `hairStrip_grp`。
- 迁移（`model.hair_cards`，`create_hair_cards`）：选毛发曲线，可加选一个头皮模型或在表单中载入。每条曲线在根部建 2 次截面曲线：宽度方向为切线 × 头皮法线（无头皮时用曲线标架），弯曲把中间 CV 沿法线拱起且曲线中点保持在根部。截面沿毛发曲线挤出（`extrude` 节点上 scale = 尖端缩放、rotation = 扭转），再用 `nurbsToPoly`（`nurbsTessellate` 节点，uNumber = 宽度分段+1，vNumber = 长度分段+1，四边面）转为面片，UV 为 0–1。全部保留历史。
- 差异：行为是推断的，不声称与原工具逐项一致；弯曲直接写在截面曲线上，不建 bend 变形器。

## 28ce3e29d430 TreadCreator

- 原文件：`建模/TreadCreator.mel`，1893 行。作者 Håvard Dalen（L88，Creativecrash），无许可声明。
- 关键行：界面 L4-632（最多 10 个模型、Amount、Rotate/Translate/Twist/Scale、ArrayOffset 递增、Randomize、Bank、FollowGround、Instance）；`MessureTreadDistance` L802-857 与 L1150-1160 按弧长 / 测量距离计算数量；`MakeTreadsMain` L971-1660：L1181-1202 按“第一个模型重复 N 次后依次插入其余模型”或随机选模型，L1207-1317 复制或实例、清零位移、打组，L1246-1290 在曲线上加 Rotate/Twist/Scale 等控制属性，L1323-1407 用 motionPath 附着（fractionMode、follow X、up Y、objectrotation 世界上方向），L1340-1385 建 DistanceDriven 驱动的循环行驶动画，L1402-1406 随机位置，L1410-1420 用 plusMinusAverage 合成扭转。
- 迁移（`model.curve_array`，`array_on_curve`）：多模型按选择顺序排列，顺序规则与 L1183-1191 等价，或随机；数量 0 时按弧长 /（第一个模型沿前方轴的长度 × 缩放 + 间距）。每个副本：组 + 复制/实例，清零位移、保留自身旋转缩放并叠加旋转值；组由手动建立的 motionPath 驱动（不生成关键帧），前方轴、上方轴、反转前方/上方可选，世界上方向取曲线的旋转。扭转 = 结果组 `twist` 属性 + 逐个递增 + 随机（addDoubleLinear → frontTwist）；缩放 = 基础缩放 × 结果组 `pieceScale`（multiplyDivide）。闭合曲线均分一整圈，开放曲线从起点到终点。
- 差异：DistanceDriven 行驶动画属于绑定，由第 019 批 `vehicle.track` 处理；Bank、FollowGround（实验功能）、逐轴随机旋转/平移、DisplayType/LevelOfDetail 属性未迁移，记为 partial。

## 81b037125ae2 rapidScrews1.3汉化版

- 原文件：`建模/rapidScrews1.3汉化版.py`，970 行，GBK 编码。作者 Joe Wu（im3djoe.com，文件头 L1-20），无许可声明。模型库为 `MST_DATA/scripts/samples/screws/*.abc`。
- 关键行：界面 L38-128（复制/实例/GPU 缓存、旋转与 ±90/45/30 预设、随机旋转、缩放、随机缩放、中间数量、深度、吸附）；`onPressPlace` L334-436 把库模型放到命中面上，外层按面角度对齐（`getFaceAngle` L820-836），内层设 scale、rotateY、translateY（深度）；随机旋转 0~N（L238-245），随机缩放 ±N（L187-202）；`onDragPlace` L440-720 在按下点与拖动点之间插入中间副本并投射回表面。
- 迁移（`model.place_on_components`，`place_on_components`）：选择组件（点/边/面）代替视图拖动。每个组件中心一个副本：外层组对齐法线，副本本身的 rotateY/translateY/scale 对应旋转/深度/缩放，和原版的两层结构相同。相邻两组件之间按中间数量插入副本，并用 `getClosestPointAndNormal` 吸附到表面。复制或实例两种方式。
- 差异：视图点击放置已有 `layout.place_brush`；GPU 缓存方式和 .abc 螺丝库未迁移，库模型由 `model.hardware_part` 的参数化零件代替；记为 partial。

## b1b88a1c7ca7 3DCG各种机械零件

- 原文件：`建模/3DCG各种机械零件.mel`，2103 行，GBK 编码。L1-2 致谢 Raja Kumar Surjen，声明“Free for Educational and Personal Purpose Not for Commercial”；捐赠链接指向 Jayant Bhatt（L155-159）。
- 关键行：界面 L5-150 为 84 个图标按钮；`Nut_01_Proc`~`Pipe_28_Proc`（L189-2100）结构相同：`FBXImport` 导入 `icons/3DG_Nut/Mesh/<名>.fbx`，改名 `<名>_Placed#`，按所选面数量缩放，`pointOnPolyConstraint` 吸附到第一个所选面后删除约束，冻结变换；`pivot_Low` L165-182 计算包围盒但移动枢轴的语句被注释，实际无效果。
- 迁移：贴面放置由 `model.place_on_components`（任意模型）和 `model.hardware_part`（`create_part`）实现。零件库改为 8 类参数化零件：六角螺母、方螺母、垫圈、六角螺栓、盘头螺丝、内六角圆柱头螺丝、管子、法兰管；槽型无/一字/十字/内六角。零件由 polyCylinder/polyPipe/polyCube 与 `polyCBoolOp` 组成并保留历史，输入物体隐藏在零件组下，修改其历史节点时布尔结果更新；布尔结果关闭 inheritsTransform，位置只由输入物体决定。
- 差异：FBX 资产声明禁止商用，不复制；不生成螺纹；“按所选面数缩放”改为尺寸参数。记为 partial。
