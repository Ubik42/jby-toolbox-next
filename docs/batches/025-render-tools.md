# 025 渲染工具

本批处理 18 个渲染与贴图来源。本机 Maya 2025 可以加载宿主自带的 Arnold（mtoa 5.4.8.2，`C:/Program Files/Autodesk/plug-ins/mtoa.mll`）。`redshift4maya` 不在 `MAYA_PLUG_IN_PATH` 中，无法加载。因此 Arnold 操作已实现并验证；只依赖 Redshift 的部分写为 decided。新代码位于 `features/render_tools.py`、`features/texture_paths.py`、`features/light_array.py` 和 `features/scene_diagnosis.py`。路径相对于 `resource/tools/`。

## 测试渲染工具（a6d6c41bd7c1）

`animate8/渲染/测试渲染工具.mel`，145 行，作者为老船（animate8.com），声明仅供学习。`gtautoLights`（10-34）隐藏未选择的灯光，执行 `renderIntoNewWindow`，然后恢复显示。`gtsmartMaterial`（37-67）和 `gtsmartNoMaterial`（69-100）对全部材质的 16 个颜色或法线属性执行 `shadingConnection -cs`，然后渲染整帧或区域，最后全部恢复。

迁移为 `render.solo_lights` 和 `render.texture_switch`，渲染方式作为参数：不渲染时保留修改，渲染时在完成后恢复。属性表加入了 aiStandardSurface 的常用输入，并且只处理有输入连接的属性。Maya 不把 `shadingConnection` 记入撤销，所以用“贴图参与渲染”选项恢复。

## 灯光创建工具（a89a66ca656a）

`animate8/渲染/灯光创建工具.mel`，891 行。原工具创建一个球形、平面或圆柱 NURBS 载体（682、813、574 行），复制灯光到控制点，球形和圆柱用临时 aimConstraint 让灯光朝向中心（647、779 行），然后把灯光设为载体子物体。`gtConnectLight`（157-548）按灯光类型在载体上添加颜色、强度（3/灯光数）、阴影和深度贴图属性，并连接到全部灯光形状。区域光和体积光还有 `lightScale` 驱动缩放（391-399）。`gtLightRendering`（141-155）关闭载体的渲染属性。

迁移为 `light.array`。原代码按固定索引循环控制点，圆柱循环上限超出实际控制点数量（575 行）。新代码读取不重复的控制点世界位置；球形不含下半球时只保留 y ≥ 0 的点。控制属性只为灯光形状实际拥有的属性创建。载体名称从 `SkyLihgts` 改为 `SkyLights`。非区域光不再执行冻结缩放。

## 烘焙法线贴图工具（98b7b56049b6）

`animate8/渲染/烘焙法线贴图工具.mel`，483 行。`gtNormTextureMake`（116-480）有三个选项。选项 1（130-364）按面数区分高低模，建立 samplerInfo→vectorProduct（`perspShape.worldMatrix`）→setRange 的相机法线网络，用 `convertSolidTx` 把高模自身法线烘焙到它的 UV，然后在低模材质 normalCamera 上接 file→setRange→vectorProduct。选项 2（366-428）只建立接回网络，选项 3（432-479）删除该网络。

迁移为 `texture.bake_normal`、`texture.connect_normal`、`texture.remove_normal`。原烘焙方法依赖固定相机 `persp`，结果不是高模到低模的切线法线。新代码改用 `surfaceSampler` 烘焙切线空间法线，用 file + bump2d（`bumpInterp=1`）接入材质。移除操作同时识别原工具的 vectorProduct 网络。只支持多边形，原工具也接受 NURBS。

## 批量替换材质类型（087f4de744af）

`animate8/渲染/批量替换材质类型MEL程序小工具.mel`，128 行。`gtMaterialRemap`（191-271）为每个所选材质复制模板材质，转移 color、transparency、ambientColor、incandescence（连接 `outColor` 或复制数值）和 normalCamera 连接，用 `hyperShade -assign` 重新指定，可选删除原材质。

迁移为 `material.replace_type`。新代码连接实际的源属性，不固定使用 `outColor`。模板没有 color 时转移到 baseColor。新材质接管原材质的着色组，所以按面指定保持不变。

## AOV管理工具（4b706c0a06ef）

