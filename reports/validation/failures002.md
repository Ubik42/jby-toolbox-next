# 第二批失败记录

首次多曲线替换检查发现第二条来源曲线被第一条曲线覆盖。原因是 Maya 对单独 shape 调用 duplicate 时会复制所属 transform 与其全部 shape。开发者改为一次复制所属 transform，再按原 shape 索引匹配。后续场景检查已验证两条不同曲线的本地 CV 数据分别相等。

首次 Qt 检查尝试在 standalone 初始化前设置 QT_QPA_PLATFORM=offscreen。该 Maya 进程以退出码 1 结束，且没有生成 Python 报告。开发者移除该设置，并改用独立的真实 Maya 2025 GUI 进程。真实 GUI 的参数和按钮检查已通过。开发者没有将首次退出归为已验证结果。
