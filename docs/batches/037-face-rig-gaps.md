# 037 表情插件剩余部件（嘴唇嘴型、眼睑、脸颊鼓腮、舌头、牙齿）

## 5085df9c7437 萌芽神级表情插件（rig.face_lips、rig.face_eyelids、rig.face_cheeks、rig.face_tongue、rig.face_teeth）

- 原文件：`MSTools/绑/萌芽神级表情插件.py`（2 行）→ `MST_DATA/scripts/face/`，17 个 Python 2 / pymel 文件，共 3645 行。没有作者与许可声明，因此独立实现，只把 `lip.py` 中的驱动值和嘴型偏移作为数据记录在 `features/face_parts.py` 的 `LIP_SHAPES`、`LIP_DRIVERS`、`LIP_PRODUCTS` 中。批次 033 已实现下颌、边线曲线关节和眼球瞄准（`features/face_rig.py`）。
- 原插件每个构建函数用 `actions.find_node_by_name` 查找固定的引导名（`SelectionLipUpCurve`、`SelectionPufferJoint` 等）和其他部件生成的固定节点（`JawParent`、`JawUp`、`LipUp01Attach`、`Bulge*Distance` 等），并放到 `|FaceGroup|…` 固定路径下。本批的每个入口独立运行：引导来自表单（`components` 字段）或当前选择，跟随对象（下颌、上颌、眼球关节、嘴唇前缀）是可选参数，结果放在 `<前缀>_Rig` 下。角色约定朝向 +Z、Y 轴向上，与原插件相同。

### 嘴唇（rig.face_lips）

- `lip.py` 8-35、49-54：上下唇曲线各取 7 个点（参数 0、1/12、1/4、1/2、3/4、11/12、1），生成内部面片 `LipPolygon`。本工程用这 7 个点作为驱动点，嘴角由上下唇共用，共 12 个驱动点。驱动点层级为 FOL（下颌跟随）/ Space（Main 控制器平移）/ BASE（静止位置）/ CTL（控制器）/ SHP（嘴型）/ UPV（翻唇方向）。
- `lip.py` 112-128：每条唇 13 个毛囊关节，位置来自点曲面、旋转来自旋转曲面。本工程用两条三阶驱动曲线（7 个控制点直接连接驱动点的世界位置）和一条翻唇方向曲线；关节用 pointOnCurveInfo 取位置，加上静止时到模型边线的偏移，Y 轴瞄准方向曲线，X 轴沿切线。关节数为参数（默认 13，下唇不重复嘴角）。
- `lip.py` 129-143（zip）：第 x 个关节在嘴角 zip 从 `10/14·x` 到 `10/14·(x+2)` 时闭合到上下唇中点，左右嘴角相加。本工程按 n 个关节推广为 `range·x/(n+1)` 到 `range·(x+2)/(n+1)`，在关节位置上混合。
- `lip.py` 147-208：嘴角控制器用簇驱动靠近嘴角的点，tx、tz 权重按点在该轴上相对嘴中点与嘴角的位置计算（`get_rl_wt`），ty 权重固定 0.6、0.2。本工程相同；右嘴角控制器在 X 方向镜像。
- `lip.py` 231-247、272-281：嘴角在 JawTwist 与 JawParent 之间按 follow 属性（-5 到 5）混合，上唇跟随 JawUp，下唇跟随 JawParent，Main 控制器跟随两者平均。本工程改为 `jawFollow`（0 到 1，默认 0.5），上下唇分别跟随表单中的上颌、下颌节点。原版的 smooth 属性和“开口时嘴角向内收”（236-238 的驱动关键帧）未单独实现，可用嘴角控制器和 MdIn 类嘴型补偿。
- `lip.py` 311-420（驱动关系）：嘴型面板 Shape（中心）、Up、Dn（Y 镜像）、Lf、Rt（X 镜像），平移限制 ±10（Up、Dn 的 ty 为 0 到 10）。`set_lip_sdk` 为每个驱动建立 0 → ±10 对应权重 0 → 1 的线性驱动关键帧，同一嘴型的多个驱动先相加再在 0 到 1 截断。413-420 的 UpRt、UpLf、DnRt、DnLf 为 `淡出(tx) × ty / 10`。本工程用 remapValue（输入上限连接 `driveRange` 或其负值）、plusMinusAverage 和 clamp 实现同样的数值关系，驱动表完整记录在 `LIP_DRIVERS`、`LIP_PRODUCTS`。`driveRange` 默认取表单的驱动范围（原值 10），之后可在 Shape_CTRL 上修改；面板的平移限制按构建时的范围设置。
- `lip.py` 456-604（嘴型数据）：每个嘴型给出 14 个点（上唇 7 点、下唇 7 点）的 u（曲面 U 偏移，1 个单位为嘴宽的 1/4）、v（1 个单位为鼻子到嘴角的高度）、前后偏移（单位同 v）和翻唇角度。本工程把这些值乘以对应单位写入每个驱动点 SHP 节点的 blendWeighted 输入（权重连接 `<前缀>_Shapes` 上的 24 个属性），角度为绕嘴唇切线（X 轴）的旋转。高度单位默认为嘴宽的一半（表单 `shape_height` 可指定），原版取鼻子引导点的高度。原数据中 LfDnE 的 0.08、0.08 与其他三个 E 嘴型不对称，按原值保留。
- 差异：原版把嘴型做成内部面片的 blendShape，再通过蒙皮面片和预设权重传到关节；本工程直接作用在驱动点上，结果是关节运动，不生成中间面片与权重。

