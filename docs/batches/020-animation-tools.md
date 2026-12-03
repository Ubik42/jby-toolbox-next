# 020 动画工具（animation-tools）

原包根目录：`jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/`。Animate8 文件为 GBK 编码。新模块：

- `features/procedural_animation.py`：时间包裹、随机表达式、延迟表达式、中间帧、摄像机抖动。
- `features/mirror_animation.py`：左右配对、镜像拷贝、控制器形状镜像。
- `features/mesh_animation_bake.py`：中间帧混合变形烘焙、顶点关键帧烘焙。
- `features/ghosting.py`：动画残影。
- `features/viewport_info.py`：HUD 信息、姿态工具架按钮。

许可：Animate8 文件头只写“仅供学习研究，未经授权请勿商用”；tweenMachine、bhGhost、pose2shelf 文件内没有许可证文字；Camera Shaker 写明 All rights reserved。全部按读取的行为独立实现，不复制原代码。

## 50b3b24e43d2 镜像角色动画曲线工具

`animate8/动画/镜像角色动画曲线工具.mel`，1393 行。配对用 `gtAnimCuvreMirrorConnetAttr`（long）属性从输出连到输入（148–171 手动、173–235 按名称替换）。237–494 行选择输出、输入、未匹配物体。496–1268 行 `gtAnimCurveDoProcA`：方式 1 拷贝当前值，方式 2 `copyKey/pasteKey` 拷贝动画曲线，再用 `scaleKey -valueScale -1` 或乘 -1 反向所选通道。方式 3（驱动关键帧，520–1023 行）在窗口中没有按钮（82 行只有两个单选项），不迁移。1271–1391 行复制配对物体，三轴缩放 -1 后冻结，替换所选控制器形状，按 `_l`/`_r` 设颜色 22/13。

迁移：`animation.mirror_pair`、`animation.mirror_select`、`animation.mirror_copy`、`animation.mirror_shape`。沿用原属性名，旧场景的配对可以直接使用。差异：曲线方式直接复制动画曲线节点并替换配对物体的已有曲线；同时选择配对两侧时拒绝（原版会来回覆盖）；被非关键帧节点控制的通道跳过并列出；形状镜像在局部坐标对控制点取反，颜色改为可选索引。

## 010038714180 tweenMachine

`MSTools/动画/tweenMachine.py`，1182 行，作者 Justin S Barrett，版本 3.0.0 b1c，文件内无许可证文字（Python 2，`urllib2`）。核心是 102–192 行 `tween(bias)`：取前后关键帧，数值按比例插值，入切线取前一帧出切线、出切线取后一帧入切线，任一侧为 fixed 时用全局默认，后一帧 step 时保持 step；可选特殊刻度。其余 198–1182 行为窗口、按钮组、选择集 XML 数据和联网更新检查。

迁移：`animation.tween_key`（按比例生成中间帧）。比例 0–100，允许 -100–200 过冲；可指定时间和通道。滑块与数据管理界面不迁移。

## 5edc74ecc2ca pose2Shelf

`MSTools/动画/pose2Shelf.mel`，203 行，Erick Miller（Highend3d，2002）。87–136 行把所选物体可设关键帧属性写成 `catch(setAttr …)` 工具架按钮；141–182 行写成选择命令按钮。

迁移：`pose.to_shelf`，按钮命令改为 Python，属性使用完整路径，失败的属性跳过。命令文本由 `build_pose_command` / `build_selection_command` 生成，批处理验证执行这些文本。工具架需要图形界面。

## 4c7c22d79c60 时间包裹工具

`animate8/动画/时间包裹工具.mel`，80 行。41–77 行创建 0→0、100→100 线性 `animCurveTT`，连接到所选物体或全场景 `animCurveTL/TA/TU` 的 `input`，并用定位器 tx 显示。

迁移：`animation.time_warp`。范围默认播放范围；时间曲线前后线性延伸（原版为常量，0–100 外动画会停住）；时间输入已有连接的曲线拒绝；定位器改用 time 类型属性 `warpedTime`。

## 7e2e85a16821 随机表达式动画工具

`animate8/动画/随机表达式动画工具.mel`，382 行。12–343 行：第一个所选物体添加频率、振幅属性，对每个所选物体的所选通道写 `noise(time*f*rF)*a*rA` 表达式（缩放为 `(… + a)*scl`，162–166 行），已有输入的通道跳过。