`MSTools/渲染/AOV管理工具.py`，536 行，PySide2 界面。可选 aiAOV 或 RedshiftAOV。`refresh_aov`（172-247）列出 AOV，`set_aov_state`（277-291）启用或停用，`delete_aov`（463-475）删除。`set_overrides_aov`（292-399）在旧版渲染层用 `editRenderLayerAdjustment`，在 Render Setup 当前层创建 `<层>_Aov_overrides_On/Off` 集合（自定义类型过滤 aiAOV，带 enabled 绝对覆盖），然后把 AOV 移入对应集合的静态选择。

迁移为 `render.aov_list` 和 `render.aov_edit`，并增加按名称创建 AOV（使用 `mtoa.aovs.AOVInterface.addAOV`）。Render Setup 层覆盖按原结构实现。Redshift 分支和旧版渲染层分支没有迁移，状态为 partial。

## AOVsArnoldMasker（89a5a1c51cc9）

`MSTools/渲染/AOVsArnoldMasker.mel`，145 行，Evchin Ivan 2014。`create_aov`（31-113）为每个所选集合创建 aiUtility（flat）、aiUserDataColor（默认白色）和 tripleShadingSwitch（默认黑色）。集合内每个模型的 `instObjGroups[0]` 接入开关，AOV 以集合命名，类型为 RGB。`delete_aov`（116-144）删除这四个节点。

迁移为 `render.set_mask`。AOV 通过 AOVInterface 创建，不再手动连接 `aovList`、driver 和 filter。集合名中的命名空间和路径符号被替换为下划线。

## Arnold_ID（44d318dd4742）与 ArnoldMasks（6e2c7ce56a51）

`MSTools/渲染/Arnold_ID.mel`，371 行。`Create_ID`（117-238）按每三个 ID 一组，在形状上添加 `mtoa_constant_IDa_c`（double3），并按 ID 设置单通道值。它还把选择放入隐藏显示层 `ObjectID_temp_layer`（262-282）。`Remove_objectID`（242-260）每隔四个删除一个用户属性，会误删其他属性。`Create_Aov`（286-348）为每组创建 aiUserDataColor 和 AOV，`Clear_node`（351-368）按名称删除。

`MSTools/渲染/ArnoldMasks.mel`，245 行。物体遮罩部分（48-146）用三个 aiUserDataFloat 读取 `mtoa_constant_red/green/blue`，组成一个 AOV。材质遮罩部分（177-244）在材质 color 前插入 aiWriteColor，并写入 `<材质>_mask` AOV。原代码使用旧属性名 `colorAttrName` 和 `floatAttrName`，mtoa 5 中已改为 `attribute`。

两个来源的物体遮罩合并为 `render.id_mask`。移除操作只删除 `mtoa_constant_ID` 开头的属性，不建立隐藏显示层。材质遮罩迁移为 `render.shader_mask`，材质没有 color 时使用 baseColor。

## maya_Arnold_Aov分层渲染管理（e26f9b4a41e7）

`TianCG/渲染/maya_Arnold_Aov分层渲染管理.mel`，18 行。入口加载 `MST_DATA/plug-ins/tjh_Arnold_AOV_creator/lib/linkDll_<版本>.mll`（只有 2011-2013 版本），复制并调用 `tjh_Arnold_AOV_creator.dll`。该 dll 共 87268 字节，以 `tiancgFileHeader` 开头，是加密载荷。`tjh_Arnold_AOV_creator.preset.mel` 只有预设名和勾选位数组，没有 AOV 名称表。没有可读实现，状态为 decided，由 `render.aov_edit` 的创建功能代替。

## Redshift小工具（19c20bb23123）

`TianCG/渲染/Redshift小工具.mel`，136 行。`tjh_Redshift_Tools__create_AOV_all_imageFormat`（92-135）给全部 RedshiftAOV 设置 fileFormat 和 filePrefix，另一个按钮删除全部 RedshiftAOV。全部操作依赖 Redshift，本机无法验证，状态为 decided。

## RS_AR批量设置属性（fb7408d0f4ab）

入口 3 行，实现为 `MST_DATA/scripts/attrManager.py`（689 行，VK Attribute Manager 1.5.5）。属性表（16-169）分 Maya、Arnold、Redshift 三组。`command`（484-592）可以批量设置属性、按值或最小最大值选择、切换通道盒显示。`convertSelectionToShapes`（595-613）展开选择层级，并只保留有 primaryVisibility 的形状。

迁移为 `render.shape_attributes`，属性名改为自由输入，不再固定三组属性表。

## AR_RS材质球互转（fa8f582b6764）

