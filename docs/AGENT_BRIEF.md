# 批次开发说明（给并行开发者）

工程：`D:/3D/_tools/_DCC/maya-unified-tools`。目标宿主 Maya 2025（mayapy 3.11，PySide6）。先读 `AGENTS.md`。

## 你要交付的文件（只新建，不改其他文件）

1. `src/ubik_maya_tools/features/<module>.py`：一个或多个功能模块。导入时只定义函数，不执行操作。
2. `validation/batchNNN-<name>.py`：mayapy 场景脚本，参照 `validation/batch017-curve-filter.py`。每个新入口检查主要结果、一次撤销、一个关键错误输入即可，不追求覆盖率。运行：`pwsh -NoProfile scripts/mayapy.ps1 validation/batchNNN-<name>.py`，必须打印 `PASSED n` 且写出 `reports/validation/batchNNN-<name>.json`。
3. `work/spec-NNN-<name>.json`：注册与状态规格，格式参照 `work/spec-017-curve.json` 和 `scripts/add_tools.py` 文档字符串。不写 `after` 字段，写 `"header": "<module 说明>"`。`status` 必须覆盖本组每个来源：
   - `{"status":"full"}` 已迁移；
   - `{"status":"partial","note":"缺什么"}`；
   - `{"status":"decided","decision":"中文说明：为何不迁移、证据、替代方案"}`（例如依赖已停产渲染器、只有加密载荷、与已有工具合并时写明合并到哪个工具 id）。
   form 是 Python 字面量字符串，字段格式参照 `src/ubik_maya_tools/ui/forms.py`（`(name,label,'float'|'int'|'bool'|'text'|'choice'|'source'|'components'|'optional_number'|'optional_words', default, ...)`；'components' 的载入按钮读取当前所选组件）。form 的 name 必须是入口函数的关键字参数。入口函数还应接受 `nodes=None`（为空时用当前选择），返回带 `changed`、`details`、`message` 的结果对象。
4. `docs/batches/NNN-<name>.md`：简短中文记录。每个来源一段：原文件路径、行数、关键行号、行为概述、迁移处理与差异。不写验证过程的流水账。

不要修改 `builtins.py`、`forms.py`、`config/*`、`README.md`，不要 git 提交。合并由主开发者完成。

## 实现规则

- 原包目录：`D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18/MST5_2022_07_29_11_03_06/resource/tools/`。来源清单 `reports/source-audit/tool-catalog.json`（`path` 字段相对于 `jby-toolbox-4.3.18/`）。MEL 文件可能是 GBK 编码。启动脚本只有几行时，追到 `MST_DATA/scripts` 或 `MST_DATA/plug-ins` 中的实际实现再读。
- 只读原文件，不执行旧代码，不加载旧插件和二进制，不反编译 .pyc，不解密 .mst5。
- 原代码没有开放许可时独立实现；有 MIT 等许可时可以参考，但仍按本工程结构写，并在 SOURCES 文字中保留作者和许可。
- 使用 `from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group`。每个入口一次 `atomic_undo_group`。使用完整路径（`long=True`），节点重命名或重父级后用 UUID 重新取路径。先检查输入，再写场景。引用节点、锁定节点在写入前拒绝。
- 原工具的窗口 UI 不迁移，改成表单参数。纯界面辅助（打开网页、关于窗口）不算功能。
- 可以把同一来源的多个操作拆成多个入口，也可以把多个来源的同一功能合并为一个入口（tools 的 sources 列出全部来源）。已有工具覆盖的功能（见 `src/ubik_maya_tools/core/builtins.py` 的 TOOLS）应合并或复用，不重复实现。
- 代码简洁，注释写原文件行号依据。中文提示信息。不要写防御性的大段样板。
- 判断范围：商业插件、依赖外部程序或已停产渲染器、只为特定外部绑定系统（如 Advanced Skeleton 的固定命名）硬编码的部分，可以写 `decided` 并说明替代方案。只要逻辑是通用 Maya 场景操作，就应实现。