### 眼睑（rig.face_eyelids）

- `eye.py` 44-72：在上下眼睑曲线之间放样，中间曲线按到眼球中心的距离修正为球面。`eye.py` 225-261：眼睑关节由毛囊沿曲面 U 方向移动，U 值由三个控制器经曲线插值得到。本工程用等价的球面方案：上下眼睑在同一比例位置的两个点与眼球中心确定一个旋转平面，各生成一个绕中心旋转的关节，rotateX 为 0 时位于原边线，旋转到对方时闭合。表单输入为上下眼睑边线（或一圈环形边）和眼球。
- `eye.py` 183-222：每侧上下眼睑各有 Ot、Md、In 三个控制器（位于 1/4、1/2、3/4 处）。本工程相同，控制器的 ty（球面弧长）按位置线性插值换算为旋转角度。
- blink：原版没有 blink 属性，闭眼靠移动上下 Md 控制器。本工程按要求加入 `blink` 与 `blinkHeight`：上眼睑转过 `blink × blinkHeight × 夹角`，下眼睑转过 `blink × (1 − blinkHeight) × 夹角`，默认 blinkHeight 0.7。
- `eye.py` 264-284（碰撞）：上下 U 值交叉时都取平均。本工程在两者角度之和超过夹角时各退回超出量的一半，结果相同。
- `eye.py` 489-503（眼睑跟随眼球，eyeFollow 默认 0.3）：本工程在载入眼球关节时加入 `eyeFollow`，把眼球关节的 rotateX 按比例加到上下眼睑。
- 同时生成随关节移动的上下眼睑曲线（模板显示）。`eye.py` 320-406 的眼眶外圈 8 个控制器与 `rig.face_curve_joints` 处理外圈环形边的结果相同，不另建入口。

### 脸颊与鼓腮（rig.face_cheeks）

- `jaw.py` 45-79（`check.py` 7-41 为同一函数的旧副本）：鼓腮点镜像到两侧，偏移组跟随 JawUp 与 JawParent 的平均，控制器平移旋转驱动关节。`check.py` 78-133：脸颊 Ot、Md、In 三个点的同类控制器，Md 跟随 Bulge 关节上移。`bulge.py` 38-128：嘴角附近的控制器跟随嘴角（follow 默认 0.8）并按位移距离向外推（volume 默认 0.4，鼓腮 0.2）。
- 本工程合并为一个入口：每个所选顶点（沿顶点法线）或定位器生成一个控制器与关节，可镜像；`puff` 属性沿法线鼓起；填写嘴唇前缀时，按同侧嘴角的位移跟随（`follow`）并按位移距离鼓起（`volume`），嘴角位移取 rig.face_lips 的 `<前缀>_L_CTL` / `_R_CTL`。原版的 Bulge 曲面、预设权重和只向上跟随的限制不迁移。

### 舌头（rig.face_tongue）

- `jaw.py` 82-125：上下两条舌头轮廓曲线从后往前取中线，X 归零，均匀生成 10 节关节（xyz / yup 朝向，末节朝向与父节相同），每节一个 FK 控制器，根部跟随 JawParent。本工程接受一段边线、一到两条曲线或按顺序选择的定位器，关节数为参数，X 归零为可选项。

### 牙齿（rig.face_teeth）

- `jaw.py` 8-27、176-177：上牙控制器跟随 JawUp，下牙跟随 JawParent，关节由控制器父子约束。本工程的上下牙引导为表单中的组件（取平均位置）或按顺序选择的两个定位器，跟随节点为可选参数。

### 不迁移的部分

- `face/weights/*.json`（14 个文件）：扁平的权重列表，按原插件生成的面片顶点顺序和固定的影响对象顺序展开（例如 `LipPolygon.json` 448 项 = 56 个顶点 × 8 个影响，`LipUpSurface.json` 98 项 = 14 个控制点 × 7 个影响），由 `weight.load_weight` 直接写入同名 skinCluster。只在原插件自己生成的拓扑上有意义，本工程的部件不生成这些中间面片。模型蒙皮使用已有的 weight.* / skin.* 工具。
- `targes.py`：把合并的 U/E 嘴型拆为左右两半。本实现的 U/E 嘴型本来按左右分开，不需要。
- `ui.py` 图片按钮界面、`actions.update_second` / `update_vis` 次级控制器显示、`perseus.py`（另一套控制器编辑辅助）：界面与显示辅助。

### 对 batch 033 代码的修改

- `face_rig._guide_curves`：环形边转曲线后原来用 detachCurve 在最左、最右点断开。曲线接缝不在这两点时会得到三段，取前两段会出错（本批的球体嘴唇环出现）。现在按原版 `selection.py` 46-68 的做法，从最左点出发沿点列表分为上下两段再建曲线。rig.face_curve_joints 的行为不变，batch033 验证通过。
- `xform -worldSpace -matrix` 设置有父节点的变换时，Maya 重做会把世界值写成本地值。本模块用 `_place`（通过 setAttr 写本地通道）重新放置控制器偏移组和旋转框架，撤销后重做的结果正确。`mixamo_rig._control` 仍有此问题（影响 rig.mixamo、rig.face_jaw、rig.eye_aim 的重做），本批未修改该文件。