入口 9 行，实现为 `MST_DATA/scripts/ConvertMat_AR_RS.py`（396 行，PySide2 + pymel）。`convertShaderAR_to_RS`（54-71）和 `convertShaderRS_to_AR`（72-90）都要创建或读取 RedshiftMaterial 和 RedshiftNormalMap。本机无法加载 Redshift，状态为 decided，由 `material.replace_type` 提供模板替换。

## 场景诊断工具（54fc14c3681b）

入口 7 行，实现为 `MST_DATA/scripts/ZCheck_JBY.py`（616 行）。`CheckTheScene`（202-616）执行 14 项检查并计算星级评分。贴图检查（350-466）还用 Arnold API 打开 .ass 文件读取 MayaFile 路径，并用正则表达式读取 Redshift 代理二进制。`ClearScene`（156-200）导入引用、合并命名空间、删除未知节点。

迁移为只读的 `scene.diagnose` 和 `scene.merge_namespaces`。删除未知节点复用已有的 `scene.remove_unknown`。原按面材质检查依赖 `memberWireframeColor`，新代码检查着色组成员是否含面组件。代理内部贴图和星级评分没有迁移，状态为 partial。

## File Texture Manager（13ac9d904ceb）

`MSTools/建模/File Texture Manager（劲爆羊更新版）.mel`，1792 行，FileTextureManager 4.0.4，Crow Yeh (YE Feng)，All Rights Reserved。主要过程如下：
- 分析（`FTM_FileTextureAnalyst` 164-256）：按目录分组。
- 复制、移动或重设路径（`FTM_Function` 1301-1500）：按 替换→后缀→前缀 生成新文件名，可新建子目录，可指定源目录。
- 替换根目录（`FTM_Substitute` 972-1023）。
- 过滤方式（`FTM_FilterSetup` 754-793）。
- BOT（795-875）、mentalray .map（877-970）和格式转换（`FTM_FCGo` 499-704）：调用 `makebot`、`imf_copy` 或 `imgcvt`。

迁移为 `texture.analyse`、`texture.relocate`、`texture.substitute_root`、`texture.filter_type`，并加入 aiImage 节点和 UDIM 等标记的文件匹配。原版复制或移动后不修改路径，新版默认同时更新路径。BOT、.map 和格式转换依赖外部程序或已停产渲染器，没有迁移，状态为 partial。

## edgeToPSSelection（b9fbfff3e5cd）

`MSTools/渲染/edgeToPSSelection.py`，944 行，Buliarca Cristian 2013。它读取所选边的 UV 链（`getUVsPos0` 421-744），生成 .jsx，再用 subprocess 启动 Photoshop.exe（`PhotoshopJSWrapper` 66-388）建立路径和选区。它依赖外部商业程序，Python 3 也无法解析原文件，状态为 decided。替代方案为 Maya UV Snapshot。

## HyperScene场景管理工具（67ce51ce74c2、fe83d3c0fda4）

渲染分类为 3908 行（V1.5.6），动画分类为 3882 行（V1.5.3）。两个文件的 diff 只有 91 行：旧版没有 GPUcache 显示开关按钮，帮助链接不同。它们是同一工具，两个来源映射到相同工具。

这个工具围绕 4wgame 管线的“组件”运行：transform 带 `assShapePath`、`gpuShapePath` 等属性（`unt_attr_dic` 33-38），默认工程为 `Z:/RcP`。它包括资产库浏览、组件导出与组装、多态导出等功能（2253-3618）。以下通用部分已迁移：
- aiStandIn 显示设置（`change_ass_display` 1910-1922）迁移到 `render.standin_edit`。
- gpuCache 和 aiStandIn 渲染开关（`set_gpucache_renderset` 1982-2016、`set_ass_renderset` 2065-2083）以及 gpuCache 显示开关（2051-2063）迁移到 `render.proxy_flags`。
- 场景统计（`analysis_of_the_scene` 3653-3876）迁移到 `scene.proxy_stats`，不区分组件。

管线专用部分没有迁移，状态为 partial。

## AR代理修改（d912cca9f828）

`MSTools/渲染/AR代理修改.mel`，48 行。`bl`（183-190）按 `<物体>Shape` 命名设置 aiStandIn 的 mode。`ass.dso`（168-176）从硬编码目录 `C:/Users/xianan.fu/Desktop/ass` 选择文件，然后设置 dso。这两项合并到 `render.standin_edit`，新代码按层级查找 aiStandIn 形状。

## 验证

`validation/batch025-render-tools.py` 在 Maya 2025 + mtoa 5.4.8.2 中通过 66 项检查，报告为 `reports/validation/batch025-render-tools.json`。
