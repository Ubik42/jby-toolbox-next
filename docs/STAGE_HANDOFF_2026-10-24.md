# Maya 统一工具阶段性交接（2026-10-24）

本阶段的工程位于 `D:/3D/_tools/_DCC/maya-unified-tools`。目标宿主是 Maya 2025，工具使用 Maya 自带的 Python 3.11、PySide6 和 shiboken6。当前分支为 `main`。本阶段最后一个功能提交为 `c94b2f7`，该提交接入 reParent Pro 的相对目标和手动枢轴流程。

工程登记了 225 项旧版来源候选。开发者已经完整读取 63 项来源，并仅阅读了另外 2 项来源的入口。工程已经实现、接入中文工作台并在 Maya 2025 验证 210 个独立动作。60 项来源达到完整覆盖，3 项来源达到部分覆盖，162 项来源尚无已验证入口。`config/migration-map.json` 中的 241 条记录是来源到动作的映射，不等于 241 个独立动作。

第十七批仍在进行。reParent Pro 1.5.1 的普通动画代理、固定姿态、代理检查、烘焙清理、相对目标和手动枢轴已经接入。新接入的相对目标与手动枢轴通过 24 组 Maya 2025 场景检查和 6 组真实工作台检查。原有代理模式再次通过 24 组场景回归检查。相关结果见 `reports/validation/batch017-reparent-relative-manual.json`、`reports/validation/ui017-reparent-relative-manual.json` 和 `reports/images/workbench-reparent-manual.png`。

reParent Pro 来源仍属部分迁移。固定主控、三控制器 IK 和定位器尺寸尚未接入。ZV Parent Master 的非恒定动画曲线整理，以及 CurveFilter 的可读算法来源，仍需继续处理。大部分其他候选来源也仍需阅读、实现和宿主验证。安装、卸载和整体交付尚未验收。本阶段的完成只表示已经保存可恢复的开发进度，不表示整个迁移工程完成。

旧安装器、旧启动脚本和旧二进制只作静态参考。原包中的 reParent Pro 1.5.1 源码带有作者版权声明，但没有开放许可声明。新功能由本工程独立实现。原包和参考源码的位置、指纹与许可记录保存在 `config/project.json`、`reports/source-audit/` 和各批次文档中。

后续开发应从 `config/development-state.json` 的第十七批位置继续。开发者应先阅读 `GOAL.md`、`docs/batches/017-reparent-pro.md` 和对应来源阅读记录，再按来源逻辑、实现、Maya 场景结果与真实工作台结果分别更新覆盖状态。
