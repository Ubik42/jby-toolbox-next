> 当前开发目标为 Maya 2025、Python 3.11 与 PySide6。下文包含准备阶段的 Maya 2024 历史记录。当前开发和验证状态以 config/development-state.json、docs/VALIDATION.md 和 GOAL.md 为准。

# 劲爆羊工具盒迁移调研

本次调研日期为 2026-10-10。用户要求保留 Maya 2024 支持，并面向未来采用 PySide6 接口设计。本阶段完成原包调查和工程准备。

## 原包身份与调查范围

原文件为 `D:/Downloads/劲爆羊工具盒5典藏免费版_4.3.18.zip`。文件大小为 105,674,947 字节。SHA-256 为 `a06ee6579f8c514afa5ccbfe12a39f95def58b233a154d609e668b5a82a0a106`。

压缩包根目录为 `MST5_2022_07_29_11_03_06`。`resource/__version__.inf` 内容为 `4.3.18`。包内安装说明指定 Maya 2017.5–2020。目录日期与文件名代表来源信息。

扫描器恢复了 ZIP 中的中文文件名，并按原字节展开所有外层文件。扫描器逐文件核对 ZIP CRC 和 SHA-256。工程把原包保存在 `D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18`。维护者应将该目录用于静态对照。

| 项目 | 数量 |
| --- | ---: |
| 外层条目（含目录） | 6,300 |
| 外层文件 | 5,878 |
| 外层展开总字节 | 262,016,725 |
| Python 文件 | 1,668 |
| MEL 文件 | 254 |
| Python 字节码 | 1,559 |
| MLL 文件 | 86 |
| PYD 文件 | 22 |
| DLL 文件 | 24 |
| EXE 文件 | 21 |
| MST5／RS7 工具载荷 | 13 |
| 相同内容的非空文件组 | 411 |

这些文件包含工具、公共库、素材、示例和安装资料。1,668 个 Python 文件对应的独立工具数量远低于该数字。

## 工具候选范围

扫描器根据 `resource/tools/<工具组>/<分类>/` 下的直接文件生成候选表。工具盒核心中保存的实际菜单排序和隐藏规则仍待恢复。素材文件和 data 目录中的说明文件另存于全包索引。

| 工具组 | 候选数量 |
| --- | ---: |
| MSTools | 149 |
| animate8 | 70 |
| TianCG | 5 |
| AriTools | 1 |
| 合计 | 225 |

| 原分类 | 候选数量 |
| --- | ---: |
| 绑定 | 74 |
| 建模 | 58 |
| 动画 | 38 |
| 杂项 | 27 |
| 渲染 | 18 |
| 特效 | 8 |
| 模型 | 1 |
| 资产 | 1 |

225 个候选包含 136 个 MEL 文件、68 个 Python 文件、12 个 MST5 文件、1 个 RS7 文件和 8 个外部 EXE 入口。新工程可以按行为合并同类功能。清单保留原工具组、路径和来源标识，以便后续核对覆盖情况。

## 原安装与启动过程

原安装 MEL 使用 `execfile` 执行 `resource/deploy/deploy.py`。该文件创建 `C:/JBY_soft/MS_Toolkit`，把 resource 目录复制到该位置，并向用户 Maya modules 目录写入 `MS_Toolkit.mod`。原文件还在 Maya 状态栏和菜单中创建入口。

`resource/scripts/userSetup.py` 会导入 PyMEL、ConfigParser 和 toolkit_system。该文件读取固定路径中的配置，并修改 Python、MEL、插件与图标搜索路径。该过程会影响后续 Maya 启动和脚本查找。

`resource/scripts/start.py:11–13` 导入 toolkit_system，并调用 `startCar` 加载 MST5.pyd。`MST5.pyd` 的文件头为 ZIP 标记 `504b0304`。`toolkit_system.pyd` 的文件头为 Windows PE 标记，其字符串中包含 `python27.dll`。扫描器记录这些字节和字符串作为兼容性线索。后续需要解析 PE 导入表，才能把字符串线索认定为直接依赖。

扫描器已确认 MST5.pyd 是 ZIP 容器，其内部 core.m 条目标记为加密。原工具管理器的源码并未以普通 Python 文件提供。新工程应自行实现分类、搜索、注册、依赖提示和工具调用。

## 已核对的兼容性问题

扫描器使用本机 Maya 2024 的 Python 3.10.8 检查全部 1,668 个 Python 文件。88 个文件未通过语法解析。工具候选中的 Python 入口有 15 个未通过解析。语法通过的文件仍可能包含 Python 2 运行方式和场景行为缺陷。

扫描器在 385 个脚本文件中找到 `execfile`、`unicode`、`reload`、`ConfigParser` 等旧名称。扫描器在 49 个脚本中找到 PyMEL，在 40 个脚本中找到插件加载调用，在 34 个脚本中找到启动或路径修改代码。这些数字来自文本规则，包含注释、字符串和随包公共库。它们用于安排人工阅读。

原包把 pip、setuptools、requests、future、Qt 封装、Studio Library 等公共依赖与工具源码放在一起。新工程应按实际功能选择依赖，并在项目内限定它们的范围。新工程不得加载原包的整套 scripts 目录。

原 `MST_DATA/plug-ins` 目录包含 2017、2018、2019、2020 和 2022 子目录。该目录缺少 2024 子目录。ngSkinTools 的入口依赖旧原生插件。HardMesh、SHAPES、Zi 系列、QuadRemesher 等工具需要逐项核对新版入口、外部程序或原生节点依赖。

