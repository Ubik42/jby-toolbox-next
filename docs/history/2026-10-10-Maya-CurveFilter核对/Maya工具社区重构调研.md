# 社区重构核对

核对日期为 2026-10-10。当前工程目标已改为 Maya 2025、Python 3.11 与 PySide6。

本次检索使用“劲爆羊”“劲爆羊工具盒”“Python3”“PySide6”“重构”“重写”“MS_Toolkit”“MSTools”和英文名称组合，并补充查询 GitHub 仓库搜索接口。普通网页检索在多个精确组合下给出无关结果，因此工程同时核对仓库状态。

GitHub 搜索“劲爆羊”找到 [lsal-dev/LsTools](https://github.com/lsal-dev/LsTools)。该仓库的 description 为“劲爆羊工具盒复刻”。GitHub 页面明确显示仓库为空。本机 `git ls-remote ... HEAD` 没有返回提交，浅克隆也提示空仓库。该项目当前没有可阅读源码、提交或可验证安装包。

GitHub 的 `Jinbaoyang maya` 与 `MS_Toolkit maya` 仓库搜索结果为 0。`MSTools maya` 找到 [mitchellsimmons/msTools](https://github.com/mitchellsimmons/msTools)，其说明是通用 Maya API 工具库。仓库名称相似，当前证据没有表明它是劲爆羊工具盒重构。

本次核对尚未找到可直接接手、包含实际源码的整套 Python 3／PySide6 重构。这一结论限定于公开检索和已核对的仓库。私人群内或未公开工程仍可能存在。

后续迁移时，开发者应逐工具查询作者上游的新版代码与许可。已有受维护工具适合以独立依赖接入；小型旧脚本适合按已读取的算法重写。工程应记录这种选择与来源覆盖关系。

空仓库快照位置：D:/3D/_tools/_reference/_maya/LsTools。该目录保留 remote 信息，供后续核对。

2026-10-11 再次查看 LsTools 的 GitHub 页面，页面仍明确显示仓库为空。本次复查未扩大到所有社区站点；上述整套重构结论仍以已记录的公开检索范围为准。
