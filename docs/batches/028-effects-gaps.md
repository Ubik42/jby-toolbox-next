# 批次 028：特效缺口补齐

补齐批次 021 中 4 个 partial 来源缺少的功能。没有新增工具 id，都在原入口上增加带默认值的关键字参数（默认值保持原行为），新表单字段、说明和来源文字放在 `work/spec-028-effects-gaps.json` 的 `form_updates` / `help_updates` / `source_updates` 中。

## bf2f6c60ba72 粒子爆炸工具 → `particle.explosion`

原文件：`resource/tools/animate8/动画/粒子爆炸工具.mel`（884 行，GBK）。本批读取 L561-883。

- L604：`solidShatter(name, 5, 1, 1, 0, 0, 1, 1, 3, "shapes", 0, 0)` 把 3×3×3、5 段细分的方块碎成 5 块；L612-626 把第 2 块移出作为碎块粒子的替换物体；L742-744 碎块组放大 3 倍。Maya 2025 仍自带 `scripts/others/solidShatter.mel`（polyBoolOp 切割，可撤销），所以直接调用它，碎块数量和随机种子做成参数（`shatter`、`shards`、`seed`）。
- L745-790：每个碎块和替换物体执行 `Fire`，再改 startFrame 20、fireLifespan 2.4、fireSpeed 98、fireSpread 0.24；替换物体用更大的火焰。Maya 2025 仍自带 `fireEffect.mel`，用 `fireEffect(name, obj, "surface")` 创建后写入同样的数值，新建的顶层节点收进 `名称_flame_grp`（`fire`）。
- L765-771：碎块加 `rigidBody -active`，随机冲量和冲量位置，关闭刚体碰撞。按原数值用旧版 `rigidBody` 实现（`rigid`，需要开启碎裂）。
- L627-725：碎块粒子自身发射烟尾，`addPP -atr rate` 建逐粒子发射率，创建时 80、运行时每帧减 0.8，云材质与 ramp 按原值。实现为 `debris_smoke`。
- L832-879：有碰撞体时 `event -die 0 -count 0`，运行时表达式读 `event>0` 停止旋转并降低烟尾发射率。`event` 命令不可撤销；验证发现给粒子加名为 `event` 的 doubleArray 属性后，Maya 会自动写入每粒子碰撞次数，效果相同，因此改用该属性。原工具未命中时每帧累加转速，这里不累加。

## 55afc9240c6a 粒子替换浮雕工具 → `particle.texture_relief`

原文件：`resource/tools/animate8/动画/粒子替换浮雕工具.mel`（348 行，GBK）。关键行 L120-150、L179-230、L236-306。

- L133-150：平面外加控制圆，属性 multiH、cut、showObj、showInstance、showParticle。新增 `mode`：`live`（实时物体）、`particles`（粒子替换）、`both`，原 `bake` 为默认值。控制器 `平面名_reliefCon` 用父约束和缩放约束跟随平面，不改变用户平面的层级（原工具把平面放到控制器下）。
- L250-290：原工具每个物体一个表达式调用 `colorAtPoint`。这里合并为一个表达式：一次 `colorAtPoint` 取全部 UV，按 `亮度×multiH+0.1`、cut 隐藏黑色写 scaleY 与 visibility。
- L78-230：原工具用发射器播放到满数、goal 到平面、逐粒子表达式取色、实例沿定位器瞄准。这里直接在网格点创建粒子，goalU / goalV 逐粒子值通过 `particle -e` 写入后 `saveInitialState`（直接写 `goalU0` 会在解算重置时丢失）；实例用逐粒子旋转让 Y 轴沿法线，Y 缩放与物体模式一致（原粒子模式是 X 轴加 1，统一为 Y 轴加 0.1）。
- 修正 `_surface_grid` 的旧问题：`MPointArray` 元素在数组释放后失效，导致实例位置为随机值；现在复制为独立 `MPoint`。

## a848d41093f5 路径生长动力学动画工具 → `animation.path_growth`

原文件：`resource/tools/animate8/动画/路径生长动力学动画工具.mel`（480 行，GBK）。关键行 L166-176、L254-280、L293-420。

- L168-173、L254-280：grow_edit 为真时，表达式在第 1 帧执行 `keyframe -timeChange` 改写路径关键帧。表达式里编辑关键帧会破坏撤销，这里改为 `live_timing`：组上的 grow_startCenter / grow_startRange / grow_endCenter / grow_endRange / grow_seed 驱动表达式，`seed(grow_seed*1000+序号)` 后按原公式取整得到开始和结束帧，用 smoothstep 代替样条关键帧。改 grow_seed 即重新随机。
- L293-420：飘动选项。`dynCreateSoft 1 0 1 1 0` 让原曲线变软体、复制件作为目标（权重 1）；定位器约束到生长物体，运行时表达式在距离小于 1 时把 goalPP 设为 part_goalPP；每条曲线一个扰乱场，表达式每帧在 field_* 范围内随机强度、相位速度和频率；`spring -wl 2` 弹簧。按原逻辑重建（`flutter` 及 6 个范围参数）。释放距离改为属性 `part_releaseDistance`，默认 1。
- 定位器位置必须像原工具一样用 `getAttr` 读取：直接连接会形成“粒子→曲线→motionPath→物体→定位器→粒子”的依赖环，解算停住。

## c23695f5be36 神级真实摄像机 → `camera.crane_rig`

原资产：`resource/scripts/camRig.ma`（2105 行）。关键行 L1135-1172、L1374-1378、L1453-1574、L1972-2041（轨道），L1036-1135、L1904-1945、L189（关节与显示）。

- 轨道：原资产用 bend 变形 NURBS 面，pointOnSurfaceInfo 取点，aimConstraint 以法线为目标、切线为上方向确定朝向，cam_pan_zero 父约束到该点；curve_arc 控制弯曲，curve_lenth 控制长度。这里用单位长度 NURBS 条 + bend（-1~1 覆盖全长），组缩放 = trackLength，trackArc（度）经 unitConversion 接到 curvature，180 度时闭合成圆；trackPosition / trackLength + 0.5 经 clamp 接到 U 参数。朝向沿用原资产的 aimConstraint 用法（`track`、`track_length`、`track_arc`）。
- 关节臂：root 父约束到平移控制器，arm 点约束到升降、方向约束到摇臂滚转，tip 父约束到机头；主控制器 jointDisplay（普通 / 模板 / 参考，默认参考）接骨骼和轨道的 overrideDisplayType（`joints`）。

## 状态

4 个来源均改为 full。验证脚本 `validation/batch028-effects-gaps.py`（32 项），批次 021 的原验证仍全部通过。
