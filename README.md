# 劲爆羊工具盒 Next（jby-toolbox-next）

本工程是「劲爆羊工具盒 4.3.18」的统一升级重写：把原工具盒中分散的绑定、动画、蒙皮、建模、UV、特效和通用工具，重写为一个面向 Maya 2025 的 Python 工具包和一个中文 PySide6 工作台。它面向 Maya 绑定师、动画师和技术美术，解决旧工具盒脚本来源分散、版本老旧、难以在 Maya 2025 中稳定运行和撤销的问题。

> **English summary.** jby-toolbox-next is a ground-up rewrite of the Chinese Maya toolbox "JBY Toolbox 4.3.18" for Autodesk Maya 2025 (Python 3.11, PySide6). It bundles 456 rigging, animation, skinning, modeling, UV and FX tools into one Chinese-language workbench with search, parameter forms, result reports and single-step undo. The legacy scripts, plugins and binaries are not shipped or executed; tools without an open license were re-implemented from observed behavior.

![工作台：创建 FK 控制器](reports/images/workbench-fk-wide.png)

## 功能

- **统一工作台**：左侧按分类列出工具并支持搜索，右侧显示说明、参数表单、执行结果和来源说明。工作台跟随 Maya 当前选择刷新。
- **456 个工具，18 个分类**：动画 71、绑定 48、控制器 46、蒙皮 44、建模 43、硬表面 39、场景 31、混合变形 20、渲染 20、生成与布局 15、曲线 14、UV 14、变形器 12、名称 10、属性 9、骨骼 8、特效 7、文件 5。完整清单见 [docs/TOOLS.md](docs/TOOLS.md)。
- **一次执行一次撤销**：每个工具入口是一个撤销步骤；批量操作中途出错时，本次修改全部撤销。
- **场景安全**：使用完整节点路径，处理重名、命名空间、引用节点、锁定属性和已有连接。
- **来源可追溯**：每个工具在工作台“来源”栏标明原作者、原工具和许可。

## 安装与快速开始（Install / Quick Start）

环境要求：Windows，Autodesk Maya 2025（自带 Python 3.11、PySide6 与 shiboken6）。不需要安装其他依赖。

1. 克隆或下载本仓库。
2. 把 `install/install.mel` 拖进 Maya 2025 视窗，即可安装并打开工作台。也可以在命令行运行：

   ```powershell
   python install/install.py
   ```

   安装只写入一个模块文件 `<MAYA_APP_DIR>/modules/ubik_maya_tools.mod`。

3. 重启 Maya 后，在脚本编辑器的 Python 页运行：

   ```python
   from ubik_maya_tools.ui.window import show
   show()
   ```

工作台中的“安装查看或移除工具架快捷入口”可以添加工具架按钮。卸载时先用同一工具移除按钮，再运行：

```powershell
python install/install.py --uninstall
```

使用说明见 [docs/USER_GUIDE.md](docs/USER_GUIDE.md)。

## 迁移状态与验证结果（Results）

- 原工具盒共 225 个来源：186 个已完整覆盖，39 个附理由不迁移，没有部分覆盖或待处理的来源。汇总数字见 [config/development-state.json](config/development-state.json) 的 `summary`。
- 不迁移的来源是外部程序（.exe）、加密载荷（.mst5、.rs7、加密 dll）、只有二进制的商业插件，以及只作用于 Redshift 节点的部分。理由见 [docs/batches/026-scope-decisions.md](docs/batches/026-scope-decisions.md)。
- 每个来源的处理结果：[reports/migration-coverage.csv](reports/migration-coverage.csv)。各批次的源码阅读与迁移记录：[docs/batches/](docs/batches/)。
- 版本 0.4.0 的全量检查：114 个 mayapy 验证脚本全部通过；撤销与重做对比检查了 69 个可用默认参数运行的工具，没有失败。结果见 [reports/validation/all-validation.txt](reports/validation/all-validation.txt)，过程记录见 [docs/VALIDATION.md](docs/VALIDATION.md)。
- 界面截图位于 [reports/images/](reports/images/)。

## 工程结构

| 路径 | 内容 |
|---|---|
| `src/ubik_maya_tools/core/builtins.py` | 工具注册表（唯一的工具清单） |
| `src/ubik_maya_tools/features/` | 场景操作与算法，每个入口一次撤销 |
| `src/ubik_maya_tools/host/` | Maya 宿主接口：Qt、场景、事件、绘制上下文 |
| `src/ubik_maya_tools/ui/` | 工作台窗口与参数表单（`forms.py`） |
| `config/` | 来源映射、来源状态、开发状态 |
| `validation/` | 场景检查脚本：`batch*.py` 用 mayapy 运行，`gui-*.py` 在图形界面 Maya 中运行 |
| `install/` | 安装与卸载 |

## 开发

开发规则见 [AGENTS.md](AGENTS.md)。常用命令：

```powershell
python scripts/project_status.py --write
pwsh scripts/mayapy.ps1 validation/<脚本>.py
python scripts/build_package.py
```

第一条检查注册表、表单和来源记录是否一致，并重新生成覆盖清单；第二条用项目专属的 `MAYA_APP_DIR` 运行场景检查；第三条生成工具清单和交付压缩包 `dist/ubik-maya-tools-<版本>.zip`。

`scripts/mayapy.ps1` 通过 `scripts/run_mayapy.py` 运行脚本：脚本结束后直接结束进程，跳过 Maya 的退出清理。创建过粒子、场或 nCloth 的场景在退出清理时会崩溃并弹出 Autodesk 错误报告，这样可以避免。

阶段结束时的全量检查：

```powershell
pwsh scripts/run_all_validation.ps1
pwsh scripts/mayapy.ps1 validation/undo-redo-all.py
```

第一条运行全部 mayapy 检查，结果写入 `reports/validation/all-validation.txt`；第二条对所有能用默认参数运行的工具做撤销与重做对比。图形界面检查（`validation/gui-*.py`）的启动方式写在各脚本开头。

问题反馈请在本仓库提交 Issue。

## 来源与许可（License）

- 旧工具盒的脚本、插件和二进制不随本工程发布，也不会被执行。没有开放许可的来源都按行为独立实现，不复制代码，不加载原插件，不复制原包中的模型资产。
- 复用了开放许可代码的部分，其许可文本在 [docs/licenses/](docs/licenses/)（MIT、GPL-3.0 等）。各工具的来源作者与许可也显示在工作台“来源”栏和 [docs/TOOLS.md](docs/TOOLS.md) 中。
- 本工程以 [GPL-3.0](LICENSE) 发布，因为其中包含 GPL-3.0 来源 rjAnchorTransform 的移植代码；MIT 来源的原许可文本保留在 `docs/licenses/`。
