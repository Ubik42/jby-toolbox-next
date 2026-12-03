# 034 生成器补缺

本批补齐第 031 批留下的三个 partial 来源，不新增工具 id，只扩展 `features/model_generators.py` 的 `array_on_curve` 与 `features/model_parts.py` 的 `place_on_components`。新参数都有默认值，默认值下的行为与第 031 批相同（随机数只在新随机量不为 0 时抽取，不改变已有种子的结果）。原包路径相对于 `jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/MSTools/`。三个来源均无开放许可，本工程只读原文件，独立实现。

## 28ce3e29d430 TreadCreator

- 原文件：`建模/TreadCreator.mel`，1893 行，作者 Håvard Dalen。
- 关键行：
  - Bank：界面 L302-307（开关、Val、Lim，默认 1 与 90）；L1271-1276 把 BankScale/BankAngle 加到控制曲线；L1323-1325 `pathAnimation -bank -bs -bt`；L1525-1529 把曲线属性连到每个 motionPath 的 bankScale/bankLimit。
  - 逐轴随机旋转/平移：界面 L457-491（每轴开关与最小/最大值，旋转默认 ±180，平移默认 ±5）；L1457-1500 用 plusMinusAverage 把 RotateX/Y/Z + 递增 + 随机值连到 `_GEO.rotate`；L1612-1657 把 TranslateX/Y/Z + 随机值写到 `_GEO`（贴地时写到 followGround 组）。
  - FollowGround：界面 L583-600（载入地面、FollowNormal、Enable）；L1565-1610 每个副本建定位器，geometryConstraint 到地面，transformLimits 把局部 X/Z 锁为 0（L1585-1586），FollowNormal 时 normalConstraint（L1589-1600），副本放到定位器下；L1711-1719 逐帧拖动 60 帧“校准”约束。
  - DisplayType/LevelOfDetail：L1284-1290 在控制曲线上加枚举属性；L1686-1691 连到结果组的 overrideDisplayType/overrideLevelOfDetail，显示类型默认设为 Reference。
- 迁移（`model.curve_array`）：
  - `bank`、`bank_scale`、`bank_limit`：结果组上加 bankScale、bankLimit 属性，连到每个 motionPath，motionPath.bank 打开。
  - `translate_x/y/z`、`random_rotate_x/y/z`、`random_translate_x/y/z`：写在副本自身的 translate/rotate 上（随机值每个副本一次）。
  - `ground`、`follow_normal`：每个副本组下加一个 `_ground` 节点，副本放在它下面。`decomposeMatrix`（副本组世界位置）→ `closestPointOnMesh`（地面 worldMesh）→ `pointMatrixMult`（转回副本组空间），只取上方轴分量连到 `_ground` 的平移。结果与原版“最近点 + 锁定另外两轴”相同，但不依赖约束的迭代，不需要 60 帧校准；地面移动或编辑后实时跟随。`follow_normal` 用 normalConstraint，目标轴为上方轴，worldUp 取副本组旋转，前方轴保持沿路径。
  - `display_type`、`level_of_detail`：结果组上的 displayType（Normal/Template/Reference）、levelOfDetail（Full/BoundingBox）枚举属性，连到组的绘制覆盖。
- 差异：控制属性放在结果组上，不复制路径曲线；逐轴随机用对称 ± 范围，不单独设最小/最大值；显示类型默认 normal（原版默认 Reference，会让副本不可选，由用户在表单中选择）；贴地时平移偏移加在副本上而不是贴地组上，即偏移在贴地之后生效。DistanceDriven 行驶动画仍由 `vehicle.track` 处理。状态改为 full。

## 81b037125ae2 rapidScrews1.3汉化版

- 原文件：`建模/rapidScrews1.3汉化版.py`，970 行，GBK 编码，作者 Joe Wu。
- 关键行：L54 导入方式单选（网格 / 实例化 / GPU 缓存）；L766-780 `runIt` 中 GPU 方式 `createNode('gpuCache')` 并把 `cacheFileName` 指向库里的 .abc，放在 `<名>_offset` 组下，网格方式用 `AbcImport`；L606-611 投射时 GPU 副本没有 mesh shape，跳过自身检测；L376-394 后续副本复制该组。
- 迁移（`model.place_on_components`，`mode='gpu_cache'`，新参数 `cache_dir`）：使用 Maya 自带 gpuCache 插件。放置模型是多边形时，复制一份、清零变换后用 `gpuCache` 命令导出为 `<名>.abc`（重名时加序号，不覆盖已有文件），与原库模型一样以原点和 +Y 为基准；缓存目录留空时用工程的 alembicCache 规则（cache/alembic）。放置模型也可以直接填 .abc 路径，代替原包的库文件。每个放置点：外层组对齐法线，内层是带 gpuCache shape 的 transform，rotateY/translateY/scale 与复制方式相同。
- 原包 .abc 螺丝库是作者资产，决定不迁移，由 `model.hardware_part` 参数化零件代替（在原点生成零件后载入为放置模型即可用 GPU 缓存方式）。状态改为 full，说明写在 note 中。
- 差异：撤销不会删除已导出的 .abc 文件。

## b1b88a1c7ca7 3DCG各种机械零件

- 原文件：`建模/3DCG各种机械零件.mel`，2103 行，GBK 编码。L1-2 声明“Free for Educational and Personal Purpose Not for Commercial”。
- 复核：84 个 `*_Proc`（如 `Nut_01_Proc` L189-207）只做四件事：`FBXImport` 资产、改名、`scale -r size($sel_faces)`（`ls -sl` 不展开，数的是选择项而非面数）、`pointOnPolyConstraint` 吸附第一个所选组件后删除约束并冻结变换。`pivot_Low` L165-182 中移动枢轴的语句被注释，无效果。
- 结论：非资产逻辑（贴面放置）已由 `model.place_on_components` 与 `model.hardware_part` 覆盖；任何 FBX 可用 Maya 自带导入后作为放置模型。按选择项数量缩放是选择方式的副作用，改为尺寸/缩放参数。84 个 FBX 资产声明禁止商用，资产库不迁移。本批不改代码，状态改为 full，note 说明资产库未迁移。
