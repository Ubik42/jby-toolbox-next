# 第二十六批：范围决定与加密载荷工具

本批处理原包中不能或不应逐行迁移的来源。每项决定的完整文字保存在 `config/source-status.json`，并出现在 `reports/migration-coverage.csv`。

## 外部程序

原包附带 8 个 Windows 可执行程序（置顶、按键显示、杀毒、文件恢复、图表、关闭系统更新、Everything、ScreenToGif）。它们不是 Maya 工具，不迁移。其中修改系统更新设置的程序涉及系统安全设置，本工程不提供替代入口。

## 加密载荷

12 个 `.mst5` 文件和 1 个 `.rs7` 文件是加密的专有载荷。按工程约定，这些文件不解密、不执行。工具名称能明确说明行为的 4 项按名称独立实现：

- `scene.unlock_initial_shading`：解除默认着色组和 lambert1 的节点锁定与成员属性锁定。
- `mesh.select_inward_faces`：在临时副本上执行统一法线，选出朝向与相邻面相反的面，原模型不变。
- `workbench.recover_windows`：把位于屏幕外的 Maya 窗口移回屏幕。
- `scene.alembic_paths`：预览或替换 Alembic 缓存节点的文件路径。

其余加密工具的行为无法从名称确认，状态记为已决定，并在决定文字中列出可替代的工具。

## 第三方插件与套件

原包中的许多入口只是第三方插件的启动脚本。这些插件由作者独立发行，有自己的许可，部分为商业产品，部分只有二进制。处理原则如下：

- 作者有支持 Maya 2025 的当前版本时（Studio Library、ngSkinTools2、SkinningTools v5），建议直接安装作者版本，本工程不复制。
- 商业或仅有二进制的插件（HardMesh、ziRail、ziSpread、SHAPES、QuadRemesher、GS 工具）不迁移。
- 大型建模套件（speedCut、NitroPoly、rapidScrews、TreadCreator、机械零件库、MD 重拓扑套件）不属于绑定与通用工具范围。
- TianCG 的三个入口只加载二进制 dll，没有可读实现；对应功能由其他批次的工具覆盖。

Maya 2025 场景脚本 `validation/batch026-scene-repairs.py` 通过 7 项检查。`workbench.recover_windows` 需要图形界面，场景脚本只检查了它在批处理模式下的拒绝行为。
