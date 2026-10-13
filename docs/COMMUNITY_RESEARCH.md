# 社区重构核对

核对日期为 2026-10-10。当前工程目标已改为 Maya 2025、Python 3.11 与 PySide6。

本次检索使用“劲爆羊”“劲爆羊工具盒”“Python3”“PySide6”“重构”“重写”“MS_Toolkit”“MSTools”和英文名称组合，并补充查询 GitHub 仓库搜索接口。普通网页检索在多个精确组合下给出无关结果，因此工程同时核对仓库状态。

GitHub 搜索“劲爆羊”找到 [lsal-dev/LsTools](https://github.com/lsal-dev/LsTools)。该仓库的 description 为“劲爆羊工具盒复刻”。GitHub 页面明确显示仓库为空。本机 `git ls-remote ... HEAD` 没有返回提交，浅克隆也提示空仓库。该项目当前没有可阅读源码、提交或可验证安装包。

GitHub 的 `Jinbaoyang maya` 与 `MS_Toolkit maya` 仓库搜索结果为 0。`MSTools maya` 找到 [mitchellsimmons/msTools](https://github.com/mitchellsimmons/msTools)，其说明是通用 Maya API 工具库。仓库名称相似，当前证据没有表明它是劲爆羊工具盒重构。

本次核对尚未找到可直接接手、包含实际源码的整套 Python 3／PySide6 重构。这一结论限定于公开检索和已核对的仓库。私人群内或未公开工程仍可能存在。

后续迁移时，开发者应逐工具查询作者上游的新版代码与许可。已有受维护工具适合以独立依赖接入；小型旧脚本适合按已读取的算法重写。工程应记录这种选择与来源覆盖关系。

空仓库快照位置：D:/3D/_tools/_reference/_maya/LsTools。该目录保留 remote 信息，供后续核对。

2026-10-11 再次查看 LsTools 的 GitHub 页面，页面仍明确显示仓库为空。本次复查未扩大到所有社区站点；上述整套重构结论仍以已记录的公开检索范围为准。

2026-10-11 蒙皮批次发现包内独立工具的作者重构：[Perry Leijten 的 SkinningTools v5](https://peerke.gumroad.com/l/SkinTools_v5)。作者发布页的 5.0.20240512 记录明确写出 Maya 2025 和 Maya 2024 支持。[作者源码仓库](https://github.com/peerke88/SkinningTools) 的 README 明确说明该仓库重构原 SkinningTools，目标包括 Python 3 和场景逻辑分离。这项上游对应原包中的 skinningTool，属于单项工具的现成参考。

本机参考副本为 D:/3D/_tools/_reference/_maya/SkinningTools-upstream，固定提交为 2d712f9dd844112d7457324b85e6c351e60f66b1。开发者静态读取 UI/qt_util.py，确认它导入 PySide6 和 shiboken6。Maya/plugin 目录包含 averageWeightPerryCpp、smoothBrushRodCpp 和 skinToolWeightsCpp 的 Maya 2025 二进制目录。开发者没有运行这些二进制，也没有安装上游工具。该工具的完整功能、各组件许可和 Maya 2025 实际效果仍待核对。

2026-10-12 核对脚步定位工具作者上游。原rjAnchorTransform地址重定向到 [maya-anchor-transform](https://github.com/robertjoosten/maya-anchor-transform)。本机固定提交为c0ca52f7638dfb942331cbc15b980f6c50c5a7e3，日期2020-03-20，版本0.1.1。实际命令与辅助模块仍包含PySide/PySide2、unicode和long。工程保留GPL-3.0来源许可，并独立实现Maya2025矩阵与关键帧流程。该上游作为静态参考，未安装或运行。

2026-10-12 核对 ZV Parent Master。原包含Paolo Dominici的1.3.2源码及MIT许可。[作者产品页](https://paolodominici.com/products/zvparentmaster/)仍介绍附着、解除、烘焙和时间条流程。[Autodesk应用商店帮助页](https://apps.autodesk.com/MAYA/en/Detail/HelpDoc?appId=3374365102069298437&appLang=en&mode=live&os=Win64)列出1.3.4，并注明修复骨骼方向在烘焙时的问题。该页面没有给出可读源码或明确的Maya2025兼容范围。本工程已完整读取旧版38个函数，后续需要检查新版许可与实际兼容性，再决定独立迁移或接入。

2026-10-12 继续核对CurveFilter。原包仅提供5行入口、两个字节码文件、Qt界面文件和一条知乎文章链接。界面文件可以确认Dampen、Butterworth、Smooth、Twinner、Simplify五个选项，以及滑块和恢复按钮。该文章链接在本次网页读取中不可访问；精确搜索也没有找到作者公开的可读实现。工程没有运行或反编译字节码，目前无法据此确认五种算法的具体参数与边界行为。

2026-10-13 核对 Dmitrii Kolpakov 的 [reParent Pro 作者产品页](https://dkolpakov.gumroad.com/l/reParentPro)。页面列出 2.6.7 版及分开的个人和席位授权，并把兼容版本列到 Maya 2024；页面没有确认 Maya 2025 支持。包内 1.5.1 的 MEL 文件标注作者和版权，但没有开放许可。本工程只依据静态阅读重建功能，没有安装或复制作者新版。
