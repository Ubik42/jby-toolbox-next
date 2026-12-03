# 022 杂项工具

原包根目录：`jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/`。MEL 文件为 GBK 编码。全部来源没有开放许可，本批独立实现。

实现模块：

- `features/scene_names.py`：重名节点、命名空间。
- `features/misc_utilities.py`：曲线锁定、石头、序列输出、属性顺序、随机摆放、随机选择、通道状态、显示切换、远距离平滑修复、重合面、工程目录。
- `features/scene_security.py`：普天同庆病毒检查。
- `features/texture_rename.py`：贴图重命名。

验证：`validation/batch022-misc-utilities.py`，Maya 2025 mayapy，`PASSED 61`。

## 4893cc7c8ba2 搞定重名的物体和未知节点

`MSTools/杂项/搞定重名的物体和未知节点.mel`，265 行。`rejiggerName_pro`（L95-207）对 `ls` 结果中带 `|` 的节点（短名称不唯一）改名；`sortName_pro`（L74-92）先处理层级深的节点；名称去掉末尾数字后加 `#`（L144-146），形节点用“父物体名 + Shape#”（L135-141）。`detectionOfTheSameNameMain`（L209-255）依次处理变换节点、形节点和其他节点。`deleteUknownNodes`（L256-262）删除全部 unknown 节点。

迁移：`name.fix_duplicates`。按 UUID 去重（实例只处理一次），从深到浅改名，自己计算不冲突的编号，命名空间保留。引用和锁定节点跳过并报告。原工具失败后的“二次改名”（L169-186）不再需要，因为新名称在改名前已确定唯一。未知节点部分复用已有 `scene.remove_unknown`，不重复实现。

## 8f263c00a2ac 一键去掉空间名字

`MSTools/杂项/一键去掉空间名字.mel`，39 行。`jgRemoveAllNamespaces`（L3-17）把每个节点改名为最后一个 `:` 之后的部分，错误由 `catch` 忽略（界面提示“报错属于正常现象”）。

迁移：`name.remove_namespaces`。从最深一层开始用 `namespace -removeNamespace -mergeNamespaceWithRoot` 合并命名空间，名称冲突由 Maya 加编号，命名空间本身也被删除。含引用或锁定节点的命名空间及其父命名空间保留并报告。合并可撤销。

## c69d929eaf8a 将物体锁定在曲线上

`MSTools/杂项/将物体锁定在曲线上.mel`，334 行。`Curve_locked_execute_pro`（L153-226）：骨骼模式创建 N 个骨骼并成组（L180-188）；自定义物体模式按选择顺序使用物体，可先用 `Curve_locked_transferGroup_pro`（L250-278）把位移旋转转移到新组；可选创建方块控制器（L228-239 的 17 点曲线），物体以无偏移的点约束或父子约束跟随控制器（L203-219）。`Curve_locked_parameter_pro`（L293-315）：1 个取 0.5，2 个取 0.3333/0.6666，3 个以上均分。`Curve_locked_lockedLink_pro`（L317-332）用 `pointOnCurve -ch on -top 1` 并把 position 连接到 translate。

迁移：`curve.lock_objects`。总组建在世界下且轴心在原点，保证世界坐标直接驱动 translate。曲线显式连接 `worldSpace[0]`。物体位移锁定或已有输入时拒绝（可改用“为物体创建组”）。

## 50d0fb308b88 快速打开工程目录

`MSTools/杂项/快速打开工程目录.mel`，64 行。窗口为工程根目录、`images\tmp` 和每个子目录各建一个按钮（L10-28），按钮执行 `system("load <目录>")`（L63）。`cx_currentProjectFolderList`（L33-56）列出子目录。

迁移：`file.open_project_folder`。按钮列表改为“子目录”参数，结果中列出全部子目录，`os.startfile` 打开目录。无场景写入，不建撤销组。

## 21689bfbd872 普天同庆查杀工具

`MSTools/杂项/普天同庆查杀工具.py`，703 行，HolyPipe 红鲸影视，版本 20200623.0，Python 2。核心规则：`IsHaveKeyword`（L231-243）的 8 个特征字符串；`DoScanFile`（L160-229）在 .ma 文件中找到 `createNode script -n "` 段落，段落到下一个 `createNode`/`select`/`connectAttr` 行为止（L178），含特征字符串或同时含 fopen、fprint、fclose（L182-195）判定为感染；修复时先复制为 `.putiantongqing` 备份（L199-204），再删除段落行（L206-211）。`ScanFilesFromFolder`（L78-158）递归扫描并用日志断点续扫；界面（L276 之后）支持拖入文件和递归加入引用文件（L391-446）。原工具只处理磁盘上的 .ma 文件，不读取用户脚本目录。

