# CurveFilter 动画曲线过滤

原入口为 `MSTools/动画/CurveFilter.py`（5 行），只导入 `Filter.CurveFilter`。实现目录只有 `CurveFilter.pyc` 和 `CurveFilterFunctions.pyc` 两个 Python 2.7 字节码文件，以及界面文件 `Filter_UI2.ui`。作者说明链接指向知乎文章《Maya 简化动画曲线工具》（JAY JMS），现已无法读取。包内没有可读源码和许可声明。

本工程没有执行或反编译字节码，只静态提取了其中的名称字符串。函数名包括 `twinner`、`scalekey`（调用 `scaleKey`，使用 `valuePivot`）、`smooth`（`average`、前后关键帧值）、`simplify_`（调用 `simplify`，含时间、数值和浮点容差）、`butterworth`（之后设置自动切线）以及 `resample`、`decimate`。界面有五种方式（Dampen、Butterworth、Smooth、Twinner、Simplify），一个 -1 到 100 的滑块（默认 50），左右方向按钮和 Revert 按钮。

新入口 `animation.curve_filter` 独立定义了五种行为。

- 平滑：每个关键帧按强度向前后相邻关键帧的平均值靠拢。
- 减幅：所选关键帧按强度向它们的平均值缩放，强度 100 时完全拉平。
- 中间帧：关键帧值放在前后关键帧之间，强度表示插值位置。
- 精简：调用 Maya `simplify`，数值容差为曲线值域乘以强度的 10%。
- Butterworth：调用 `filterCurve` 的低通滤波，强度越大截止频率越低，然后设置自动切线。

工具优先处理曲线编辑器中所选的关键帧，否则处理所选对象的动画曲线。原版的 Revert 由 Maya 撤销代替。`resample` 和 `decimate` 的拖动重采样行为无法从名称确定，没有迁移。

Maya 2025 场景脚本 `validation/batch017-curve-filter.py` 通过 9 项检查，报告为 `reports/validation/batch017-curve-filter.json`。
