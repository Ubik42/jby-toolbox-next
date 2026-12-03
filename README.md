# Maya 2025 统一工具

本工程把劲爆羊工具盒 4.3.18 中的绑定、动画和通用工具重写为一个统一的 Python 工具包，提供中文 PySide6 工作台。宿主为 Maya 2025，使用 Maya 自带的 Python 3.11、PySide6 与 shiboken6。旧工具盒的脚本、插件和二进制不随本工程发布，也不会被执行。

## 安装与卸载

把 `install/install.mel` 拖进 Maya 2025 视窗即可安装并打开工作台。也可以在命令行运行：

```powershell
python install/install.py
```

安装只写入一个模块文件 `<MAYA_APP_DIR>/modules/ubik_maya_tools.mod`。重启 Maya 后，在脚本编辑器运行：

```python
from ubik_maya_tools.ui.window import show
show()
```

工作台中的“安装查看或移除工具架快捷入口”可以添加工具架按钮。卸载时先用同一工具移除按钮，再运行：

```powershell
python install/install.py --uninstall
```

使用说明见 [docs/USER_GUIDE.md](docs/USER_GUIDE.md)，全部工具见 [docs/TOOLS.md](docs/TOOLS.md)。

## 迁移状态

- 每个原始来源的处理结果：[reports/migration-coverage.csv](reports/migration-coverage.csv)。状态分为已完整覆盖、部分覆盖、已处理（不迁移或合并，附理由）和待处理。
- 汇总数字：[config/development-state.json](config/development-state.json) 的 `summary`，由脚本生成。
- 各批次的源码阅读与迁移记录：[docs/batches/](docs/batches/)。
- 来源作者与许可：[docs/licenses/](docs/licenses/) 和各工具在工作台“来源”栏中的说明。

外部程序、加密载荷、商业插件和大型第三方建模套件不迁移，理由见 [docs/batches/026-scope-decisions.md](docs/batches/026-scope-decisions.md)。

## 工程结构

| 路径 | 内容 |
|---|---|
| `src/ubik_maya_tools/core/builtins.py` | 工具注册表（唯一的工具清单） |
| `src/ubik_maya_tools/features/` | 场景操作与算法，每个入口一次撤销 |
| `src/ubik_maya_tools/host/` | Maya 宿主接口：Qt、场景、事件、绘制上下文 |
| `src/ubik_maya_tools/ui/` | 工作台窗口与参数表单（`forms.py`） |
| `config/` | 来源映射、来源状态、开发状态 |
| `validation/` | mayapy 场景检查脚本 |
| `install/` | 安装与卸载 |

## 开发

开发规则见 [AGENTS.md](AGENTS.md)。常用命令：

```powershell
python scripts/project_status.py --write
pwsh scripts/mayapy.ps1 validation/<脚本>.py
python scripts/build_package.py
```

第一条检查注册表、表单和来源记录是否一致，并重新生成覆盖清单；第二条用项目专属的 `MAYA_APP_DIR` 运行场景检查；第三条生成工具清单和交付压缩包 `dist/ubik-maya-tools-<版本>.zip`。

本工程没有统一的开源许可证。原包参考目录为 `D:/3D/_tools/_reference/_maya/jby-toolbox-4.3.18`，只用于阅读和核对。