迁移为三个入口，默认都只报告：

- `security.scan_scene_scripts`：用同一规则检查当前场景 scriptNode 的名称和 before/after 脚本；`remove=True` 时解锁并删除（可撤销），引用中的节点只报告。
- `security.scan_user_scripts`：检查 Maya 用户脚本目录中 .mel/.py 文件是否含特征字符串（不使用 fopen/fprint/fclose 组合，因为普通脚本也会读写文件）；`quarantine=True` 时把文件改名为 `*.ubik_quarantine`，不删除。
- `security.scan_ma_files`：批量扫描 .ma 文件；`fix=True` 时先备份为 `.putiantongqing` 再修复。

差异：原工具在文件被判定感染后删除该文件中所有 script 段落（包括正常的 uiConfigurationScriptNode），本工程只删除被判定感染的段落。断点续扫日志、引用文件递归加入列表和 Qt 界面未迁移。文件操作没有场景写入，不建撤销组。

## c7e6ae57d9c6 石头生成工具

`MSTools/杂项/石头生成工具.mel`，624 行，Rock Generator 2.5，Terry Stoeger，Copyright (C) 1998-1999 Alias|Wavefront（仅授权其许可用户）。`bolderGen`（L79-225）：随机 4-10 边、半径 1.5-3 的平面挤出成柱，三角化后用软体粒子表达式 `sphrand` 扰动（L130-143），低精度平滑一次，高精度平滑两次加二次扰动（L148-177），随机缩放、shearXY、XZ 分布和 Y 旋转（L183-208），最后整组缩放并冻结（L218-221）。`crystalGen`（L230-319）：六边形底面，前 5 个点随机外扩，挤出柱身和尖顶，扰动肩部点，随机 X/Z 倾斜 ±85°。`stalagGen`（L324-449）：若干逐级收缩的锥柱，polyBoolOp 合并后扰动、平滑、缩放。

迁移：`mesh.rock`。用 `polyCylinder` 按“各圈缩放与高度”构造柱体，软体表达式改为直接的顶点随机偏移（同为球内随机），石笋的布尔合并改为 `polyUnite`（布尔运算在原工具中也经常失败，L403-408）。新增随机种子参数。

## fb7f0f304360 输出模型序列工具

`animate8/杂项/输出模型序列工具.mel`，82 行。`gtoutputobjsequencemodel`（L49-80）由路径扩展名决定格式（L60-67），对每个所选物体逐帧 `currentTime` 并 `file -es` 导出到 “路径名 + 选择序号 + . + 帧号 + . + 扩展名”（L71-77）。

迁移：`file.export_sequence`。目录、文件名和格式分开填写，文件名规则相同。按需加载 objExport/fbxmaya。已有文件默认拒绝覆盖。执行后恢复当前帧和选择。

## 3e924dca6772 属性移动工具

`animate8/杂项/属性移动工具.mel`，75 行。`gtMoveUpDnAttrsProc`（L33-73）利用 `deleteAttr` 后 `undo` 会把属性重建到列表末尾的特性：上移时把前一个属性和其后全部属性依次推到末尾（L53-61），下移时把自身和后面的属性推到末尾（L62-70）。

迁移：`attribute.move_user`。同样使用 deleteAttr+undo，先计算目标顺序，再从第一个变化位置起依次推到末尾，多个属性作为一组移动。只处理顶层自定义属性，锁定属性拒绝。实测该机制在撤销块内有效，值、关键帧和连接保留，但 Maya 不记录顺序，用户撤销不会恢复顺序；工具提示中写明需要反向再执行一次。

## 968c98395a69 随机摆放物体工具

`animate8/杂项/随机摆放物体工具.mel`，189 行。三个面板分别对位移（`gtRand` L95-119）、旋转（`gtRandR` L121-147）、缩放（`gtRandS` L149-186）的勾选轴设置 `rand(min,max)`；缩放的“等比”对三个轴使用同一值（L178-185）。

迁移：`transform.randomize`，通道作为参数，等比选项对任意通道可用，新增随机种子。锁定或有输入的通道在写入前拒绝。

## 333d11363e84 随机选择

`MSTools/杂项/随机选择.py`，92 行。`sel_Bfb`（L6-14）按百分比、`sel_num`（L16-23）按个数从展开后的选择中 `random.sample`；随机数不小于选择数时警告并退出（L10-12）。自动模式（L25-42）用 SelectionChanged scriptJob 在每次选择变化后再次随机。