原问题说明压缩包还包含 21 个嵌套条目。包内资料讨论 Python 2 与 Python 3 的兼容问题，并提供限定 2017–2020 的 module 文件。一个 BAT 文件使用 `setx ... /m` 写入系统级 OPENSSL 变量。这些资料已经静态读取。新工程的安装设计应使用项目级配置。

## Maya 2024 环境

本次直接运行 Maya 2024 自带的 mayapy，并读取其库版本。该步骤没有初始化 Maya 场景。

| 组件 | 本机实测 |
| --- | --- |
| Python | 3.10.8，64 位 |
| PySide2 | 5.15.2.1 |
| Qt | 5.15.2 |
| shiboken2 | 5.15.2.1 |
| mayapy | C:/Program Files/Autodesk/Maya2024/bin/mayapy.exe |

统一工程以 Python 3.10 作为最低语法基准，并使用当前宿主自带的 Qt 库。工程使用 `maya.cmds` 处理常规场景操作，并按需要使用 `maya.api.OpenMaya` 处理批量数据。Autodesk 文档说明 API 1.0 和 API 2.0 的对象不能直接互传：[Python API 对比](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Maya-Python-API/Maya_DEVHELP_Maya_Python_API_PythonAPI1VsPythonAPI2_html.html)。开发者应为旧 API 1.0 的使用点安排明确转换。

工程计划通过独立 module 文件部署。Autodesk 的 [module 说明](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-SDK/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya-module-paths-folders-and.html)支持按 Maya 版本限定模块，并允许资源路径相对于 module 文件。实际部署文件需要在 Maya 2024 中验证。[Maya 2024 路径变量说明](https://help.autodesk.com/cloudhelp/2024/ENU/Maya-EnvVar/files/GUID-228CCA33-4AFE-4380-8C3D-18D23F7EAC72.htm)用于核对查找路径。

## 可行的迁移路线

| 类型 | 工程处理方式 | 当前证据 |
| --- | --- | --- |
| 完整 Python 源码 | 开发者分离 UI 与逻辑，并修正 Python 3 行为 | skinMagic、控制器工具、blendDivider 等有可读实现 |
| MEL 源码 | 开发者记录输入、节点与算法，再编写 Python 实现 | 控制器颜色、Rivet、蒙皮复制、关节分段等有完整脚本 |
| 短启动脚本 | 开发者继续读取其导入模块和资源 | weights、ao_ribbonizer、rigtools、skinningTool 等已找到实现候选 |
| 原生插件依赖 | 开发者接入 Maya 2024 版本，或研究 Python 替代算法 | ngSkinTools、HardMesh 等需要单独分析 |
| 专有载荷／加密容器 | 开发者记录格式与公开行为，并评估独立实现 | MST5、RS7 与部分 PYD 需要继续调查 |
| 外部通用软件 | 开发者评估其与 Maya 工作流程的关系 | Everything、录屏、恢复文件等属于外部程序入口 |

包内工具具有不同作者与许可。工程已经保存源码头部的作者和许可线索。后续复用应逐工具保留来源和许可。工程当前尚未给旧源码设置统一许可。

## 本阶段的完成状态

工程已经完成外层文件索引、静态扫描、候选入口清单、重复内容索引和嵌套说明读取。工程已经完整阅读安装与启动链路，并对 12 个工具入口或短脚本进行人工阅读。人工结论位于 `docs/LOGIC_SAMPLES.md`。

各工具的完整实现阅读仍待逐批进行。工程当前的功能实现数量为 0，Maya 场景功能验证数量为 0。扫描器已在 Maya 2024 的 Python 环境中检查。工程骨架与统一 Qt 接口已在 Maya 2024／2025 的 Python 环境中检查。

## PySide6 与未来版本

用户要求工程面向 PySide6。Maya 2024 使用 Qt5／PySide2，Maya 2025 起使用 Qt6／PySide6。Autodesk 的 [Qt6 迁移说明](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Whats-New-Whats-Changed/2025-Whats-New-in-API/Qt6Migration.html)说明了控件类位置、枚举与库名的变化。

工程已建立 `host/qt.py`。该接口读取 Maya API 版本，并选择宿主对应的绑定。接口统一导出 QtCore、QtGui、QtWidgets、动作类、枚举查询和窗口包装函数。新界面只通过该接口使用 Qt。运行时直接使用 Maya 自带库。

本机检查结果如下：

| 宿主 | Python | Qt 绑定 | Qt | 接口检查 |
| --- | --- | --- | --- | --- |
| Maya 2024 | 3.10.8 | PySide2 5.15.2.1 | 5.15.2 | 通过 |
| Maya 2025 | 3.11.4 | PySide6 6.5.3 | 6.5.3 | 通过 |

新版接口方向也要考虑 Python 的变化。Autodesk [Maya 2027 组件表](https://help.autodesk.com/cloudhelp/2027/ENU/Maya-DEVHELP/files/Maya_DEVHELP_Open_Source_Components_html.html)列出 Python 3.13.9 与 PySide6／Qt 6.8.3。工程应使用标准 Python 3 接口，并在未来版本中重新验证原生扩展、Qt 行为和场景操作。当前本机没有 Maya 2026／2027，其功能兼容状态为待验证。
