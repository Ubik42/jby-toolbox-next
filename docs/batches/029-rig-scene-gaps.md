# 029 曲面拉伸绑定与场景诊断补齐

## ca29f265f828 一键曲面拉伸绑定（rig.ribbonize）

- 原文件：`MSTools/MST_DATA/scripts/ao_ribbonizer.py`（639 行，Orkhan Ashrafov 2018，只有版权声明）。
- 关键行号：周期判断 255-261；`param_from_length` 119-160（周期曲线按 count 等分，开放曲线按 count-1 等分）；毛囊与绑定骨骼 298-323；临时毛囊放置控制器与控制骨骼 329-397；约束方式 418-425；wire 模式 429-462；蒙皮模式 464-467；FK 511-554（周期曲面跳过）。
- 迁移处理：开放曲面且使用蒙皮时，行为不变，仍调用 jt.ribbon。周期曲面或 `deformer='wire'` 时，`surface_chain_rigs._native_ribbon` 按原结构构建：`<前缀>_ribbon_grp` 下有隐藏的 `rig_grp`（曲面、毛囊、控制骨骼、wire 曲线）和总控制器 `ctrl_main`（位于包围盒中心，sx 同步 sy/sz，并驱动毛囊缩放和 wire 的 scale[0]）。采样按弧长等分，U 方向闭合时用 1/n，接缝处不重复。控制骨骼由控制器 parentConstraint + scaleConstraint 驱动。
- wire 模式：曲线经过 2n-1 个弧长采样点（n=2 时为一次曲线），每个控制器位置加一个 dropoffLocator，控制器 rotateX 连接 `wireLocatorTwist[i]`，控制骨骼按 dr=2、mi=2 蒙皮到曲线。
- 差异：
  - 周期曲面加 wire 时，原工具按开放方式采样，首尾点重合；本工程采样 2n 个点后用 closeCurve 得到周期曲线。
  - 蒙皮矩阵沿用 jt.ribbon 的做法，用 multMatrix 换算到绑定根节点的初始空间，所以移动根节点不会让曲面变形两次。
  - 控制器形状使用圆环。
  - 原工具在入口处冻结变换并删除曲面历史；本工程拒绝已有 skinCluster 或 wire 的曲面，不修改曲面的变换。
- 原来周期曲面会被拒绝。batch019 中的 `ribbon-periodic-rejected` 断言与新行为冲突，合并时应删除或改为构建成功的检查。

## 54fc14c3681b 场景诊断工具（scene.diagnose）

- 原文件：`MSTools/MST_DATA/scripts/ZCheck_JBY.py`（616 行，劲爆羊，没有许可声明）。
- 星级评分：`theValueUP(MUL, ADD)` 344-347 按 `score = score*MUL + ADD` 累计“毒性指数”。权重如下：丢失贴图 2，中文贴图路径 87（代理内为 66），蒙皮未冻结 23，顶层过多 10，引用渲染层 425，引用显示层 75，按面材质 29，重名 2，多冒号 13，未知节点 6，嵌套引用 15，中文工程目录 ×3+359，中文用户名 ×2+475，多余 persp 43，临时节点 5。检查顺序见 216-305。324-338 的阈值为：小于 2 为 6 星（神话），小于 20 为 5 星，小于 150 为 4 星，小于 300 为 3 星，小于 2000 为 2 星，小于 60000 为 1 星，其余为 0 星（毒瘤）。本工程用 `rate_issues` 按同一顺序和权重计算，结果写入 `DiagnosisResult.score/stars/rating`，并附在消息末尾。原工具没有的“丢失代理文件/中文代理路径”检查沿用代理内贴图的权重 2/66。
- .ass 贴图（360-380）：原工具用 Arnold API 加载 .ass，取 `MayaFile` 节点的 `filename`。新模块 `features/proxy_textures.py` 按文本逐行读取 .ass 和 .ass.gz（也按 gzip 魔数识别），取 `image`、`MayaFile`、`MayaPsdFile` 节点块中的 `filename`。选项 `use_arnold_api` 使用 Arnold 7 的 universe API（AiUniverse + AiASSLoad），失败时回退到文本读取。在纯 Arnold 中，API 看不到 mtoa 专有的 `MayaFile` 节点；文本读取没有这个限制。相对路径先按 .ass 所在目录解析。只有未知 `<token>` 的路径不判断是否丢失。
- Redshift 代理（386-411）：原工具只用正则扫描二进制内容中 `\x00\x00\x00` 加盘符路径和 `//数字` 网络路径，排除反斜杠和 `_map_auto`。它调用的 `readFileCode2` 在原文件中没有定义，所以这一分支在原工具中会出错。本工程用 mmap 按字节执行同一扫描，`fileName` 从 `RedshiftProxyMesh` 节点读取。网络路径只检查中文字符，与原工具一样不检查是否存在。
- decided：不解析 .rs 二进制结构。本机没有 redshift4maya，`RedshiftProxyMesh` 节点分支没有在 Maya 中验证，字节扫描用合成文件验证。