迁移：`select.random`，手动模式完整迁移，随机个数需在 1 到选择数减 1 之间。自动模式未迁移：它对每次新选择立即再随机，属于实时界面行为，用户可在选择后执行一次工具得到同样结果。

## 314d7b7b7139 通道盒属性编辑工具

`animate8/杂项/通道盒属性编辑工具.mel`，113 行。`gtAttrConAct`（L60-111）对所选或全部子物体（`select -hi`，L84-87）中类型为 joint、transform、ikHandle 的节点（L91），按勾选组设置位移、旋转、缩放、显示通道的 keyable 与 lock（L93-108）。

迁移：`attribute.channel_flags`。每组用一个选项表示“不修改/可设关键帧/可设关键帧并锁定/隐藏/隐藏并锁定”。与已有 `kk.set_channels`（只做锁定并隐藏或解锁并显示）不同，保留可设关键帧但锁定的组合，因此单独实现。引用和锁定节点跳过并报告。

## ce04f31bc47c 显示物体工具

`animate8/杂项/显示物体工具.mel`，79 行。`gtVisbleAndLockProc`（L43-77）对所选物体或其形节点：解锁 visibility，取反，按选项重新锁定。

迁移：`attribute.toggle_visibility`。显示属性有输入连接时拒绝。

## 10f686198a81 修复模型过远出错

`MSTools/杂项/修复模型过远出错.mel`，76 行。`smooth_fix`（L2-60）：把直接上游 polySmoothFace 的 divisions 设为 0（L9-16）；复制模型为 `*_fix` 并解锁 TRS（L19-29）；隐藏原模型（L32）；记录原模型 vtx[0] 世界坐标（L38），复制体的顶点反向移动到原点附近（`duplicate` 后选择是复制体，L40-43），再把复制体变换节点正向移动同样距离（L48）；`CreateWrap` 让复制体包裹跟随原模型（L50-55）。目的是让平滑在接近原点的局部坐标中计算，避免浮点精度造成的凹凸。

迁移：`mesh.fix_far_smooth`。`CreateWrap` 运行时命令改为直接创建 wrap 节点：复制一份隐藏的 `*_fixBase` 作为基础模型，dropoff/smoothness/inflType 属性放在基础模型上，不修改原模型的属性。复制体删除中间形节点和子物体。引用或锁定的原模型拒绝。

## df0fd38479f5 查找模型相同的面

`MSTools/杂项/查找模型相同的面.py`，23 行。用 API 1 的 `MItMeshPolygon` 遍历第一个所选模型，面中心四舍五入到 4 位后打包为键（L13-14），重复出现的面加入选择（L16-23）。

迁移：`mesh.select_duplicate_faces`，改用 `maya.api.OpenMaya`，支持多个模型，小数位可调。

## ce24eaf48260 rename_shader_textures

`MSTools/杂项/rename_shader_textures.py`，985 行，小静 v1.09。从所选模型找到 shadingEngine（L658-669），递归找上游 file 节点（L685-697）；`get_filenode_link_shader`（L751-764）向下游查找材质类型节点并取连接属性，可经过 bump2d 等中间节点；属性到名称映射默认 baseColor→BaseColor 等（L306-311）；新名称为列表项用 `_` 连接、`Attr` 替换为映射名、保留原扩展名（L592-597，L778-787）。执行前检查映射缺失（L849-855）、新文件覆盖旧文件或已存在（L857-893）、新名称重复（L895-904）；`set_filenode`（L906-922）设置 ignoreColorSpaceFileRules，复制文件（UDIM 复制全部贴图块，L812-837），并把 fileTextureName 指向新文件。预设保存在“我的文档”的 JSON 文件中（L288-312），窗口标题联网检查版本（L471-478）。

迁移：`file.rename_textures`。命名列表改为模板文本（如 `Project_Char_Part_Attr`），映射与材质类型为文本参数；默认映射增加 `color=BaseColor`，材质类型增加 `standardSurface`（Maya 2025 默认材质）。只从 shadingEngine 的 surface/volume/displacement 输入向上游查找。UDIM 路径含 `<UDIM>` 时保留该标记。新增“只预览”选项。原文件保留；撤销恢复节点路径，但不删除复制出的文件。表格内改节点名和路径（L794-808）由 `name.rename` 和 Maya 属性编辑器代替；JSON 预设、联网版本检查和博客链接未迁移。
