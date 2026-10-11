# 当前验证状态

主要支持版本为 Maya 2025。第一批 8 个场景操作已经通过 11 项集中检查。检查包含实际场景结果、Undo、选择恢复、复合属性默认值、多 shape、锁定和连接属性、重名、引用节点、非法输入与依赖循环。

报告：reports/validation/batch001.json。可重跑脚本：validation/batch001.py。测试场景：work/validation/batch001.ma。

Qt 与工程基础检查位于 reports/preparation-pyside6.json。检查已使用 Maya 2025 自带的 Python 3.11.4、PySide6 6.5.3 和 Qt 6.5.3。中文 GUI、安装卸载和后续工具仍待逐批验证。

首次 standalone 检查在初始化阶段停留。开发者核对本任务进程后终止该进程，预先建立项目 MAYA_APP_DIR，并将 maya.cmds 的导入放到 standalone.initialize 之后。后续两次场景检查均在约 5 秒内正常完成，进程已经退出。

原包扫描现已使用 Maya 2025 的 mayapy 重跑。source-audit/summary.json 记录解释器和语法解析结果。早期 Maya 2024 检查记录保留为准备阶段历史。