迁移：`animation.noise_expression`，沿用原属性名；表达式直接引用属性（原版用 `getAttr` 字符串）；增加随机种子。

## 029a393016bf / cffc628a75ff 缩放、位移延迟表达式工具

`animate8/动画/缩放延迟表达式工具.mel` 129 行（56–126），`位移延迟表达式工具.mel` 138 行（57–136）。第一个物体为驱动，其余按顺序各建一个枢轴在物体上的父组，表达式用 `getAttr -t (time - delay*i)` 读取驱动的 scale 或 translate；位移版的延迟为 `delay*(i + i*i*bias)`（98–104 行）。`condition` 节点由开关属性驱动所有表达式的 `nodeState`。

迁移：合并为 `animation.delay_expression`（`channel` 选择位移或缩放），表达式使用 `frame` 代替整数 `currentTime`。

## 5022e79cff65 物体动画烘培工具

`animate8/动画/物体动画烘培工具.mel`，250 行。39–121 行 `gtBakeGeoProc`：开始帧副本为基础，结束帧形状为目标，中间每帧为该目标的中间帧（权重保留三位小数，超过 999 帧按步长），权重 0→1 线性关键帧。124–247 行 `gtBakeClothProc`：每帧一个目标，关键帧 0/1/0。

迁移：前者为 `animation.inbetween_shape_bake`；后者与已有 `animation.deformer_sequence` 相同，复用。原版“烘焙数量”生成多份副本，重复执行即可。

## 7f35172f6d41 模型顶点烘焙关键帧工具

`animate8/动画/模型顶点烘焙关键帧工具.mel`，76 行。27–73 行复制模型，每帧逐个顶点 `xform` 到来源世界位置并 `SetKey`。

迁移：`animation.vertex_bake`。副本为无历史、零变换的世界形状，每帧一次性写入 `pnts` 偏移并一次设置关键帧；逐帧检查拓扑。

## f24768b1cc19 摄像机抖动工具

`MSTools/动画/摄像机抖动工具.mel`，355 行，Rob Skiena 2010，All rights reserved。108–303 行：`CamShaker_CON > Top > Mid > Low` 定位器层级，转移或删除摄像机位移旋转动画，摄像机作为 Low 子物体或被约束，控制器九个属性，`dnoise` 表达式驱动 Mid 的旋转与 XY 位移。

迁移：`camera.shake`。层级与通道布局相同，节点名带摄像机名（原版固定名，只能有一套）；动画转移改为直接改接曲线；噪波表达式独立编写；初始强度、频率、振幅可在表单设置（原版均为 0）。

## 89c652a1ec6b HUD信息设置工具

`MSTools/动画/HUD信息设置工具.mel`，264 行。118–217 行创建作者、场景、日期、镜头号、状态、当前帧 HUD；233–261 行移除。

迁移：`scene.hud_info`，HUD 名统一前缀 `ubikHud`，用 `nextFreeBlock` 避免占用块冲突；场景行显示文件名（原版误用 `file -q -namespace`）；日期在时间变化时刷新。HUD 不是场景数据，不进入撤销，需要图形界面。

## 780d5481508e BH动画残影神器

`MSTools/动画/BH动画残影神器.mel`，1302 行，bhGhost 1.32，Brian Horgan。356–414 行确定帧（当前、时间滑块范围、所选控制器的关键帧）；417–831 行复制网格、按 `ghostSet` 保留面、解锁变换、合并、可选平滑、删历史、放入隐藏组、连接 `pfxToon`（A/B 两种颜色）；293–353 行全部/当前帧删除；833–1057 行线宽、颜色、显示；199–243 行播放时隐藏层；1206–1261 行跟踪球；1263–1289 行全部可见蒙皮模型。

迁移：`animation.ghost_create`、`animation.ghost_clear`、`animation.ghost_display`、`animation.ghost_tracker`。网格列表改为当前选择或“全部可见蒙皮模型”；面集合名可指定；同帧重新生成时替换；当前帧删除直接删节点（原版缩放为 0）；一次最多 500 个残影。`bhGhostShelf` 由 `pose.to_shelf` 选择方式代替；`bh_multiples` 只服务于另一个 bhMultiples 工具，不迁移。
