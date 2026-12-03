# 工程要求

目标宿主为 Maya 2025，使用宿主自带的 Python 3.11、PySide6 与 shiboken6。Qt 只通过 `host/qt.py` 使用。

## 数据来源

- 已注册工具：`src/ubik_maya_tools/core/builtins.py` 中的 `TOOLS` 表。
- 界面参数、说明和来源文字：`src/ubik_maya_tools/ui/forms.py` 的 `FORMS`、`HELP`、`SOURCES`。
- 来源到工具的映射：`config/migration-map.json`。
- 每个来源的状态：`config/source-status.json`，取值为 `full`、`partial`、`decided`（附 `decision` 说明）或 `pending`。
- 原包清单：`reports/source-audit/tool-catalog.json`。

计数不手工维护。修改上述文件后运行 `python scripts/project_status.py --write`，它会检查一致性，并重新生成 `reports/migration-coverage.csv` 与 `config/development-state.json` 的 `summary`。

## 实现规则

- 读取旧工具的实际实现后再迁移，在批次记录中写明来源路径与关键行号。
- UI、场景操作和算法分开。使用 `maya.cmds`，批量数据访问使用 `maya.api.OpenMaya`。
- 使用完整节点路径，处理重名、命名空间、引用、锁定和已有连接。每个入口用 `atomic_undo_group` 包成一次撤销。
- 不执行旧安装器、userSetup、二进制或专有载荷，不把旧 scripts 目录加入运行路径。
- 保留作者与许可记录。复制上游代码前核对许可，否则独立实现。

## 验证

- 提交前运行 `python scripts/project_status.py`。
- 每批新增功能写一个 mayapy 场景脚本（`validation/`），通过 `pwsh scripts/mayapy.ps1 <脚本>` 运行，检查主要结果、撤销和关键错误输入即可。
- 不要求每批单独做 GUI 点击验证；界面变更较大时再做一次工作台冒烟检查。
