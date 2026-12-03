# reParent Pro 1.5.1 源码阅读与迁移

原文件为 `MST5_2022_07_29_11_03_06/resource/tools/MSTools/动画/reParentPro.mel`，共 1361 行，SHA-256 为 `33c1369f6ae2a00926a84996088c2d7401ff79f0d6140f2bb8bf1a9a802623ba`。文件顶部标注 Dmitrii Kolpakov、2020 年和 1.5.1 版。文件包含完整 MEL 实现，没有导入另一份 MEL 逻辑。相邻的 `data/reParentPro.inf` 是二进制元数据，本工程没有执行或解析它。逐函数行号与处置状态保存在 `reports/source-audit/reparent-pro-reading.json`。

作者当前[产品页](https://dkolpakov.gumroad.com/l/reParentPro)列出 2.6.7 版和单独授权协议。页面列出的 Maya 版本止于 2024，没有确认 Maya 2025 支持。包内 1.5.1 源码只有版权声明，没有开放许可。工程因此独立实现已读到的操作行为，不复制旧 MEL，也不安装作者新版。

普通模式在 144–326 行创建世界定位器，把控制器的位置与旋转烘焙到定位器，再用定位器反向驱动控制器。Pin 选项跳过定位器动画采样，使控制器保持当前世界姿态。手动模式在 331–549 行分两步运行：先创建定位器，用户调整其枢轴或位置，然后工具烘焙并连接。相对模式在 554–738 行以最后选中的对象驱动代理父组。Freeze main 在 744–925 行固定第一个控制器，再烘焙其他控制器。IK 模式在 932–1258 行把三个 FK 控制器映射到临时骨链、IK Handle、末端定位器和极向量控制器。53–90 行的清理操作把代理结果烘焙回控制器并删除会话节点。1261–1361 行根据关节长度或形状包围盒设置定位器尺寸。

旧脚本依赖全局固定名称的集合、定位器和约束。其通配符清理可能影响其他同名对象。旧脚本用 X 轴的锁定和可设关键帧状态判断整个平移或旋转通道。它还会在范围采样后清除控制器全部变换曲线。IK 极向量计算使用骨段长度作为除数，零长度或共线输入需要明确处理。界面虽然有“Bake on anim layer”选项，但已读流程没有读取这个选项。迁移不会把该控件当作已实现功能。

首轮独立实现位于 `src/ubik_maya_tools/features/reparent_proxy.py`。工具先逐帧采样控制器的完整世界矩阵，再把平移、旋转、缩放和剪切写入可编辑定位器。定位器通过矩阵节点驱动控制器。矩阵计算使用控制器静态本地矩阵的逆矩阵和其父级世界逆矩阵，所以负缩放、非均匀缩放与关节朝向不会被普通父子约束的旋转分解破坏。代理、矩阵节点与控制器通过双向消息属性记录身份。固定姿态使用同一关系，但代理不写动画曲线。检查入口读取这些关系；烘焙清理入口先采样结果，再还原控制器原有偏移矩阵，只删除本工具拥有的节点。

首轮三个入口分别为 `animation.reparent_create`、`animation.reparent_inspect` 和 `animation.reparent_bake_delete`。第二轮接入 `animation.reparent_relative`、`animation.reparent_manual_prepare`、`animation.reparent_manual_complete` 和 `animation.reparent_manual_cancel`。相对目标模式把代理放进目标层级，并把控制器的原有世界动画写为目标局部动画。目标后续移动时，代理和控制器会跟随。手动模式先生成可编辑定位器，用户移动或旋转定位器后，再执行完成操作。工具计算定位器与控制器的固定矩阵偏移，并逐帧转移控制器世界动画。取消操作仅删除待完成定位器，保留原动画。来源目前属于部分迁移。固定主控、三控制器 IK 和定位器尺寸尚未接入；作者新版的额外功能也不属于已读旧版的验收范围。来源覆盖状态必须以实际场景和工作台报告为准。

首轮 Maya 2025 独立场景报告通过 24 组检查，包含负缩放与非均匀缩放父级、关节朝向、静态偏移矩阵、动画代理编辑、固定姿态、批量命名空间、撤销重做、保存重开、额外子对象保护、引用和锁定拒绝，以及第二个控制器失败时整批回滚。真实工作台报告通过 5 组检查，实际点击创建、检查和烘焙清理按钮，并验证结果、截图和撤销重做。报告分别为 `reports/validation/batch017-reparent-proxy.json` 与 `reports/validation/ui017-reparent-proxy.json`；截图为 `reports/images/workbench-reparent-proxy.png`。

第二轮 Maya 2025 独立场景报告通过 24 组检查。检查覆盖相对目标移动后的跟随、负缩放关节、代理烘焙与保存重开、循环目标拒绝、手动定位器调整、固定偏移、完成与取消的撤销重做、原动画保留，以及已设关键帧的待完成定位器拒绝。原有代理模式回归检查再次通过 24 组。真实工作台通过 6 组检查，实际点击四个新入口。报告为 `reports/validation/batch017-reparent-relative-manual.json` 与 `reports/validation/ui017-reparent-relative-manual.json`；截图为 `reports/images/workbench-reparent-manual.png`。

第三轮接入 `animation.reparent_freeze_main` 与 `animation.reparent_ik`，并为所有代理定位器加入尺寸规则。固定主控逐帧记录跟随控制器的世界矩阵，把第一个控制器固定在当前帧，再把跟随控制器烘焙回原世界动画。IK 模式建立临时 IK 骨链，末端定位器和极向量定位器承载采样动画；三个控制器经矩阵代理跟随骨链。极向量位置沿用原文件 1016–1028 行的比例公式，零长度和共线输入在写入前拒绝。烘焙清理入口会自动带上同一 IK 代理的三个控制器，并删除整个临时骨链。定位器尺寸按原文件 1261–1361 行处理：有形状时取包围盒平均边长，骨骼取到子级或父级距离的两倍。原版针对 Advanced Skeleton 和特定控制器名称的固定尺寸属于外部绑定的特例，没有迁移。

Maya 2025 场景脚本 `validation/batch017-reparent-freeze-ik.py` 通过 12 项检查（报告 `reports/validation/batch017-reparent-freeze-ik.json`），原有两组代理脚本回归通过。reParent Pro 来源现为完整覆盖。
