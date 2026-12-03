"""Chinese parameter definitions for explicit, verified tool functions."""
FORMS = {
    'rig.ik_control':[('radius','控制器大小','float',1.,.001,1000.),('method','创建方式','choice','constraint',[('父子约束','constraint'),('父子关系','parent')])],
    'rig.single_ik':[('radius','控制器大小','float',1.,.001,1000.),('master','总控制器','source','','可选；使用 X 缩放补偿'),('master_aux','第二缩放控制器','source','','可选；原工具中的 LocAll 控制器')],
    'rig.distribute_rotation':[('start','起始控制器','source','',''),('end','结束控制器','source','',''),('axes','控制轴向','text','XYZ','例如 X 或 YZ')],
    'rig.distribute_scale':[('start','起始控制器','source','',''),('end','结束控制器','source','',''),('axes','控制轴向','text','XYZ','例如 X 或 YZ')],
    'joint.twist':[('count','次级关节段数','int',3,1,1000)],
    'attribute.batch_scalar':[('assignments','属性与数值','text','translateX=0 visibility=1','多个 属性名=数值 用空格分开')],
    'attribute.batch_vector':[('attribute','属性名','text','translate',''),('values','两个或三个数值','text','0 0 0','数值用空格分开')],
    'attribute.clone_connect':[('controller','控制器','source','','载入控制器，再选择目标物体'),('attributes','属性名','optional_words','','留空使用通道盒选择；多个属性用空格分开'),('connect','连接属性','bool',True),('replace','替换已有输入','bool',True),('minimum','新属性最小值','optional_number','','留空表示不限'),('maximum','新属性最大值','optional_number','','留空表示不限')],
    'skin.bezier': [('curve','权重曲线','bezier',None),('mode','解算模式','choice','soft',[('次级 · 软选择','soft'),('关节 · 两骨骼过渡','joint'),('脊椎','spine'),('背带','belt'),('眉毛 · X 方向','brow'),('裙子 · 距离分配','cloth'),('眼皮 · 拓扑分区','eye')]),
                    ('mesh','蒙皮模型','source','','留空使用当前选择'),('target','绘制骨骼','source','','次级和关节模式；留空使用 Maya 当前绘制骨骼'),('influences','可编辑骨骼','optional_words','','留空使用未锁定骨骼；多个名称用空格分开'),('radius','半径比例','float',1.,.001,1000.),('live','实时解算','bool',False)],
    'rig.fk_skin': [('radius','控制器半径','float',1.0,0.001,1000.0),('align_end','末端朝向与前一关节一致','bool',True),('master_rotation','添加整链旋转与显示属性','bool',True)],
    'skin.copy': [('source','来源蒙皮模型','source','','留空时使用当前选择中的第一个模型'),
                  ('descendants','包含目标子层级','bool',True),('bind_missing','绑定未蒙皮目标','bool',True),
                  ('association','骨骼匹配方式','choice','name',[('名称优先，距离补充','name'),('按影响骨骼顺序','oneToOne'),('仅按最近骨骼','closestJoint'),('skinMagic 名称、距离、顺序补充','legacy'),('标签优先，距离补充','label')]),
                  ('surface','表面匹配方式','choice','closestPoint',[('最近表面点','closestPoint'),('最近模型点','closestComponent'),('射线投射','rayCast')])],
    'cluster.falloff': [('mesh','变形模型','source','','载入模型，再选择一个或多个簇控制节点'),('radius','影响半径','float',0.5,0.001,100000.0),('mouth','嘴巴模式 · 沿拓扑扩展','bool',False)],
    'cluster.mirror': [('mesh','变形模型','source','','载入模型，再选择簇控制节点'),('axis','世界镜像轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),
                       ('direction','复制方向','choice','positive_to_negative',[('正侧到负侧','positive_to_negative'),('负侧到正侧','negative_to_positive')])],
    'cluster.copy': [('mesh','变形模型','source','',''),('source','来源簇','source','','可以指定控制节点或 cluster 节点'),('target','目标簇','source','',''),
                     ('mirror','镜像后拷贝','bool',True),('axis','世界镜像轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')])],
    'cluster.paint': [('mesh','变形模型','source','',''),('deformer','变形簇','source','','留空使用当前选择')],
    'wire.paint': [('mesh','变形模型','source','',''),('deformer','变形曲线','source','','留空使用当前选择')],
    'attachment.rivet': [('u','边间 U 比例','float',0.5,0.0,1.0),('v','边上 V 比例','float',0.5,0.0,1.0),('name','附着点名称','text','rivet','')],
    'attachment.tracking_joints': [('radius','关节半径','float',1.0,0.001,1000.0),('prefix','骨骼名称前缀','text','track_joint',''),
                                 ('uv_set','UV 集名称','text','','留空使用当前 UV 集')],
    'attachment.follicle': [('source','附着模型','source','','载入来源模型，再选择要附着的物体'),('keep_position','保持物体原位置','bool',True),
                            ('uv_set','UV 集名称','text','','留空使用当前 UV 集')],
    'joint.draw': [('segments','骨骼段数','int',10,1,1000),('prefix','名称前缀','text','draw_joint',''),
                    ('radius','关节半径','float',1.0,0.001,1000.0),('delete_curve','生成后删除绘制曲线','bool',True)],
    'rig.fk': [('radius','控制器半径','float',1.0,0.001,1000.0),
               ('hierarchy','控制整个子层级','bool',False), ('include_ends','包含末端关节','bool',False),
               ('master_rotation','添加整链旋转与显示属性','bool',True)],
    'joint.insert': [('count','每段插入关节数','int',1,1,1000)],
    'joint.mirror': [('plane','镜像平面','choice','YZ',[('YZ · 左右','YZ'),('XY · 前后','XY'),('XZ · 上下','XZ')]),
                     ('behavior','镜像旋转行为','bool',True), ('search','查找文字','text','_l_',''),
                     ('replacement','替换文字','text','_r_','')],
    'joint.from_curve': [('mode','生成方式','choice','arc',[('按曲线长度均匀分布','arc'),('按参数均匀分布','parameter'),('每个 CV 一个关节','cv')]),
                         ('segments','骨骼段数','int',10,1,1000),('prefix','名称前缀','text','curve_joint',''),
                         ('radius','关节半径','float',1.0,0.001,1000.0),('orient','沿骨骼方向设置轴向','bool',True)],
    'curve.rebuild_joints': [('spacing','曲线点间距','float',1.0,0.001,10000.0),('linear','重建为线性曲线','bool',False),
                            ('create_joints','同时创建 CV 骨骼链','bool',False),('prefix','骨骼名称前缀','text','curve_joint',''),
                            ('radius','关节半径','float',1.0,0.001,1000.0)],
    'controller.color': [('index', '颜色索引', 'int', 6, 0, 31)],
    'controller.select_children': [],
    'attribute.reset': [('attributes', '属性名', 'optional_words', '', '留空时优先使用通道盒选择；其余情况恢复可动画属性')],
    'controller.scale_shape': [('factor', '缩放比例', 'float', 1.0, 0.001, 1000.0)],
    'node.lock': [('locked', '锁定节点', 'bool', False), ('descendants', '包含子层级', 'bool', False)],
    'joint.display': [('style', '显示方式', 'choice', 0, [('正常关节', 0), ('多子关节', 1), ('隐藏关节', 2)]),
                      ('descendants', '包含子关节', 'bool', False)],
    'attribute.add_numeric': [('names', '属性名', 'words', '', '多个名称用空格分开'),
                              ('kind', '属性类型', 'choice', 'double', [('浮点数', 'double'), ('整数', 'long'), ('布尔值', 'bool')]),
                              ('default', '默认值', 'float', 0.0, -1e9, 1e9),
                              ('minimum', '最小值', 'optional_number', '', '留空表示不限'),
                              ('maximum', '最大值', 'optional_number', '', '留空表示不限')],
    'attribute.connect': [('source', '来源属性', 'source', '', '例如 control.translateX'),
                          ('target_attribute', '目标属性', 'text', 'translateX', ''),
                          ('replace', '替换已有输入', 'bool', False)],
    'name.rename': [('mode', '重命名方式', 'choice', 'number', [('名称与编号', 'number'), ('# 名称模板', 'template'), ('指定位置插入', 'insert'), ('添加前缀', 'prefix'), ('添加后缀', 'suffix'),
                   ('查找替换', 'replace'), ('裁剪字符', 'trim'), ('移除 pasted__', 'remove_pasted')]),
                   ('text', '名称／查找文字', 'text', 'control', ''),
                   ('replacement', '替换文字', 'text', '', ''),
                   ('start', '开始编号', 'int', 1, 0, 1000000), ('padding', '编号位数', 'int', 2, 0, 32),
                   ('lettering', '使用字母编号', 'bool', False),
                   ('step','数字编号步长','int',1,-1000000,1000000),('letter_start','开始字母（可留空）','text','','留空按开始编号；用户可以填写 A 到 Z'),('uppercase','使用大写字母','bool',True),
                   ('insert_at','插入位置（从零开始）','int',1,0,1000),('search','前缀／后缀／插入前的查找文字','text','','可留空；工具先替换，再添加文字'),('case_sensitive','查找区分大小写','bool',True),('regex','查找使用正则表达式','bool',False),
                   ('trim_start', '移除开头字符', 'int', 0, 0, 1000), ('trim_end', '移除末尾字符', 'int', 0, 0, 1000),
                   ('scope', '作用范围', 'choice', 'selected', [('当前选择', 'selected'), ('选择的子层级', 'hierarchy'), ('整个场景', 'scene')])],
    'name.select': [('pattern', '名称规则', 'text', '*_Ctrl', '使用 * 匹配任意文字'),
                     ('scope', '作用范围', 'choice', 'scene', [('整个场景', 'scene'), ('当前选择', 'selected'), ('选择的子层级', 'hierarchy')])],
    'controller.replace_shape': [('source', '来源控制器', 'source', '', '载入来源后，再选择要替换的目标控制器')],
}

HELP = {
    'rig.ik_control':'工具为所选物体创建方形控制器和两个偏移组。父子约束保留原层级；父子关系把物体放到控制器下。',
    'rig.single_ik':'请选择沿 X 轴排列的起始关节。工具创建两端控制器、IK 与拉伸上下限。总控制器和第二控制器的 X 缩放用于补偿整体缩放。',
    'rig.distribute_rotation':'请按顺序选择被控制物体，并载入两端控制器。工具按平滑权重混合两端的旋转通道。结束控制器的 rotBias 属性可调整权重。',
    'rig.distribute_scale':'请按顺序选择被控制物体，并载入两端控制器。工具按平滑权重混合两端的缩放通道。结束控制器的 sclBias 属性可调整权重。',
    'joint.twist':'请选择各骨骼段的起始关节。工具在段内均匀放置次级关节，并逐段抵消起始关节的 X 旋转。',
    'attribute.batch_scalar':'用户可以同时设置多个单值数值属性。工具报告缺少属性的物体，并检查锁定、输入连接和数值范围。',
    'attribute.batch_vector':'用户可以批量设置二元或三元数值属性，例如 translate、rotate 和 scale。',
    'attribute.clone_connect':'工具使用最后一个目标的属性类型，在控制器上创建同名属性。用户可以只创建属性，或替换目标的已有输入。',
    'skin.bezier': '用户拖动曲线控制点，再解算七种权重分布。次级与关节模式会修改指定绘制骨骼，并把剩余权重分配给未锁定背景骨骼。其他锁定骨骼保持原值。实时模式会固定输入；每次更新都可以撤销。',
    'rig.fk_skin': '工具会为单链骨骼创建 FK 控制器、曲线簇和独立蒙皮骨骼。用户可以移动或旋转控制器；蒙皮骨骼会沿曲线切线转向。用户应使用新生成的 BJTA 骨骼蒙皮。',
    'skin.copy': '工具会把来源权重复制到目标模型或组。工具可以为未蒙皮目标绑定来源骨骼。默认按名称匹配骨骼，目标已有的锁定权重会在执行前报出。',
    'cluster.falloff': '工具会按簇控制点到模型点的距离设置平滑衰减。嘴巴模式会沿连接的拓扑扩展成员区域，避免影响邻近的独立表面。',
    'cluster.mirror': '工具会把来源一侧的簇权重复制到世界原点另一侧的最近模型点。中心线与来源一侧的权重保持原值。',
    'cluster.copy': '工具会拷贝两个簇在同一模型上的权重。镜像模式会沿指定世界轴反射来源位置，并清零目标模型上的旧权重。',
    'cluster.paint': '工具会保留已有簇权重，并把未加入的模型点以零权重加入成员集，再打开 Maya 原生权重笔刷。',
    'wire.paint': '工具会保留已有线变形权重，并把未加入的模型点以零权重加入成员集，再打开 Maya 原生权重笔刷。',
    'attachment.rivet': '用户应选择同一模型的两条边，或一个曲面参数点。附着点的位置与朝向会随来源变形更新。曲面点直接使用所选参数。',
    'attachment.tracking_joints': '工具会为选中的模型顶点建立跟踪骨骼。顶点需要有效 UV；工具会报告具有多组 UV 的接缝点。',
    'attachment.follicle': '工具会为目标物体建立表面毛囊与父约束。保持原位置会保留初始变换；关闭此项会把物体移到表面，并保留初始朝向。',
    'joint.draw': '用户点击开始后，可以在 Maya 视图中绘制曲线。工具会在鼠标释放且曲线稳定后生成骨骼链。停止、切换工具、换场景或关闭工作台会清理绘制事件。',
    'rig.fk': '工具会创建两层偏移组和 FK 控制器。层级模式会连接控制器父子关系；整链属性位于最后一个控制器。已有驱动的关节会在创建前报出。',
    'joint.insert': '工具会在选中关节与其唯一直接子关节之间均匀插段。工具保留原子关节的世界变换。用户应在蒙皮与约束前完成骨架编辑。',
    'joint.mirror': '工具会镜像选中的关节子树，并合并重复的子层级选择。Maya 会为已有同名节点生成可用名称。',
    'joint.from_curve': '工具会为每条曲线生成独立骨骼链，并保留原曲线。段数 10 会生成 11 个关节；CV 模式使用原 CV 数量。',
    'curve.rebuild_joints': '工具会修改所选开放曲线。线性模式按间距生成折线；曲线模式重建三次曲线并整理端部 CV。工具可以同时创建骨骼链。',
    'controller.color': '工具会修改曲线 shape 与关节的索引颜色，并保留当前选择。',
    'controller.select_children': '工具会选择根节点与子层级中的曲线控制器，并合并重复项。',
    'attribute.reset': '工具会恢复属性默认值。锁定属性、已有输入连接与非数值属性会列入跳过结果。',
    'controller.scale_shape': '工具围绕曲线本地原点缩放控制点。控制器的位置、旋转与缩放保持原值。',
    'node.lock': '工具会设置 Maya 节点锁定状态。引用节点会保留原状态。',
    'joint.display': '工具会设置关节绘制模式。工具可以同时处理选中的整个子层级。',
    'attribute.add_numeric': '工具会添加数值属性，并保留已经存在的属性。默认值应位于指定范围内。',
    'attribute.connect': '工具会把一个数值属性连接到多个目标。工具默认保留目标已有输入。',
    'name.rename': '工具先生成名称预览，再应用改名。命名空间会保留。名称冲突会在执行前显示。',
    'name.select': '工具按名称规则选择节点。*_Ctrl 匹配以 _Ctrl 结尾的节点。',
    'controller.replace_shape': '工具会复制来源曲线的本地形状，并保留目标 transform 与显示输入。具有几何依赖的目标会列入跳过结果。',
}

SOURCES = {
    'rig.ik_control':'Animate8 · 老船 · IK 控制器；原文件声明限学习与个人创作，商用需授权',
    'rig.single_ik':'Animate8 · 老船 · 单段双控制器 IK；原文件声明限学习与个人创作，商用需授权',
    'rig.distribute_rotation':'Animate8 · 老船 · 旋转属性整合；原文件声明限学习与个人创作，商用需授权',
    'rig.distribute_scale':'Animate8 · 老船 · 缩放属性整合；原文件声明限学习与个人创作，商用需授权',
    'joint.twist':'Animate8 · 老船 · 次级扭曲关节；原文件声明限学习与个人创作，商用需授权',
    'attribute.batch_scalar':'Animate8 · 老船 · 批量属性编辑；原文件声明限学习与个人创作，商用需授权',
    'attribute.batch_vector':'Animate8 · 老船 · 批量属性编辑；原文件声明限学习与个人创作，商用需授权',
    'attribute.clone_connect':'Animate8 · 老船 · 替换添加属性连接；原文件声明限学习与个人创作，商用需授权',
    'skin.bezier': '劲爆羊工具盒 · weights/compute.py、weight.py、ui.py；原副本未提供完整许可声明',
    'rig.fk_skin': '老船／Animate8 · FK 单关节蒙皮绑定工具',
    'skin.copy': '劲爆羊／大肥羊／Animate8 · 三个蒙皮权重复制来源',
    'cluster.falloff': '老船／Animate8 · 编辑簇权重工具',
    'cluster.mirror': '老船／Animate8 · 镜像簇权重工具',
    'cluster.copy': '老船／Animate8 · 拷贝簇权重工具',
    'cluster.paint': '老船／Animate8 · MAYA 簇权重绘制工具',
    'wire.paint': '老船／Animate8 · 线变形权重绘制工具',
    'attachment.rivet': '劲爆羊工具盒 · Rivet 20070620',
    'attachment.tracking_joints': '大肥羊 · 批量建立跟踪骨骼',
    'attachment.follicle': '老船／Animate8 · 毛囊附着绑定工具',
    'joint.draw': '老船／Animate8 · 关节绘制工具',
    'rig.fk': '老船／Animate8 · 关节 FK 控制绑定工具',
    'joint.insert': '大肥羊 · 增加骨骼段数大法',
    'joint.mirror': '老船／Animate8 · 批量镜像关节工具',
    'joint.from_curve': '老船／Animate8 · 曲线关节生成工具',
    'curve.rebuild_joints': '老船／Animate8 · 曲线关节生成工具；CVjnt · 骨骼平均添加段数',
    'name.rename': 'Igor Silva · ig_EzRename 1.2 · GPL-3.0-or-later',
    'name.select': 'Igor Silva · ig_EzRename 1.2 · GPL-3.0-or-later',
    'controller.replace_shape': '老船／Animate8 · 替换曲线控制器形态工具',
    'controller.color': '劲爆羊工具盒 · 批量设置控制器颜色',
    'controller.select_children': '劲爆羊工具盒 · 子控制器选择',
    'attribute.reset': '劲爆羊工具盒 · 属性默认值恢复',
    'controller.scale_shape': '老船／Animate8 · 曲线形态缩放工具',
    'node.lock': '老船／Animate8 · 解锁工具',
    'joint.display': '老船／Animate8 · 关节显示模式工具',
    'attribute.add_numeric': '老船／Animate8 · 批量添加属性工具',
    'attribute.connect': '老船／Animate8 · 批量连接属性工具',
}


FORMS.update({
    'rig.ikfk': [('segments','骨骼段数','int',2,1,10),
        ('radius','控制器大小','float',1.0,0.001,10000),
        ('create_fk','同时创建 FK 控制器','bool',True),
        ('hand_mode','保留末端手部关节','bool',False),
        ('spring','使用弹簧求解器','bool',False),
        ('master','总控制器（可留空）','source','','工具使用总控制器的 Y 缩放补偿整体缩放')],
    'rig.ikfk_match': [('configuration','绑定来源','choice','internal',[('本工程生成的绑定','internal'),('已有外部绑定','external')]),
        ('controller','切换控制器','source','','本工程绑定可选择 IK 控制器，或载入切换控制器'),
        ('attribute','数值切换属性','text','ikfk','属性值 0 对应 FK，10 对应 IK'),
        ('ik_control','IK 控制器','source','','外部绑定需要填写'),
        ('pole_control','极向量控制器','source','','外部绑定需要填写'),
        ('fk_controls','FK 控制器（根到末端）','nodes','','请按骨骼顺序载入多个控制器'),
        ('joints','绑定关节（根到末端）','nodes','','数量与 FK 控制器一致'),
        ('automatic','配置后启动自动切换','bool',True)],
    'rig.ikfk_switch': [('controller','绑定控制器','source','','留空时使用当前选择'),
        ('mode','切换到','choice','toggle',[('另一种模式','toggle'),('IK','ik'),('FK','fk')]),
        ('key','同时设置关键帧','bool',False)],
})
HELP.update({
    'rig.ikfk':'请选择沿本地 X 轴排列的骨骼链起点。工具创建 IK、极向量与 FK 控制器。骨骼段数表示起点到末端之间的段数。弹簧模式适合多段链。',
    'rig.ikfk_match':'本工程绑定只需指定一个绑定控制器。外部绑定需要按根到末端的顺序载入 FK 控制器与对应关节。配置后，用户可以修改 ikfkSwitch 属性或选择自动切换环。自动服务会继续运行，直到用户停止服务或退出 Maya。',
    'rig.ikfk_switch':'工具先匹配控制器，再切换 IK/FK。设置关键帧会保存控制器、切换属性和必要的求解器状态。工具会检查完整骨骼姿态；失败时会恢复本次改动。',
})
SOURCES.update({
    'rig.ikfk':'Animate8 · 老船 · IKFK 切换绑定工具；原文件声明限学习与个人创作，商用需授权',
    'rig.ikfk_match':'Animate8 · 老船 · IKFK 无缝切换绑定工具；原文件声明限学习与个人创作，商用需授权',
    'rig.ikfk_switch':'Animate8 · 老船 · IKFK 无缝切换绑定工具；原文件声明限学习与个人创作，商用需授权',
})


FORMS.update({
    'rig.segment_ik': [('segments','骨骼段数','int',2,1,10),
        ('stretch_segments','可拉伸段编号','text','1','段编号从 1 开始；用户可以输入 1 3 或 1,3'),
        ('radius','控制器大小','float',1.0,.001,10000),
        ('create_fk','同时创建 FK 控制器','bool',True),
        ('hand_mode','保留末端手部关节','bool',False),
        ('master','总控制器（可留空）','source','','工具使用总控制器的 Y 缩放补偿整体缩放')],
    'rig.spline_ik': [('control_count','样条控制器数量','int',6,2,50),
        ('radius','控制器大小','float',1.0,.001,10000),
        ('create_fk','同时创建 FK 控制器','bool',True),
        ('master','总控制器（可留空）','source','','用户应载入骨骼层级外的总控制器')],
    'rig.simple_spline_ik': [('control_count','样条控制器数量','int',3,2,5),
        ('radius','控制器大小','float',1.0,.001,10000),
        ('master','总控制器（可留空）','source','','用户应载入骨骼层级外的总控制器')],
})
HELP.update({
    'rig.segment_ik':'请选择骨骼链起点，并输入允许拉伸的段编号。工具只把剩余距离分配给这些段，其余段保持设定长度。用户可以通过末端控制器的 strech 与 shortLimit 属性设置拉伸上下限。',
    'rig.spline_ik':'请选择骨骼链起点。工具创建彼此独立的样条控制器，并可同时创建 FK 控制器。用户可以移动控制器弯曲骨骼。首控制器的 X 旋转控制整链滚转，末控制器的 X 旋转控制扭转。末控制器的 strech 与 shortlength 属性设置拉伸上下限。切换控制器的 ikfk 属性混合 IK 与 FK。曲线简化会调整初始弯曲形状。',
    'rig.simple_spline_ik':'请选择骨骼链起点。工具创建二至五个父子相连的控制器。用户可以移动或旋转控制器弯曲骨骼。首控制器的 X 旋转控制整链滚转，其余控制器的 X 旋转相加后控制扭转。末控制器的 strech、shortlength 与 twistMulti 属性设置拉伸上下限和扭转倍率。曲线简化会调整初始弯曲形状。',
})
SOURCES.update({
    'rig.segment_ik':'Animate8 · 老船 · 分段 IK 骨骼拉伸工具；原文件声明限学习与个人创作，商用需授权',
    'rig.spline_ik':'Animate8 · 老船 · 样条 IK 骨骼拉伸工具；原文件声明限学习与个人创作，商用需授权',
    'rig.simple_spline_ik':'Animate8 · 老船 · 简单样条 IK 骨骼拉伸工具；原文件声明限学习与个人创作，商用需授权',
})

FORMS.update({
    'kk.create': [('shape', '独立重建形状', 'choice', 1, []), ('name', '控制器名称', 'text', 'kk_control', ''), ('upper_group', '创建上层定位组', 'bool', True), ('size', '原始尺寸倍率', 'float', 1., .001, 10000.), ('color', '根节点 Maya 颜色索引', 'int', 15, 0, 31), ('locked_channels', '根节点锁定并隐藏的通道', 'text', '', '用户填写 tx ty tz rx ry rz sx sy sz v；留空时十个标准通道均可编辑')],
    'curve.spring_vertical': [('radius','弹簧半径','float',1.0,.001,10000),
        ('speed','旋转速度','float',1.0,.001,1000),('growth','竖直增长速度','float',1.0,.001,1000),
        ('samples','曲线采样数','int',200,8,1000),('start_frame','开始帧','float',1.0,-100000,100000),
        ('end_frame','结束帧','float',200.0,-100000,100000),('name','名称前缀','text','spring','')],
    'curve.spring_path': [('source','路径曲线','source','','用户可以载入一条曲线，或选择多条曲线后执行'),
        ('radius','弹簧半径','float',1.0,.001,10000),('speed','旋转速度','float',3.0,.001,1000),
        ('samples','曲线采样数','int',200,8,1000),('start_frame','开始帧','float',1.0,-100000,100000),
        ('end_frame','结束帧','float',200.0,-100000,100000),('name','名称前缀','text','pathSpring','')],
    'curve.spring_freeze': [],
})
HELP.update({
    'kk.create': '工具创建一个控制器。用户选择多个对象时，工具使用原生临时父约束计算平均位置和旋转。没有选择时，控制器位于原点。上层组开启时，控制器本地变换归零，定位、颜色和通道设置应用到组。28 种形状通过独立几何公式重建，原始曲线的手工轮廓与采样点仍在对照核验中。',
    'curve.spring_vertical':'工具创建从原点生长的竖直弹簧曲线。控制器的 radius、speed 和 growth 属性分别设置半径、旋转速度和高度增长速度。开始帧与结束帧限制生长时间。曲线使用固定数量的线性采样点；较快的旋转速度需要更多采样点。用户拖动时间轴时，曲线会直接计算当前形状。',
    'curve.spring_path':'工具沿路径长度生成弹簧。控制器的 radius 与 speed 属性设置半径与绕路径旋转的速度。用户修改路径形状或变换时，弹簧会更新。工具以世界 Y 方向确定路径朝向。路径切线接近世界 Y 方向时，Maya 的朝向求解可能出现翻转。较快的旋转速度需要更多采样点。',
    'curve.spring_freeze':'用户应选择本工程生成的弹簧曲线或其控制器。工具固定当前弹簧形状并移除其生成节点。已有曲线点控制器与变形器会继续作用于曲线。用户可以撤销这次操作，恢复实时生成。',
})
SOURCES.update({key:'Animate8 · 老船 · 弹簧曲线生成器工具；原文件声明限学习与个人创作，商用需授权'
    for key in ('curve.spring_vertical','curve.spring_path','curve.spring_freeze')})

FORMS.update({
    'cluster.create_bound': [('mesh','变形模型（可留空）','source','','用户选择模型顶点后执行；载入模型时，顶点应属于该模型'),
        ('radius','影响半径','float',.5,.001,100000),('mouth','嘴巴模式 · 沿拓扑扩展','bool',False),
        ('control_size','控制器大小比例','float',1.0,.001,1000),('prefix','名称前缀','text','cluster',''),
        ('uv_set','UV 集名称','text','','留空使用当前 UV 集')],
    'cluster.refresh_bound': [],
    'cluster.reset_bound': [('mesh','变形模型（可留空）','source','','载入模型时恢复其全部簇控制器；留空时恢复所选簇控制器')],
    'curve.cv_controls': [('control_size','控制器大小比例','float',1.0,.001,1000),('prefix','名称前缀','text','curveCV','')],
    'wire.create_rig': [('mesh','变形模型','source','','用户先载入模型，再选择一条或多条路径曲线'),
        ('control_size','控制器大小比例','float',1.0,.001,1000),('dropoff','衰减距离（0 为自动）','float',0.0,0,100000),
        ('hide_curves','隐藏路径曲线','bool',True),('prefix','名称前缀','text','wire','')],
})
HELP.update({
    'cluster.create_bound':'用户选择模型顶点后执行。工具为每个顶点创建簇和表面跟随控制器。控制器的位移、旋转和缩放驱动模型变形。模型需要有效 UV。工具按影响半径设置平滑权重；嘴巴模式沿连接拓扑确定影响区域。',
    'cluster.refresh_bound':'用户选择本工程生成的簇控制器，并修改其 clusterRadius 或 mouthMode 属性，再执行本工具。工具按每个控制器的当前设置重新计算权重。用户可以撤销权重更新。',
    'cluster.reset_bound':'工具把簇控制器的位移和旋转恢复为零，把缩放恢复为一。用户可以选择个别控制器，或载入模型并恢复该模型的全部簇控制器。工具保留影响半径与权重。',
    'curve.cv_controls':'用户选择一条或多条曲线。工具为每个曲线点创建平移控制器与簇。控制器的本地 X 轴沿相邻曲线点方向。用户可以移动控制器改变对应曲线点，也可以移动控制器总组。',
    'wire.create_rig':'用户载入模型，再选择路径曲线。工具创建曲线点控制器并建立线变形。用户移动控制器时，路径与附近模型会变形。红色首控制器的 distance 属性设置衰减距离。用户可以选择控制器，再使用“绘制线变形权重”调整模型权重。',
})
SOURCES.update({key:'Animate8 · 老船 · 簇变形工具；原文件声明限学习与个人创作，商用需授权'
    for key in ('cluster.create_bound','cluster.refresh_bound','cluster.reset_bound')})
SOURCES.update({key:'Animate8 · 老船 · 线变形工具；原文件声明限学习与个人创作，商用需授权'
    for key in ('curve.cv_controls','wire.create_rig')})

FORMS.update({
    'softmod.movable': [('radius','影响半径','float',1.0,0,100000),('control_size','控制器大小','float',1.0,.001,1000),
        ('prefix','名称前缀','text','softMod','用户选择一个多边形模型，或同一模型上的顶点、边、面')],
    'softmod.surface': [('geometries','变形模型列表（可留空）','nodes','','首个模型用于表面跟随；用户载入模型后，再选择首个模型的顶点或曲面控制点'),
        ('radius','影响半径','float',2.0,0,100000),('control_size','控制器大小','float',1.0,.001,1000),
        ('prefix','名称前缀','text','surfaceSoftMod',''),('uv_set','UV 集名称','text','','多边形模型留空时使用当前 UV 集')],
})
HELP.update({
    'softmod.movable':'用户选择一个多边形模型，或同一模型上的顶点、边、面。蓝色圆环控制影响中心，黄色十字控制模型变形。黄色控制器的 radius 与 scaleValue 的乘积设置影响半径。用户移动中心时，模型保持原位。工具使用空间距离计算衰减。',
    'softmod.surface':'用户选择模型顶点或 NURBS 曲面控制点。工具创建表面跟随控制器和独立参考表面，并按表面距离计算衰减。influenceRadius 设置半径，centerPivX/Y/Z 设置中心偏移，showCenterPivLoc 显示中心定位器。工具会把影响中心投影到参考表面。用户可以移动参考总控制器，改变整个参考系统。',
})
SOURCES.update({
    'softmod.movable':'劲爆羊工具盒 · CreateSoftMode.py；可见源码未明确标注作者与许可',
    'softmod.surface':'Animate8 · 老船 · 软修改变形工具；原文件声明限学习与个人创作，商用需授权',
})

for key in ('rig.variable_fk','rig.variable_ik'):
    FORMS[key]=[('segments','骨骼段数','int',20,3,1000),('control_count','参数控制器数量','int',2,1,1000),
        ('control_size','控制器大小','float',1.,.001,1000),('prefix','名称前缀','text','variable','用户选择一条或多条开放曲线')]
    SOURCES[key]='Dmitry Kryukov · Variable Kinematics 1.4 · BSD 类许可；工具盒尾巴飘带入口'
HELP.update({
    'rig.variable_fk':'用户选择开放曲线。工具创建输出骨骼、总控制器和参数控制器。参数控制器的 position（0–10）设置影响位置，falloff 设置影响范围，旋转驱动范围内的骨骼。总控制器的 length 调整骨骼长度。用户可以把输出骨骼用于蒙皮。',
    'rig.variable_ik':'用户选择开放曲线。路径控制器移动曲线点，参数控制器的 X 旋转驱动局部扭转。position（0–10）设置扭转位置，falloff 设置影响范围。总控制器的 stretch（0–10）设置拉伸比例。工具创建的输出骨骼可以用于蒙皮。',
})

FORMS.update({
    'animation.overlap': [('softness','延迟帧数','float',3.,0,1000),('amplitude','摆动强度','float',1.,.001,1000),
        ('translate','同时处理平移','bool',False),('skip_first','保留首控制器动画','bool',False),
        ('hierarchy','按控制器层级处理','bool',False),('cycle','生成循环动画','bool',False),
        ('wind','加入风','bool',False),('wind_scale','风幅度','float',1.,0,1000),('wind_speed','风速','float',1.,.001,1000),
        ('adaptive_scale','按控制器间距调整强度','bool',True),('on_layer','写入独立动画层','bool',False),
        ('selection_set','创建控制器选择集','bool',True),('keep_debug','保留调试节点','bool',False),
        ('start_frame','开始帧（可留空）','optional_number','','留空使用时间轴选择范围或播放范围'),
        ('end_frame','结束帧（可留空）','optional_number','','留空使用时间轴选择范围或播放范围'),
        ('seed','风的随机种子','int',0,0,2147483647),('prefix','名称前缀','text','overlap','用户按顺序选择控制器，或选择层级起点')],
    'animation.overlap_cleanup': [],
})
HELP.update({
    'animation.overlap':'用户按顺序选择至少两个控制器，或启用层级处理并选择起点。工具按延迟轨迹计算瞄准与扭转，再生成关键帧。风与循环可以一起使用。工具会保留锁定轴、帧范围外的动画和已有约束；已有约束或动画层输入会自动使用独立动画层。用户可以撤销整次生成。',
    'animation.overlap_cleanup':'用户选择延迟跟随控制器、记录节点或调试总组。工具清理所选记录关联的调试节点、选择集和记录。工具保留已生成的动画关键帧与动画层。用户可以撤销清理。',
})
SOURCES.update({key:'Dmitrii Kolpakov · Overlapper 1.1 行为参考；原包可见文本未附开放源码许可；本模块独立实现'
    for key in ('animation.overlap','animation.overlap_cleanup')})

_target_base=('base','基础模型（可留空）','source','','场景只有一组对称记录时可以留空；用户先载入基础模型，再选择目标模型或顶点')
_target_settings=[('axis','对称轴','choice','X',[('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),
    ('tolerance','配对容差','float',.001,.0001,1000),
    ('use_pivot','以模型变换中心为镜像中心','bool',True),
    ('space','计算空间','choice','world',[('世界空间','world'),('模型本地空间','object')])]
FORMS['target.symmetry_map']=[_target_base]+_target_settings+[('prefix','记录名称前缀','text','targetSymmetry','')]
FORMS['target.check_symmetry']=list(_target_settings)
for _key in ('target.mirror_selection','target.select_moved','target.mirror','target.flip','target.reset'):
    FORMS[_key]=[_target_base]
FORMS['target.select_moved'] += [('tolerance','改动容差','float',.001,.0001,1000),('use_alternate','使用替代恢复模型进行比较','bool',True)]
FORMS['target.mirror'] += [('direction','复制方向','choice','negative_to_positive',
    [('负方向复制到正方向','negative_to_positive'),('正方向复制到负方向','positive_to_negative')])]
HELP.update({
    'target.symmetry_map':'用户选择对称基础模型，或载入基础模型。工具把顶点配对关系保存在场景中。基础模型的顶点或连接关系改变后，用户应重新建立记录。世界空间使用模型的变换位置作为中心；本地空间使用原点。关闭变换中心时，工具沿用旧规则：基础配对使用包围盒中心，目标镜像使用原点。',
    'target.check_symmetry':'用户选择目标模型。工具检查指定轴两侧的顶点，并选择没有唯一对应关系的顶点。检查可以独立运行。',
    'target.mirror_selection':'用户先建立基础模型的对称关系，再选择目标顶点。工具选择另一侧对应的顶点。中心顶点与无法配对的顶点保留原选择。',
    'target.select_moved':'用户选择目标模型。工具在本地空间比较目标和基础模型，并选择超过改动容差的顶点。工具检查所选模型的全部顶点。',
    'target.mirror':'用户选择目标模型或顶点。工具按指定方向把形态复制到另一侧，并把中心顶点移到对称平面。目标必须与基础模型具有相同的顶点连接关系。',
    'target.flip':'用户选择目标模型或顶点。工具交换左右形态。用户选择一侧顶点时，工具同时交换对应顶点。工具使用交换前的形态计算结果。',
    'target.reset':'用户选择目标模型或顶点。工具把所选范围恢复到基础模型的本地形态。用户可以撤销整次恢复。',
})
SOURCES.update({key:'Animate8 · 老船 · 混合变形目标模型镜像；原始海外作者未注明；原文件声明限学习与个人创作，商用需授权；本模块独立实现'
    for key in ('target.symmetry_map','target.check_symmetry','target.mirror_selection','target.select_moved','target.mirror','target.flip','target.reset')})

for _key in ('target.copy','target.add','target.subtract'):
    FORMS[_key]=[_target_base,('source','来源目标模型','source','','用户先选择来源，再选择目标；载入两个模型后可以直接执行'),
        ('target','接收目标模型','source','','工具修改此模型的本地顶点形态')]
FORMS['target.revert']=[_target_base,('retention','形态保留比例','retention',1.),('live','实时调整形态','bool',False)]
FORMS['target.revert_base']=[_target_base,('alternate','替代恢复模型','source','','替代模型的顶点编号和连接关系应与基础模型一致'),('clear','恢复使用原基础模型','bool',False)]
FORMS['target.select_side']=[_target_base,('side','选择范围','choice','negative',[('负方向与中心','negative'),('正方向与中心','positive'),('全部顶点','all')])]
HELP.update({
    'target.copy':'用户载入基础、来源与接收目标，或载入基础后先选择来源、再选择目标。工具把来源的本地顶点形态复制给目标。模型应具有相同顶点编号和连接关系。',
    'target.add':'工具计算来源相对基础的顶点位移，再把位移加到目标形态上。基础、来源与目标应为三个独立模型。工具忽略摆放模型的变换。',
    'target.subtract':'工具计算来源相对基础的顶点位移，再从目标形态中减去这些位移。用户可以撤销整次修改。',
    'target.revert':'用户先建立基础对称记录，再选择目标或顶点。保留比例 1 保持开始调整时的形态，0 恢复基础形态；负值或大于 1 的数值产生反向或增强形态。用户开启实时调整后，滑杆始终使用起始快照。用户点击“重新记录当前形态”可以开始新一轮调整。撤销、选择变化或外部修改会停止当前快照。',
    'target.revert_base':'工具为对称记录保存替代恢复模型。比例恢复、完整恢复与改动顶点检查会使用替代模型。镜像配对继续使用原基础模型。用户勾选恢复原基础模型后执行，可以清除替代模型。',
    'target.select_side':'用户选择目标模型。工具按基础模型的顶点位置选择一侧与中心顶点，或选择全部顶点。目标变形不会改变两侧划分。',
})
SOURCES.update({key:'劲爆羊工具盒 · MSTools 表情镜像工具（abSymMesh）；可见源码未附作者与开放源码许可；本模块独立实现'
    for key in ('target.copy','target.add','target.subtract','target.revert','target.revert_base','target.select_side')})

FORMS['target.division_guides']=[('base','基础模型（可留空）','source','','目标只有一个原始中间形状时可以留空'),
    ('target','完整目标模型（可留空）','source','','用户载入目标，或选择一个目标模型'),
    ('divisions','分区数量','int',2,2,20),('axis','分割轴','choice','X',[('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),
    ('tolerance','改动容差','float',.001,.0001,1000),('prefix','名称前缀','text','blendDivision','')]
FORMS['target.divide']=[('record','分割记录或平面（可留空）','source','','用户可以载入记录、目标或分割平面；场景只有一组记录时可以留空'),
    ('destination','接收模型（可留空）','source','','留空使用基础模型所在的有效形状'),
    ('blendshape','已有混合变形节点（可留空）','source','','留空创建新节点；用户应选择节点后载入'),
    ('controllers','现有控制器列表（可留空）','nodes','','数量应与分区数量相同，顺序与分割平面相同'),
    ('create_controls','创建控制器','bool',True),('style','新控制器样式','choice','slider',[('滑杆','slider'),('圆环','circle')]),
    ('positive_direction','使用 Y 平移正方向','bool',True),('keep_targets','保留局部目标模型','bool',False)]
HELP.update({
    'target.division_guides':'用户载入基础模型与完整目标形态。工具按改动区域创建 2–20 个分割平面。用户沿选定轴移动平面，可以改变相邻分区的过渡位置。平面应保持原顺序并留出间距。工具支持多边形模型和两个方向均开放的 NURBS 曲面，并使用模型本地空间计算。',
    'target.divide':'用户调整分割平面后执行。工具按平滑过渡生成局部目标，并创建或追加混合变形节点。全部分区同时开启时会重建完整目标。用户可以创建滑杆或圆环，也可以按顺序载入现有控制器。控制器的 Y 平移驱动分区权重。工具完成后删除分割记录和平面。用户可以撤销整次生成。追加到已有节点时，用户应单独管理原有目标的权重，避免叠加原完整形态。',
})
SOURCES.update({key:'Jingtian Li · BlendShape Divider 1.0；原文件参考 BlendTapper 5.0，未附开放源码许可；本模块独立实现'
    for key in ('target.division_guides','target.divide')})

_corrective_record=('record','雕刻模型或修型记录（可留空）','source','','用户可以载入雕刻副本或记录节点；场景只有一组记录时可以留空')
_corrective_side=('side','目标侧','choice','original',[('原侧目标','original'),('镜像目标','mirror')])
FORMS['corrective.sculpt']=[('mesh','角色模型（可留空）','source','','用户载入蒙皮模型，或选择一个蒙皮模型'),
    ('driver','驱动关节','source','','用户摆好姿势后载入关节'),('controller','FK 控制器（可留空）','source','','关节的旋转有控制器输入时，用户可以载入 FK 控制器，以便恢复姿势'),
    ('hide_original','隐藏原角色模型','bool',True),('prefix','名称前缀','text','corrective','')]
FORMS['corrective.restore_pose']=[_corrective_record]
FORMS['corrective.generate']=[_corrective_record,('blendshape','已有蒙皮前混合变形节点（可留空）','source','','留空创建新节点；已有节点应位于蒙皮之前'),
    ('target_index','更新目标编号（可留空）','optional_number','','留空追加目标；更新已有目标时输入其非负整数编号'),
    ('driver_axis','关节驱动轴','choice','auto',[('自动 · 最大旋转轴','auto'),('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),
    ('neutral_angle','中性角度','float',0.,-36000,36000),('mirror','同时生成镜像目标','bool',False),
    ('mirror_joint','镜像驱动关节（可留空）','source','','留空时工具尝试按名称中的 l/r 或 L/R 推断关节'),
    ('mirror_axis','镜像轴','choice','X',[('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),
    ('delete_sculpt','完成后删除雕刻副本','bool',True),('keep_targets','保留隐藏修型目标','bool',False),
    ('validation_tolerance','结果检查容差','float',.0001,.0001,1)]
FORMS['corrective.key']=[_corrective_record,_corrective_side,('angle','驱动角度','float',0.,-36000,36000),('value','目标权重','float',0.,-10,10)]
FORMS['corrective.weight']=[_corrective_record,_corrective_side,('value','目标权重','float',1.,-10,10)]
HELP.update({
    'corrective.sculpt':'用户摆好角色姿势，载入蒙皮模型与驱动关节。工具复制当前形态并保存姿势、顶点和模型连接。用户在副本上雕刻修正，副本应保留原顶点编号和连接关系。副本可以移动到其他位置。',
    'corrective.restore_pose':'工具恢复记录中的 FK 控制器旋转，或恢复可直接编辑的驱动关节旋转。其他关节和原有混合变形权重也应恢复到雕刻时的状态。带动画或其他输入的旋转需要用户通过时间轴或上级控制器恢复。',
    'corrective.generate':'用户完成雕刻后，载入副本或记录并执行。工具调用当前 Maya 自带的反解功能，把目标放在蒙皮之前，再建立关节角度驱动。工具核对实际角色顶点与雕刻结果，误差过大时撤销本次修改。用户可以追加或更新已有目标，并生成独立的镜像关节驱动。镜像位移通过参考表面投影传递，镜像轴经过模型本地原点。',
    'corrective.key':'用户选择修型记录与目标侧，再输入关节角度和目标权重。工具编辑原生驱动关键帧。工具保留角色当前姿势，用户可以在 Maya 曲线编辑器中继续修改曲线。',
    'corrective.weight':'工具只修改没有输入连接的目标权重。权重已有驱动关键帧时，用户应调整关节角度，或使用设置修型驱动关键帧工具。',
})
SOURCES.update({key:'Animate8 · 老船 · 蒙皮修型工具；原文件声明限学习与个人创作，商用需授权；原始海外作者未注明；新流程使用 Maya 自带 invertShape 与独立镜像算法'
    for key in ('corrective.sculpt','corrective.restore_pose','corrective.generate','corrective.key','corrective.weight')})

_controller_style=('style','控制器形状','choice','cube',list(zip(
    ['球','立方体','金字塔','菱形','圆柱','圆环','方块','三角','单箭头','双箭头','双箭头圆','四箭头圆','十字','90 度弧箭头','270 度弧箭头','轴线'],
    ['sphere','cube','pyramid','diamond','cylinder','circle','square','triangle','arrow','double_arrow','two_arrow_circle','four_arrow_circle','cross','arc90','arc270','locator'])))
_controller_shape_transform=[('size','形状大小比例','float',1.,.001,10000),
    ('axis','形状旋转轴','choice','X',[('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),('angle','形状旋转角度','float',0.,-36000,36000)]
_controller_order=('rotate_order','旋转顺序','choice','xyz',[(x,x) for x in ('xyz','yzx','zxy','xzy','yxz','zyx')])
_controller_joint_mode=('mode','骨骼连接方式','choice','parent',[('控制器子骨骼','parent'),('独立骨骼与约束','constraint')])
FORMS['controller.create_library']=[('name','名称前缀','text','control',''),_controller_style,
    ('layers','层级后缀','words','CtrlEnv CtrlExp CtrlDrv CtrlP Ctrl CtrlS','用户用空格分隔名称；Ctrl 前方应保留偏移组'),
    ('start','开始编号','int',1,0,1000000),('color','颜色索引','int',5,0,31)]+_controller_shape_transform+[
    _controller_order,('pivots','添加可移动轴心','bool',True),('geo_vis','添加 geoVis 属性','bool',False),
    ('process','所选对象处理方式','choice','none',[('对齐控制器','none'),('约束所选对象','constraint'),('单关节蒙皮所选模型','skin')]),
    ('add_joint','同时添加骨骼','bool',False),('joint_mode','骨骼连接方式','choice','parent',[('控制器子骨骼','parent'),('独立骨骼与约束','constraint')]),
    ('driver_group','同时创建驱动组','bool',False)]
FORMS['controller.preset_shape']=[_controller_style]+_controller_shape_transform
FORMS['controller.transform_shape']=_controller_shape_transform
FORMS['controller.add_pivots']=[]
FORMS['controller.pivot_visibility']=[('visible','显示可移动轴心','bool',True)]
FORMS['controller.add_joint']=[_controller_joint_mode]
FORMS['controller.driver_group']=[]
FORMS['controller.rotate_order']=[_controller_order]
FORMS['controller.offset_group']=[('suffix','偏移组名称后缀','text','_Grp','')]
FORMS['controller.combine_shapes']=[]
FORMS['controller.basic']=[('name','名称前缀','text','asset','')]
FORMS['controller.reference']=[('name','定位器名称','text','Reference','')]
HELP.update({
    'controller.create_library':'用户选择需要对齐的对象。工具为每个对象创建独立控制层级；用户没有选择时，工具在原点创建一套。层级后缀应包含一个 Ctrl。约束模式驱动所选对象，蒙皮模式为未蒙皮模型建立单关节绑定。geoVis 是供用户连接的显示属性。形状旋转与大小写入曲线，控制器变换保持零值。',
    'controller.preset_shape':'用户选择已有曲线控制器，再选择预设形状。工具保留控制器变换、通道连接和原形状显示属性。几何依赖或自定义形状属性需要用户先处理。',
    'controller.transform_shape':'用户选择控制器。工具围绕控制器本地原点旋转和缩放曲线 CV。控制器位置、旋转、缩放和场景连接保持原值。',
    'controller.add_pivots':'用户选择控制器或偏移组。工具添加轴心曲线，轴心平移驱动对象的旋转与缩放轴心。已有本工程轴心会被复用。对象的显示通道会锁定，pivots 属性控制轴心显示。',
    'controller.pivot_visibility':'用户选择带可移动轴心的控制器或偏移组。工具修改所选对象的 pivots 属性。',
    'controller.add_joint':'用户选择本工程创建的控制器或层级。工具把关节放在末级变换下，或创建独立关节并通过矩阵驱动变换。矩阵驱动会传递非均匀缩放和剪切。',
    'controller.driver_group':'用户选择本工程创建的控制器或层级。工具在首级偏移组下创建末级变换的跟随组。用户可以把其他对象连接到该组。',
    'controller.rotate_order':'用户选择本工程创建的控制器或层级。工具修改同一记录中的全部层级旋转顺序，并保留当前姿势。带输入连接的旋转需要用户先处理。',
    'controller.offset_group':'用户选择对象。工具在每个对象上方创建偏移组，保留原父级与世界变换。对象有锁定或输入连接的变换时，工具会提示用户先处理。',
    'controller.combine_shapes':'用户按顺序选择控制器，第一个控制器接收其他控制器的曲线形状。工具保留来源形状的局部坐标，并删除来源变换。来源对象应没有子层级、自定义属性或场景连接。',
    'controller.basic':'工具创建定位、移动和主控制器，以及 NoTransform 与 Geometry 组。所有节点使用名称前缀，用户可以重复创建多套。Geometry 保留原工具的独立层级，用户可以按需要连接主控制器。',
    'controller.reference':'工具在世界原点创建 Maya 原生定位器，供用户对齐与摆放控制器。',
})
SOURCES.update({key:'LiuBen · BB 控制器创建工具 · 2016–2020；原文件未附开放源码许可；新形状使用独立几何构造'
    for key in FORMS if key.startswith('controller.') and key not in ('controller.color','controller.select_children','controller.scale_shape','controller.replace_shape')})
SOURCES['controller.color']+='；BB 控制器颜色操作复用此入口'

_jt_channels=('channels','本地通道名','words','translateX translateY translateZ rotateX rotateY rotateZ scaleX scaleY scaleZ','用户可以删去不需要的轴，或加入 visibility')
_jt_edit_record=('record','形状编辑记录（可留空）','source','','场景只有一组编辑记录时可以留空')
FORMS['jt.mirror']=[('roots','完整绑定根组（可留空）','nodes','','用户可以载入多个根组，或使用当前选择'),
    ('plane','世界镜像平面','choice','YZ',[('YZ 平面：翻转 X','YZ'),('XZ 平面：翻转 Y','XZ'),('XY 平面：翻转 Z','XY')]),
    ('direction','权重方向与左右命名','choice','positive_to_negative',[('正侧到负侧；L → R','positive_to_negative'),('负侧到正侧；R → L','negative_to_positive')]),
    ('skin','镜像权重的模型（可留空）','source','','用户载入一个已有蒙皮的模型'),
    ('bind_joints','指定绑定骨骼（可留空）','nodes','','工具默认寻找参与目标蒙皮或名称包含 bind 的复制骨骼'),
    ('search','自定义名称查找（可留空）','text','','留空时工具转换完整的 l、r、L、R 名称段'),
    ('replacement','自定义名称替换','text','','用户填写与查找文本对应的替换文本'),
    ('prefix','镜像分组前缀','text','jt_mirror','')]
FORMS['jt.ribbon']=[('mode','输入方式','choice','auto',[('自动识别选择；空选择创建平面','auto'),('曲线','curve'),('已有 NURBS 曲面','surface'),('空场景平面','empty')]),
    ('source','来源曲线或曲面（可留空）','source','','用户可以载入一个来源，或使用当前选择'),
    ('bind_count','绑定骨骼数量','int',6,2,1000),('driver_count','驱动骨骼数量','int',3,2,1000),
    ('width','带子宽度（曲线和平面）','float',.5,.001,10000),('length','平面长度','float',6.,.001,10000),
    ('direction','曲线扩展轴／平面法向','choice','Y',[('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),
    ('keep_curve','保留中心曲线和来源曲线','bool',True),('create_controls','创建控制器','bool',True),
    ('control_style','控制器形状','choice','circle',[('圆环','circle'),('NURBS 球体','surface_sphere')]),
    ('control_method','控制器驱动方式','choice','parent',[('父子层级','parent'),('点约束','point'),('父约束','parent_constraint'),('旋转约束','orient'),('本地通道连接','connect')]),
    ('scale_constraint','约束方式同时驱动缩放','bool',False),('parent_joint','父骨架关节（可留空）','source','','绑定骨骼会成为此关节的直接子级'),
    ('prefix','名称前缀','text','ribbon','')]
FORMS['jt.create']=[('style','控制器形状','choice','circle',[('圆环','circle'),('NURBS 球体','surface_sphere')]),
    ('radius','控制器半径','float',1.,.001,10000),('method','驱动方式','choice','parent',[('父子层级','parent'),('点约束','point'),('父约束','parent_constraint'),('方向约束','orient'),('本地通道连接','connect')]),
    ('scale_constraint','同时添加缩放约束','bool',False),('group_only','只创建定位器与分组','bool',False),
    ('joint_fix','目标名称开头','text','jt_','工具只移除名称开头的文字'),('control_fix','控制器名称开头','text','ac_',''),('locator_fix','定位器名称开头','text','loc_',''),_jt_channels]
FORMS['jt.joints']=[('radius','关节半径','float',1.,.001,10000),('joint_fix','关节名称开头','text','jt_',''),('locator_fix','定位器名称开头','text','loc_',''),_jt_channels]
FORMS['jt.curve_joints']=[('curve','来源曲线（可留空）','source','','用户可以载入一条曲线，或选择多条曲线'),('count','每条曲线的关节数','int',3,1,1000),
    ('radius','关节半径','float',1.,.001,10000),('locator_size','定位器大小','float',1.,.001,10000),('prefix','名称前缀','text','jt_curve',''),
    ('up_axis','向上轴','choice','Y',[('Y 轴','Y'),('Z 轴','Z')])]
FORMS['jt.connect']=[('source','来源控制器（可留空）','source','','留空时，第一个所选对象为来源，其余对象为目标'),_jt_channels,('replace','替换已有输入连接','bool',False)]
FORMS['jt.split_connect']=[('source','来源属性','source','','例如 control.translateX'),('target','目标属性','source','','例如 blendShape1.weight[0]'),
    ('factor','倍率','float',1.,-10000,10000),('direction','取值方向','choice','positive',[('保留正值','positive'),('把负值转为正值','negative')]),('limit','输出截断上限','float',10000.,.001,1e9),('replace','替换已有输入连接','bool',False),('prefix','计算节点名称前缀','text','channel','')]
FORMS['jt.follow_skin']=[('surface','模型（可留空）','source','','用户可以载入模型并选择控制器，或最后选择模型'),('orientation','同时跟随表面朝向','bool',False),('uv_set','UV 集名称（可留空）','text','','留空使用当前 UV 集')]
FORMS['jt.color']=[('index','颜色索引','choice',13,[('红色 · 13',13),('绿色 · 14',14),('蓝色 · 6',6),('黄色 · 17',17)])]
FORMS['jt.edit_start']=[]
FORMS['jt.edit_step']=[_jt_edit_record,('direction','切换方向','choice','next',[('下一个控制器','next'),('上一个控制器','previous')])]
FORMS['jt.edit_finish']=[_jt_edit_record]
HELP.update({
    'jt.mirror':'用户载入完整绑定根组。多个独立控制和骨骼根组可以一起载入。工具复制整个输入图，并在世界原点的指定平面建立镜像。新分组保留负缩放，控制器和动画可以独立编辑。用户载入已有蒙皮模型后，工具会加入复制的绑定骨骼，再把指定来源侧的权重镜像到另一侧。原节点保留名称。名字只转换完整左右标记；用户也可以填写自定义替换文本。',
    'jt.ribbon':'用户载入一条曲线或一个未蒙皮的 NURBS 曲面，也可以直接创建平面。工具创建驱动骨骼、原生蒙皮、毛囊和绑定骨骼。已有曲面会进入新层级；曲线默认保留原几何，工具使用独立中心曲线。关闭保留选项会删除来源曲线。父骨架选项把绑定骨骼放到指定关节下面，并让整个带子跟随父骨架。已有曲面沿原 U 方向布置骨骼。',
    'jt.create':'用户选择关节或变换对象。工具创建分组、隐藏定位器和圆环或 NURBS 球控制器。父子方式改变目标父级；约束方式保留目标父级。本地通道方式保留目标初始姿势，再连接指定通道。只分组方式创建可见定位器。',
    'jt.joints':'用户选择控制器。工具创建独立的分组、隐藏定位器和骨骼，并连接控制器的指定本地通道。骨骼不依赖控制器世界矩阵，适合驱动带表面跟随补偿的角色模型。',
    'jt.curve_joints':'用户载入或选择曲线。工具按曲线长度均匀建立带定位器的独立骨骼，并用原生 motionPath 保持位置和朝向跟随。一个关节会位于曲线中点。用户可以选择与曲线切线不同的向上轴。',
    'jt.connect':'用户载入来源并选择目标，或按顺序选择来源和目标。工具直接连接相同名称的本地单值通道。目标通道将使用来源值，用户应按需要选择平移、旋转、缩放或显示通道。',
    'jt.split_connect':'工具先乘以倍率，再保留指定方向的值。负值模式把负数转为正数。输出有截断上限。角度通道经过 Maya 原生单位转换；连接到角度通道时保持角度含义，连接到普通数值时使用创建连接时的 Maya 角度单位。',
    'jt.follow_skin':'用户选择控制器并载入模型。工具创建表面跟随层级，并抵消控制器相对初始值的本地平移。独立骨骼仍由控制器通道驱动，控制器图形会跟随变形后的表面。模型需要有效 UV。控制器下方包含蒙皮骨骼时，用户应先改为独立本地通道驱动，以避免循环。',
    'jt.color':'工具为所选控制器的曲线、曲面或其他可见形状设置索引颜色。球体控制器保留 NURBS 曲面。',
    'jt.edit_start':'用户按顺序选择曲线或 NURBS 球控制器。工具建立场景编辑记录，并选择第一个控制器的 CV。用户可以通过移动、旋转或缩放组件修改形状。',
    'jt.edit_step':'工具按记录切换到下一组或上一组 CV，到达末尾时循环。用户可以载入编辑记录，或在场景只有一组记录时留空。',
    'jt.edit_finish':'工具恢复对象选择模式，选择记录中的控制器，并删除本次编辑记录。用户的形状修改会保留。',
})
SOURCES.update({key:'professor Li · JT Controller Tools 2.0；文件头允许使用和修改；新模块按已读取行为独立实现'
    for key in FORMS if key.startswith('jt.')})

FORMS.update({
    'kk.read_channels': [],
    'kk.set_channels': [('locked_channels', '锁定并隐藏的通道', 'text', 'sx sy sz v', '用户填写 tx ty tz rx ry rz sx sy sz v；空白表示全部解锁并显示')],
    'kk.color': [('color', 'Maya 颜色索引', 'int', 15, 0, 31)],
    'kk.freeze': [],
    'kk.combine': [],
    'kk.mirror': [('plane', '世界原点镜像平面', 'choice', 'YZ', [('YZ 平面：反转 X', 'YZ'), ('XZ 平面：反转 Y', 'XZ'), ('XY 平面：反转 Z', 'XY')]), ('copy', '保留来源并创建镜像副本', 'bool', True), ('suffix', '副本名称后缀', 'text', '_mirror', '')],
    'kk.slider': [('name', '名称前缀', 'text', 'kk_slider', ''), ('width', '边框左右范围', 'float', 5., 0., 10000.), ('height', '边框上下范围', 'float', 5., 0., 10000.), ('handle_size', '圆形手柄半径', 'float', 1., .001, 10000.)],
})
HELP.update({
    'kk.read_channels': '用户选择控制器或控制器组。工具分别读取每个对象的平移、旋转、缩放各轴和可见性，并在结果中显示锁定、关键帧和通道栏状态。',
    'kk.set_channels': '用户选择控制器或控制器组。工具锁定并隐藏所填通道，同时解锁并显示其余十个标准通道。输入连接会阻止执行。',
    'kk.color': '工具把索引颜色设置到所选控制器或上层组。Maya 颜色索引从零开始；原 KK 滑块显示值等于此索引加一。',
    'kk.freeze': '用户选择曲线控制器或控制器根组。工具冻结平移、旋转和缩放，并分别恢复每个根节点原有的通道锁定和显示设置。根组应只包含静态曲线控制器。',
    'kk.combine': '用户先选择来源控制器，再选择接收形状的控制器。工具保持来源曲线的世界轮廓，把形状挂到第二个控制器，并删除第一个控制器。来源存在子层级、自定义属性或场景连接时，工具会提示原因。',
    'kk.mirror': '用户选择曲线控制器或控制器根组。工具围绕世界原点的指定平面镜像整个层级。用户可以创建副本或修改来源。工具保留原父级，并分别恢复通道锁定和显示设置。根组应只包含静态曲线控制器。',
    'kk.slider': '工具创建矩形边框和圆形手柄。手柄只能在边框宽度与高度范围内移动。宽度为零时锁定水平移动，高度为零时锁定竖直移动。两个值都为零时，工具创建固定手柄。',
})
SOURCES.update({key: 'Karim Kashefy · kk_controllers 1.8；已完整读取源码；编辑与滑块流程独立实现；原文件没有明确的开源许可' for key in FORMS if key.startswith('kk.')})
from ..features.kk_shapes import LABELS as _KK_LABELS
FORMS['kk.create'][0][4].extend((f'{i:02d} · {label}', i) for i, label in enumerate(_KK_LABELS, 1))
FORMS['kk.create'].append(('path_mode', '曲线路径方式', 'choice', 'single_trace', [('单条连续曲线', 'single_trace'), ('保留多条形状', 'multiple_shapes')]))
HELP['kk.create'] += ' 默认单条连续曲线会连通各组边线，并沿已有边线补足连续追踪。新点序与原始手工点序仍在核对。'
FORMS['kk.create'].insert(1, ('geometry', '形状数据方式', 'choice', 'source_data', [('本机原始形状数据：保留点序', 'source_data'), ('独立重建几何', 'procedural')]))
FORMS['kk.create'].append(('source_file', '本机 KK 数据文件（可留空）', 'text', '', '留空时使用项目配置或 UBIK_MAYA_KK_SOURCE；工具只读取数值，原文件不会执行'))
_kk_shape_field = FORMS['kk.create'][0]
FORMS['kk.create'][0] = (_kk_shape_field[0], '控制器形状', *_kk_shape_field[2:])
HELP['kk.create'] = '工具创建一个控制器，并通过临时父约束读取所选目标的平均位置和旋转。上层组开启时，子控制器本地变换归零，颜色和锁定应用到组。本机原始形状数据方式只读取已核对 MEL 中的点坐标和节点参数，保留全部 28 种形状的轮廓与点序。独立重建方式提供新的几何公式，曲线路径方式只用于独立重建。用户可填写本机数据文件路径；原文件不会执行。'

_MZ_LABELS = ('平面圆环', '方盒', '双平面三角', '平面双向箭头', '圆环箭头', '弧形双向箭头',
              '立体双向箭头', '拱架圆环', '三轴标记', '三圆环球', '手掌与五指子控制器', '脚掌',
              '四向箭头', '半球', '交叉弯曲箭头', '弯曲箭头', 'XY 十字', 'XZ 十字',
              '圆环与负向立体箭头', '圆环与正向立体箭头', '圆环与尖头指针', '圆环与扁平箭头',
              '十字圆环', '圆环与开放箭头', '圆环与十字指针', '四角锥', '环形箭头', '三轴箭头',
              '弧边三角', '双平面弧边三角', '波纹圆环', '辐条圆环', '上下唇子控制器', '眉形弧线',
              '三角箭头', '双眼子控制器', '耳形曲线', '圆环四向箭头', '四叶图形', '十字圆环指针',
              '双平面方框', '圆柱', '方框指针', '尾形曲线', '爪掌与四趾子控制器')
FORMS.update({
    'mz.create': [('shape', '控制器预设', 'choice', 1, [(f'{i:02d} · {label}', i) for i, label in enumerate(_MZ_LABELS, 1)]),
                  ('name', '控制器名称', 'text', 'mz_control', ''),
                  ('groups', '上层组数量', 'int', 0, 0, 100),
                  ('size', '原始尺寸倍率', 'float', 1., .001, 10000.),
                  ('source_file', '本机 mz 数据文件（可留空）', 'text', '', '留空时使用工程配置或 UBIK_MAYA_MZ_SOURCE；工具只读取数字数据')],
    'mz.groups': [('groups', '每个对象的上层组数量', 'int', 1, 1, 100), ('name', '空组名称前缀', 'text', 'mz_group', '没有选择时使用此名称')],
    'mz.mirror': [('plane', '世界原点镜像平面', 'choice', 'YZ', [('YZ 平面：反转 X', 'YZ'), ('XZ 平面：反转 Y', 'XZ'), ('XY 平面：反转 Z', 'XY')])],
    'mz.color': [('color', 'Maya 颜色索引', 'int', 15, 0, 31)],
    'mz.combine': [], 'mz.center_pivot': [], 'mz.freeze': [], 'mz.unlock': [],
})
HELP.update({
    'mz.create': '工具保留 mz 的 45 种原始形状、曲线次数、点序和节点参数。手掌、嘴唇、双眼和爪子包含可单独编辑的子控制器。工具创建指定数量的上层组，并读取所选目标的平均位置和旋转。没有选择时，工具在世界原点创建。工具只读取本机来源文件中的数字数据，原 Python 文件不会导入或执行。',
    'mz.groups': '用户选择变换对象或关节。工具为每个对象创建指定数量的上层组，保留原父级和世界姿势。没有选择时，工具创建空的嵌套组。变换通道需要可编辑。',
    'mz.mirror': '用户选择静态曲线控制器或其根组。工具围绕世界原点原位镜像整个曲线层级，再冻结变换。工具解锁并显示根节点的平移、旋转和缩放通道，保留可见性通道的设置。',
    'mz.color': '工具把索引颜色设置到所选控制器或根组。原 mz 滑块显示值等于 Maya 索引加一。',
    'mz.combine': '用户按顺序选择多个曲线控制器。最后一个控制器接收前面所有曲线形状。工具解锁并冻结平移、旋转和缩放，再按原世界轮廓合并形状。工具删除前面的来源变换。来源需要没有子层级、自定义属性和场景连接。',
    'mz.center_pivot': '用户选择控制器或组。工具根据对象边界把旋转轴心和缩放轴心移到中心，保留对象的世界轮廓。',
    'mz.freeze': '用户选择静态曲线控制器或根组。工具解锁并显示平移、旋转和缩放通道，再冻结这些变换。工具保留可见性通道的锁定和显示设置。',
    'mz.unlock': '工具解锁并显示所选变换对象或关节的九个平移、旋转和缩放通道。工具保留可见性通道的设置。输入连接会阻止执行。',
})
SOURCES.update({key: 'Mingquan Zhou · mz_ctrlCreator 1.0.0（2012）；参考 kk_controllers 1.7；原文件没有明确的开源许可；场景操作独立实现，原始数字数据仅从本机读取' for key in FORMS if key.startswith('mz.')})
FORMS.update({
    'weight.inspect':[],
    'weight.set':[('joint','影响骨骼','source','','用户载入骨骼后，再选择目标顶点。'),('mode','写入方式','choice','set',[('设置指定值','set'),('增加权重','add'),('减少权重','subtract')]),('value','指定值或增减量','float',.35,0.,1.)],
    'weight.normalize':[],
    'weight.prune':[('threshold','小权重裁剪阈值','float',.04,0.,1.)],
    'weight.swap':[('first','第一个影响骨骼','source','',''),('second','第二个影响骨骼','source','',''),('normalized','交换后归一化','bool',True)],
    'weight.copy_vertex':[],
    'weight.paste_vertex':[('normalized','粘贴后归一化','bool',False)],
    'weight.check_count':[('maximum','最大影响骨骼数','int',4,1,10000)],
})
HELP.update({
    'weight.inspect':'用户选择蒙皮模型或顶点。结果表显示每个顶点的全部影响骨骼、完整数值、权重总和、非零影响数和锁定状态。',
    'weight.set':'用户载入一个影响骨骼，再选择目标顶点。工具设置、增加或减少该骨骼的权重。增减结果限制在 0 到 1 之间。工具保留其他骨骼的权重，写入后保留原权重总和变化。用户可以另行执行归一化。',
    'weight.normalize':'工具把所选顶点的权重总和调整为 1。工具保留锁定骨骼的原值，并按比例分配未锁定骨骼的剩余权重。可编辑权重全部为零时，工具提示用户先设置权重。',
    'weight.prune':'工具清除低于阈值的未锁定骨骼权重，再归一化剩余权重。锁定骨骼保持原值。阈值等于当前权重时，该权重会保留。',
    'weight.swap':'工具交换两个影响骨骼在所选顶点上的权重。用户可以选择交换后归一化。目标骨骼的权重锁定会阻止交换。',
    'weight.copy_vertex':'用户只选择一个蒙皮顶点。工具把全部权重和骨骼身份保存到当前场景中的专属剪贴板。用户保存场景后可以保留剪贴板，撤销操作可以恢复复制前的数据。',
    'weight.paste_vertex':'用户选择一个或多个目标顶点。工具按骨骼身份粘贴当前场景剪贴板中的完整权重。目标缺少非零影响骨骼，或粘贴会改变锁定权重时，工具停止操作。用户可以选择粘贴后归一化。',
    'weight.check_count':'工具检查所选模型或顶点的非零影响骨骼数，并把超过限制的顶点保存到一个新选择集。结果表显示各顶点的实际影响数。',
})
SOURCES.update({key:'Yanbin Bai · skinMagic 30700（2017）；原文件没有明确的开源许可；当前权重工作流程独立实现，完整来源仍有待迁移功能' for key in FORMS if key.startswith('weight.')})
_weight_matching=('matching','骨骼匹配方式','choice','identity',[('骨骼身份或完整路径','identity'),('身份、路径、唯一名称','name')])
FORMS.update({
    'weight.export':[('path','保存路径','file_save','','用户选择 JSON 文件保存位置。'),('overwrite','覆盖已有文件','bool',False)],
    'weight.import':[('path','权重文件','file_open','','用户先选择文件，再选择目标顶点或模型。'),('mesh_index','文件中的模型记录编号','int',0,0,100000),_weight_matching,('normalized','导入后归一化','bool',False)],
    'weight.file_info':[('path','权重文件','file_open','','工具会显示文件中的模型编号和顶点权重。')],
    'weight.convert_file':[('path','来源权重文件','file_open','','用户选择旧 VertexWeight 或统一 JSON 文件。'),('destination','JSON 保存路径','file_save','','用户选择转换结果的保存路径。'),('overwrite','覆盖已有文件','bool',False)],
    'weight.hold_sources':[('space','来源与目标的坐标空间','choice','object',[('对象空间 · 原流程','object'),('世界空间','world')])],
    'weight.nearest':[_weight_matching,('normalized','复制后归一化','bool',False),('max_distance','最大坐标距离','float',0.,0.,1e10),('keep_sources','复制后保留来源记录','bool',True)],
    'weight.clear_sources':[],
    'weight.select_vertices':[('mode','选择方式','choice','grow',[('扩展一圈','grow'),('收缩一圈','shrink'),('选择整个连接部分','element'),('连续边对应顶点','ring'),('向外推进一圈波纹','wave'),('清除波纹历史','reset_wave')])],
    'weight.select_influences':[('nonzero_only','只选择所选顶点的非零影响骨骼','bool',False)],
})
HELP.update({
    'weight.export':'用户选择蒙皮模型或顶点，再指定保存路径。工具保存每个顶点的完整权重、顶点编号和骨骼身份。工具使用版本 1 的 JSON 格式。用户需要勾选覆盖选项才能替换已有文件。',
    'weight.import':'用户先选择 JSON 或旧 VertexWeight 权重文件，再选择目标模型或顶点。工具按顶点编号导入指定模型记录。编号从 0 开始。文件缺少的顶点保持原权重。名称匹配会忽略路径和命名空间，并要求名称唯一。工具会检查全部目标后再写入。',
    'weight.file_info':'用户选择统一 JSON 或旧 VertexWeight 权重文件。结果表显示文件中的模型记录编号、逐顶点权重、总和和影响骨骼数。用户查看文件时无需选择场景对象。',
    'weight.convert_file':'用户选择旧 VertexWeight 文件，再选择不同的 JSON 保存路径。工具读取普通数据和 PyNode 名称记录，并保留顶点编号和已有数值。旧文件通常只有两位小数，转换保留这个精度。用户查看与转换文件时无需选择场景对象。工具会拒绝其他函数或类型记录。',
    'weight.hold_sources':'用户选择来源蒙皮顶点或模型。工具记录模型身份、顶点编号和坐标。对象空间保持原流程的距离计算方式。用户也可以选择世界空间。工具会在最近复制执行时读取来源的当前权重。',
    'weight.nearest':'用户先记录来源顶点，再选择目标蒙皮顶点或模型。工具使用来源记录指定的坐标空间查找最近顶点，并复制来源的当前完整权重。最大距离为 0 时，工具不限制距离。用户可以选择复制后清除来源记录。',
    'weight.clear_sources':'工具清除当前场景的最近顶点复制记录。撤销操作可以恢复记录。工具保留模型和权重。',
    'weight.select_vertices':'用户选择蒙皮顶点。工具调用 Maya 原生的扩展、收缩和连续边选择。连接部分选择会扩展到顶点数量稳定。波纹模式会记住已经经过的顶点，并逐圈向外推进。用户重新开始波纹时，可以先清除波纹历史。',
    'weight.select_influences':'工具选择当前蒙皮的全部影响骨骼。用户勾选非零选项后，工具只选择所选顶点中具有正权重的骨骼。',
})
SOURCES.update({key:'Yanbin Bai · skinMagic 30700（2017）；独立实现文件、来源缓存与选择流程；新 JSON 格式保留完整精度，旧 VertexWeight 文件通过数据解析兼容读取' for key in ('weight.export','weight.import','weight.file_info','weight.hold_sources','weight.nearest','weight.clear_sources','weight.select_vertices','weight.select_influences')})
FORMS['weight.mirror']=[('plane','绑定空间的世界镜像平面','choice','YZ',[('YZ 平面 · 反转 X','YZ'),('XZ 平面 · 反转 Y','XZ'),('XY 平面 · 反转 Z','XY')]),('direction','复制方向','choice','positive_to_negative',[('正侧到负侧','positive_to_negative'),('负侧到正侧','negative_to_positive')]),('selected_only','仅处理所选顶点','bool',False),('mirror_blend','同时镜像双四元数混合权重','bool',True)]
HELP['weight.mirror']='用户选择一个蒙皮模型或其顶点。工具在临时绑定姿态中调用 Maya 原生镜像，再写回原蒙皮。工具保留原场景的姿态、时间、选择、骨骼锁定和蒙皮设置。默认处理整个模型；用户勾选局部选项后，工具只写入所选顶点。工具保留完整精度，也支持双四元数混合权重。锁定的目标权重会阻止写入。'
SOURCES['weight.mirror']='Yanbin Bai · skinMagic 30700，源码 2463–2561 行；独立实现临时绑定姿态、局部写入与完整撤销；源工具使用 Maya 原生镜像命令'

FORMS['weight.smooth']=[('influences','平滑影响骨骼（可留空）','nodes','','留空采用所选顶点中的正权重影响物，并按名称排序；填写列表后，工具按列表顺序平滑'),('iterations','平滑次数','int',1,1,100),('strength','平滑强度','float',1.,.001,1.),('respect_locks','保持已锁定骨骼的权重','bool',False)]
HELP['weight.smooth']='用户选择一个蒙皮模型或其顶点。工具依次对影响骨骼执行 Maya 原生笔刷平滑，并只处理所选顶点。默认流程与源工具一致，会临时解锁需要平滑的骨骼；工具完成后恢复原锁定。用户勾选锁定选项后，已锁定骨骼的权重保持原值。工具还会恢复原工具、选择模式、绘制骨骼和蒙皮设置，整次操作可以撤销。'
SOURCES['weight.smooth']='Yanbin Bai · skinMagic 30700，源码 2894–2970 行；Maya 原生平滑填充；独立绘制上下文与状态恢复'

FORMS['weight.hold_rebind']=[('joints','重新绑定骨骼（可留空）','nodes','','留空记录当前选择的骨骼；列表顺序会保留')]
FORMS['weight.rebind']=[('joints','重新绑定骨骼（可留空）','nodes','','留空使用场景记录；用户也可以载入骨骼列表'),('max_influences','自动绑定最大影响数','int',4,1,64),('keep_joints','完成后保留骨骼记录','bool',True),('add_missing','新增目标蒙皮缺少的影响骨骼','bool',True)]
FORMS['weight.clear_rebind']=[]
HELP['weight.hold_rebind']='用户选择骨骼，或者在参数中载入列表。工具把骨骼身份和顺序记录到当前场景。骨骼改名后，记录仍可找到原骨骼。用户记录后可以选择需要重新绑定的模型或顶点。记录支持撤销，并随场景保存。'
HELP['weight.rebind']='用户选择一个蒙皮模型或该模型的顶点。工具使用指定骨骼对临时模型自动绑定，再按原蒙皮设置写回目标顶点。工具保留未选顶点权重、模型姿态、蒙皮设置和双四元数混合权重。默认使用并保留场景骨骼记录。用户可以在完成后清除记录，也可以关闭新增影响骨骼。工具会阻止改变已锁定骨骼的权重，整次操作支持撤销。'
HELP['weight.clear_rebind']='工具清除当前场景的自动重新绑定骨骼记录。用户可以通过撤销恢复记录。'
for key in ('weight.hold_rebind','weight.rebind','weight.clear_rebind'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 1188–1260 行；独立实现骨骼记录、原生自动绑定、完整精度局部写回和整次撤销'

for key in ('weight.color_create','weight.color_update'):
    FORMS[key]=[('influence','显示权重的骨骼','source','','用户需要载入目标蒙皮的一个影响骨骼'),('normal_offset','代理沿法线的偏移','float',-.03,-1000.,1000.,4)]
    HELP[key]='用户选择一个蒙皮模型或该模型的顶点，再载入一个影响骨骼。独立颜色代理会跟随原模型变形，并实时显示该骨骼的权重。原模型显示为线框。用户可以更换显示骨骼和法线偏移。权重从白色零权重、蓝色低权重过渡到黄色和红色高权重。工具保留原模型的顶点颜色、权重和动画姿态。操作支持撤销。'
FORMS['weight.color_clear']=[('all_proxies','清除当前场景的全部颜色代理','bool',False)]
HELP['weight.color_clear']='工具清除所选模型的颜色代理，并恢复创建前的显示设置。用户勾选全部清除后，工具会处理当前场景中本工具创建的全部颜色代理。工具按记录的节点身份进行清理，操作支持撤销。'
for key in ('weight.color_create','weight.color_update','weight.color_clear'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 1457–1709 行；独立实现实时网格与权重颜色代理、原显示设置恢复及撤销'

FORMS['weight.lod_add']=[('source','LoD 来源模型（已有记录时可留空）','source','','用户先载入来源模型，再选择移除骨骼'),('bones','移除骨骼（可留空）','nodes','','留空使用当前选择的骨骼；子级影响骨骼也会转移')]
FORMS['weight.lod_receiver']=[('receiver','接收权重的骨骼','source','','接收骨骼需要位于全部移除范围之外'),('bones','修改的映射骨骼（可留空）','nodes','','留空使用当前选择的骨骼')]
FORMS['weight.lod_remove']=[('bones','移除的映射骨骼（可留空）','nodes','','工具删除映射条目，模型权重保持原值')]
FORMS['weight.lod_clear']=[]
FORMS['weight.lod_inspect']=[]
FORMS['weight.lod_save']=[('path','保存 LoD JSON 文件','file_save','','骨骼映射使用版本化 JSON'),('overwrite','覆盖已有文件','bool',False)]
FORMS['weight.lod_load']=[('path','LoD JSON 或旧 BoneList 文件','file_open','','旧文件只读取骨骼名称字典'),('source','来源模型（可留空）','source','','旧 BoneList 文件需要填写来源模型'),('matching','JSON 节点匹配','choice','identity',[('原节点身份','identity'),('身份或唯一名称','name')])]
FORMS['weight.lod_apply']=[('target','目标模型（可留空）','source','','留空处理记录的来源模型；填写时先复制蒙皮'),('remove_unused','从目标蒙皮移除零权重影响骨骼','bool',True)]
HELP['weight.lod_add']='用户载入来源蒙皮模型，再选择需要移除影响的骨骼。工具把权重接收骨骼默认设为移除范围外的父骨骼。记录会随场景保存，并支持撤销。用户可以继续添加骨骼。'
HELP['weight.lod_receiver']='用户选择已经加入映射的骨骼，再载入接收权重的骨骼。工具检查接收骨骼是否位于全部移除范围之外。父级和子级分别设置映射时，子级采用自己的接收骨骼。'
HELP['weight.lod_remove']='工具从 LoD 记录中删除指定映射条目。工具保留模型权重和骨架。操作支持撤销。'
HELP['weight.lod_clear']='工具清除当前场景的 LoD 来源和全部骨骼映射。工具保留模型权重和骨架。操作支持撤销。'
HELP['weight.lod_inspect']='工具列出来源模型、每个移除骨骼的接收骨骼，以及该移除骨骼下的影响骨骼数。工具检查记录中的原节点身份和接收范围。'
HELP['weight.lod_save']='工具把来源模型和骨骼映射保存为 JSON。默认保存操作会阻止覆盖已有文件。场景记录保持原值。'
HELP['weight.lod_load']='工具载入 JSON 映射并检查骨骼。原节点身份匹配支持改名；唯一名称匹配可用于其他场景。工具也可以读取旧 BoneList 的纯名称字典。场景记录的替换支持撤销。'
HELP['weight.lod_apply']='工具把移除骨骼及其子级的权重累加到接收骨骼，再归一化全部顶点。用户可以处理来源模型，或者指定其他目标模型。目标没有蒙皮时，工具会绑定来源骨骼，再复制权重并裁剪小于 0.04 的权重。工具可移除零权重影响骨骼。默认流程保留骨架节点、来源模型和已有变形历史。整次操作支持撤销。'
for key in ('weight.lod_add','weight.lod_receiver','weight.lod_remove','weight.lod_clear','weight.lod_inspect','weight.lod_save','weight.lod_load','weight.lod_apply'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 2996–3740、4273–4274 行；独立实现骨骼映射、名称文件读取、完整精度权重转移及撤销'

_bind_fields=[('max_influences','最大影响骨骼数','int',3,1,64),('prune','裁剪小权重阈值','float',.03,0.,1.,4),('method','新蒙皮方法','choice',0,[('线性',0),('双四元数',1),('混合',2)])]
FORMS['skin.bind_hierarchy']=[('root','骨架中的一个骨骼（可留空）','source','','留空时，用户选择一个骨骼和目标模型；工具采用该骨骼的完整骨架')]+_bind_fields
FORMS['skin.bind_source']=[('source','来源蒙皮模型（可留空）','source','','留空时，用户选择一个来源模型和未蒙皮目标模型')]+_bind_fields+[('remove_unused','移除零权重影响骨骼','bool',True)]
HELP['skin.bind_hierarchy']='用户选择一个骨骼和未蒙皮目标模型，或者先载入骨架中的一个骨骼，再选择目标模型。工具采用完整骨架进行原生层级绑定。默认最大影响数为 3，裁剪阈值为 0.03。工具支持同时绑定多个目标。操作支持撤销。'
HELP['skin.bind_source']='用户载入来源蒙皮模型，再选择一个或多个未蒙皮目标。工具绑定来源影响骨骼，复制权重，再裁剪和归一化。默认最大影响数为 3，裁剪阈值为 0.03，新蒙皮方法为线性。工具可移除零权重影响骨骼。操作支持撤销。'
FORMS['skin.seam_source']=[('source','接缝来源蒙皮模型（可留空）','source','','留空记录当前选择的模型')]
FORMS['skin.seam_add']=[('targets','接缝目标模型（可留空）','nodes','','留空把当前选择的模型加入列表')]
FORMS['skin.seam_remove']=[('targets','移除的接缝条目（可留空）','nodes','','工具从记录中移除条目，模型保持原值')]
FORMS['skin.seam_clear']=[('clear_source','同时清除来源记录','bool',False)]
FORMS['skin.seam_inspect']=[]
FORMS['skin.seam_make']=[('reset_targets','删除目标历史并冻结变换','bool',True),('clear_targets','完成后清空目标列表','bool',True)]
HELP['skin.seam_source']='工具记录一个蒙皮模型作为接缝来源。记录采用节点身份，模型改名后仍可使用。用户随后把已有的接缝模型加入目标列表。记录随场景保存，并支持撤销。'
HELP['skin.seam_add']='工具把所选模型加入接缝目标列表，并保留已有条目。来源模型不能加入目标列表。列表编辑支持撤销。'
HELP['skin.seam_remove']='工具从接缝列表中移除所选条目。工具保留模型和蒙皮。列表编辑支持撤销。'
HELP['skin.seam_clear']='工具清空接缝目标列表，默认保留来源记录。用户也可以同时清除来源记录。操作支持撤销。'
HELP['skin.seam_inspect']='工具显示来源模型和全部接缝目标，并核对节点身份。模型改名后，工具仍能找到原对象。'
HELP['skin.seam_make']='工具把来源蒙皮复制到记录中的全部接缝目标。默认流程会删除目标历史、冻结变换，再绑定和复制权重。用户关闭重置选项后，工具会保留目标已有历史并更新蒙皮。默认最大影响数为 3，裁剪阈值为 0.03。工具默认在完成后清空目标列表，并保留来源模型。整批操作支持撤销。'
for key in ('skin.bind_hierarchy','skin.bind_source','skin.seam_source','skin.seam_add','skin.seam_remove','skin.seam_clear','skin.seam_inspect','skin.seam_make'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 3765–3913、4024–4193 行；独立实现接缝模型记录、历史重置、整条骨架绑定与权重复制'

_capture_range=[('playback','使用播放范围','bool',True),('start','开始帧','float',1.,-1000000.,1000000.,3),('end','结束帧','float',24.,-1000000.,1000000.,3)]
FORMS['animation.deformer_sequence']=_capture_range+[('hide_source','完成后隐藏来源','bool',True),('repeats','额外重复次数','int',0,0,100)]
FORMS['animation.bake']=_capture_range+[('sample','采样间隔','float',1.,.001,100000.,3),('simulation','逐步计算整个场景','bool',False)]
FORMS['pose.copy']=[('replace','替换全部旧姿态记录','bool',False)]
FORMS['pose.paste']=[('key_pose','在当前时间设置关键帧','bool',False)]
FORMS['pose.inspect']=[]
FORMS['pose.clear']=[]
FORMS['pose.save']=[('path','姿态 JSON 保存路径','file_save','',''),('overwrite','允许覆盖文件','bool',False)]
FORMS['pose.load']=[('path','姿态 JSON 文件','file_open','',''),('matching','对象匹配方式','choice','identity',[('原对象身份（支持改名）','identity'),('完整路径（用于其他场景）','path')])]
HELP['animation.deformer_sequence']='工具逐帧采样模型的世界形状，并创建独立的 blendShape 动画模型。起止帧需要是整数。形状权重采用线性关键帧。用户可以隐藏来源，并设置额外重复次数。来源拓扑需要在范围内保持一致。工具会恢复当前时间，整批创建支持撤销。'
HELP['animation.bake']='工具按播放范围或指定时间烘焙所选控制器、骨骼或模型的可编辑数值属性。工具保留范围外的直接动画关键帧，采样间隔默认为一帧。用户可以启用整个场景逐步计算。工具会恢复当前时间，并支持撤销。'
HELP['pose.copy']='工具复制所选对象的本地平移和旋转。默认更新所选对象，并保留其他对象的旧记录。用户可以选择替换全部记录。姿态记录随场景保存，并支持撤销。'
HELP['pose.paste']='工具按对象身份把记录的本地平移和旋转粘贴到所选对象。改名后仍可匹配。工具会跳过没有记录的对象。用户可以在当前时间设置关键帧；已有动画属性需要启用此选项。整批粘贴支持撤销。'
HELP['pose.inspect']='工具显示姿态记录里的对象，并提示已删除或具有多个实例路径的对象。'
HELP['pose.clear']='工具清除本工程的姿态记录，并支持撤销。'
HELP['pose.save']='工具把姿态记录保存为 JSON 文件。记录使用厘米和弧度，载入后可以在其他场景单位中使用。用户需要明确允许覆盖已有文件。'
HELP['pose.load']='工具载入姿态 JSON 文件，替换当前场景记录，并支持撤销。默认按原对象身份匹配，用户可以选择按完整路径匹配其他场景中的对象。工具会检查格式和数值。'
for key in ('animation.deformer_sequence','animation.bake','pose.copy','pose.paste','pose.inspect','pose.clear','pose.save','pose.load'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 4198–4269、4357–4369、4386–4397 行；形状序列原作者 John Paul Giancarlo；独立实现采样、烘焙和姿态记录'

FORMS['joint.scale_positions']=[('factor','本地位置倍率','float',1.,-100000.,100000.,4)]
FORMS['joint.inspect_custom']=[]
FORMS['joint.clear_custom']=[]
FORMS['scene.inspect_unknown']=[]
FORMS['scene.remove_unknown']=[]
FORMS['mesh.inspect_preparation']=[('remove_deformers','删除全部历史（包含蒙皮和变形器）','bool',False)]
FORMS['mesh.prepare']=FORMS['mesh.inspect_preparation']
FORMS['scene.clean_unused_materials']=[]
HELP['joint.scale_positions']='工具把所选骨骼的本地平移乘以指定倍率，并保留缩放和旋转属性。用户可以使用零或负数倍率。平移属性需要可编辑。整批操作支持撤销。'
HELP['joint.inspect_custom']='工具列出所选骨骼可删除的自定义属性。工具会标出锁定、连接或引用属性。复合属性以完整父属性为一项。'
HELP['joint.clear_custom']='工具删除所选骨骼可编辑且没有连接的自定义属性，并保留锁定、连接和引用属性。复合属性会整项删除。操作支持撤销。'
HELP['scene.inspect_unknown']='工具检查整个场景中的 unknown 节点，并列出可删除对象。引用中的未知节点会保留。'
HELP['scene.remove_unknown']='工具删除整个场景中的 unknown 节点。工具会解锁本地未知节点，并保留引用节点。撤销会恢复节点、连接和原锁定。'
HELP['mesh.inspect_preparation']='工具检查所选模型的 UV 集、历史和编辑条件。模型需要只有一个有效形状和一个 UV 集。用户可以检查保留变形历史或删除全部历史的条件。'
HELP['mesh.prepare']='工具把模型边设置为平滑，并烘焙非变形历史。默认保留蒙皮和变形器。工具会冻结可冻结的变换，并保留无法冻结的蒙皮、输入驱动或子对象变换。用户勾选删除全部历史后，工具会删除蒙皮和变形器。多个 UV 集或非模型对象会跳过。整批操作支持撤销。'
HELP['scene.clean_unused_materials']='工具清理整个场景未使用的材质、贴图、着色组和渲染辅助网络。工具保留已分配材质、被其他场景节点使用的网络、默认节点、锁定节点和引用节点。操作支持撤销。'
for key in ('joint.scale_positions','joint.inspect_custom','joint.clear_custom','scene.inspect_unknown','scene.remove_unknown','mesh.inspect_preparation','mesh.prepare','scene.clean_unused_materials'):SOURCES[key]='Yanbin Bai · skinMagic 30700，源码 3942–4022、3627–3631、3894–3898 行；独立实现位置、属性、未知节点、模型和材质清理'

HELP['name.rename']='工具先预览再应用改名。名称与编号模式支持编号位数和数字步长。# 模板模式把数字或字母放到指定位置，数字模板不补零。用户可以指定开始字母和大小写。指定位置插入采用从零开始的字符位置。前缀、后缀和插入可以先查找替换。查找支持大小写选择和正则表达式。层级采用父级优先顺序。工具保留命名空间，检查冲突，并支持整批撤销。'
SOURCES['name.rename']+='；Yanbin Bai · skinMagic 30700，源码 682–832 行；独立补齐模板、步长、插入和查找选项'
HELP['skin.copy']+=' 工具可采用 skinMagic 的名称、距离、顺序关联。撤销会恢复目标原双四元数混合权重、绘制目标和组件高亮。'
SOURCES['skin.copy']+='；Yanbin Bai · skinMagic 30700，源码 2466–2513 行；独立补齐原关联方式和双四元数权重撤销'

SOURCES['weight.convert_file']='Yanbin Bai · skinMagic 30700（2017）；独立实现旧数据读取与 JSON 转换，保留原数据精度'

FORMS['weight.lod_apply'] += [('delete_bones','删除移除骨骼及其子级','bool',False),('delete_source','删除来源模型','bool',False),('clean_materials','清理未使用材质网络','bool',False)]
FORMS['skin.seam_make'] += [('delete_source','删除来源模型','bool',False),('clean_materials','清理未使用材质网络','bool',False)]
HELP['weight.lod_apply'] += ' 用户可以明确选择删除移除骨骼层级、来源模型和未使用材质。工具会检查骨骼是否仍用于其他蒙皮。用户处理来源模型时需要保留来源。删除选项、权重转移和工具记录清除共同参与一次撤销。'
HELP['skin.seam_make'] += ' 用户可以明确选择删除来源模型和清理未使用材质网络。工具完成全部目标绑定后再执行清理。来源模型、蒙皮和工具记录可以随绑定一起撤销。'

FORMS['workbench.shelf']=[('mode','操作方式','choice','install',[('安装或更新','install'),('查看当前入口','inspect'),('移除本工程入口','remove')]),('shelf','工具架名称（可留空）','text','','留空使用当前选中的 Maya 工具架'),('save','保存工具架设置','bool',True)]
HELP['workbench.shelf']='用户可以把工作台入口加入当前或指定工具架。重复安装会更新本工程入口，移除操作保留其他按钮。入口会载入当前工程位置并打开工作台。用户保存设置后，入口会随 Maya 工具架偏好保留。工具架操作属于界面设置，用户可以用移除或重新安装恢复设置。场景撤销队列保持原状态。'
SOURCES['workbench.shelf']='Yanbin Bai · skinMagic 30700，源码 3934–3937 行；独立实现 Python 3 工作台快捷入口、身份识别与移除'

HELP['scene.clean_unused_materials'] += ' 工具按当前已加载插件的节点分类识别材质、贴图和运算节点。'

FORMS['weight.clean_unused']=[]
FORMS['mesh.vertex_display']=[('size','顶点显示大小','float',3.,.1,100.,2),('visible','显示模型顶点','bool',True)]
HELP['weight.clean_unused']='用户选择蒙皮模型或其顶点。工具读取整张模型，并从蒙皮中移除所有顶点上权重均为零的影响对象。工具保留骨架节点、原权重数值、混合权重和实际变形。锁定或引用影响会保留。全零模型会保留一个影响对象。多个模型共同参与一次撤销。'
HELP['mesh.vertex_display']='用户选择模型或顶点，再设置显示大小和是否显示顶点。工具使用 Maya 原生模型显示设置，并保留模型位置、历史和权重。多个模型共同参与一次撤销。'
SOURCES['weight.clean_unused']='Yanbin Bai · skinMagic 30700，源码 644–645、4273–4274 行；独立实现整张模型的零权重影响清理与完整撤销'
SOURCES['mesh.vertex_display']='Yanbin Bai · skinMagic 30700，源码 343–344、379–380、1264–1265、2192–2194 行；使用 Maya 原生模型显示设置'

FORMS['weight.inspect']=[('positive_only','仅显示非零权重影响','bool',False),('influences','只显示指定影响（可留空）','nodes','','用户可以载入骨骼选择，或留空显示全部影响'),('name_filter','影响名称包含（可留空）','text','','工具按名称筛选，忽略大小写')]
HELP['weight.inspect'] += ' 用户可以显示零权重影响，按指定对象或名称筛选，也可以隐藏零权重行。筛选只改变结果显示。顶点总和和非零影响数仍来自完整权重。'
HELP['weight.inspect'] = '用户选择蒙皮模型或模型顶点。权重表会随选择和权重变化更新，并显示完整数值、总和和锁定状态。用户选择表中的骨骼后，可以写入权重，也可以开启视口骨骼选择和权重颜色显示。过滤只改变列表内容。工具离开此页时会恢复选择优先级，并移除本页新建的颜色代理。'

FORMS['spring.wind']=[('min_force','最小风力','float',.5,-10000.,10000.,4),('max_force','最大风力','float',1.,-10000.,10000.,4),('frequency','风力频率','float',1.,0.,10000.,4)]
FORMS['spring.capsules']=[('length','默认胶囊长度','float',10.,.0001,100000.,4),('radius','胶囊半径','float',1.,.0001,100000.,4),('attach','跟随所选父对象','bool',True)]
FORMS['spring.plane']=[('width','平面宽度','float',10.,.0001,100000.,4),('depth','平面深度','float',10.,.0001,100000.,4)]
FORMS['spring.environment']=[('all_objects','检查场景全部环境对象','bool',True)]
FORMS['spring.environment_remove']=[('all_objects','移除场景全部本工程环境对象','bool',False)]
HELP['spring.wind']='工具创建可编辑的风力对象。本地 X 轴表示风向，最小风力、最大风力和频率支持关键帧。用户有选择时，工具使用第一个对象的位置和方向。骨链弹簧求解器仍在开发，当前入口用于准备求解环境。'
HELP['spring.capsules']='用户可以选择具有一个直接子骨骼的对象。工具在两者之间创建胶囊，并可跟随父对象。用户没有选择时，工具使用默认长度在原点创建胶囊。长度和半径支持关键帧。多个胶囊共同参与一次撤销。'
HELP['spring.plane']='工具创建有限碰撞平面，本地 Y 正方向表示正面。宽度和深度支持关键帧。用户有选择时，工具使用第一个对象的位置和方向。工具保留已有平面，用户可以创建多个碰撞对象。'
HELP['spring.environment']='工具读取本工程风力、胶囊和平面的参数、变换与节点所有权。胶囊结果包含两个端点的实际世界位置。用户可以检查所选对象，或检查场景中的全部本工程环境对象。'
HELP['spring.environment_remove']='工具移除所选的本工程弹簧环境对象，用户也可以选择移除全部对象。工具检查内部节点、外部连接和其他子对象，再执行整批删除。工具保留其他场景对象，删除支持完整撤销。'
for key in ('spring.wind','spring.capsules','spring.plane','spring.environment','spring.environment_remove'):SOURCES[key]='Yanbin Bai · springMagic 30400（2021），源码 777–795、855–930、991–1107 行；独立实现可动画环境对象与所有权检查，骨链求解器待迁移'

FORMS['spring.bake']=[('spring','摆动延迟','float',.7,0.,1.,3),('twist','扭转延迟','float',.7,0.,1.,3),('tension','碰撞时的张力','float',.5,0.,1.,3),('stretch','骨段伸缩','float',0.,0.,1.,3),('inertia','惯性','float',0.,0.,1.,3),('substeps','每帧计算次数','int',1,1,64),('playback','使用播放范围','bool',True),('start','开始帧','float',1.,-100000.,100000.,3),('end','结束帧','float',24.,-100000.,100000.,3),('hierarchy','处理所选骨骼及其子骨骼','bool',True),('pose_match','跟随原动画姿态','bool',True),('cycle','使用第二轮计算作为循环结果','bool',False),('collisions','使用胶囊与平面碰撞','bool',True),('fast_move','碰撞后立即更新历史位置','bool',False),('whole_frames','仅保留整数帧及起止帧','bool',True),('wind','使用本工程风力对象','bool',True)]
HELP['spring.bake']='用户选择一条骨链，工具先采样原动画，再计算摆动、扭转、惯性和伸缩。场景根骨骼和末端保留，工具处理有父对象和单个子骨骼的骨段。首帧保留输入姿态，后续采样处理本工程风力与碰撞对象。循环选项使用第二轮计算结果。输出通道需要可编辑，约束和动画层需要先使用独立代理骨骼。工具保留范围外动画，恢复当前时间与选择，并支持整次撤销。'
SOURCES['spring.bake']='Yanbin Bai · springMagic 30400（2021），源码 582–776、874–990、1155–1595 行；独立实现原动画采样、原生计算骨架、风力、碰撞、扭转、惯性、伸缩和完整撤销'
HELP['spring.wind']='工具创建可编辑的风力对象。本地 X 轴表示风向，最小风力、最大风力和频率支持关键帧。用户有选择时，工具使用第一个对象的位置和方向。用户可以通过骨链弹簧计算入口使用该对象。风力数值表示每步目标位置的厘米偏移。'
for key in ('spring.wind','spring.capsules','spring.plane','spring.environment','spring.environment_remove'):SOURCES[key]=SOURCES[key].replace('，骨链求解器待迁移','')

FORMS['spring.controller_bind']=[('translate','驱动控制器平移','bool',True),('playback','使用播放范围','bool',True),('start','开始帧','float',1.,-100000.,100000.,3),('end','结束帧','float',24.,-100000.,100000.,3),('sample','参考动画采样间隔','float',1.,.001,100.,3)]
FORMS['spring.controller_inspect']=[('all_objects','检查场景全部代理绑定','bool',True)]
FORMS['spring.controller_clear']=[('bake','保留并烘焙当前弹簧结果','bool',True),('on_layer','烘焙到独立动画层','bool',True),('playback','使用播放范围','bool',True),('start','开始帧','float',1.,-100000.,100000.,3),('end','结束帧','float',24.,-100000.,100000.,3),('sample','结果采样间隔','float',1.,.001,100.,3),('all_objects','解除场景全部代理绑定','bool',False)]
HELP['spring.controller_bind']='用户按骨链顺序选择至少两个控制器。工具采样原动画，创建独立代理骨链，并通过本工程的矩阵转换和混合节点驱动控制器。原动画连接保留在混合输入中。用户随后点击选择代理并打开弹簧计算，再设置参数并执行。平移通道已锁定时，用户可以关闭驱动平移。矩阵转换读取控制器的旋转轴、枢轴、旋转顺序和偏移矩阵。工具恢复当前时间与选择，并支持整次撤销。'
HELP['spring.controller_inspect']='用户可以检查场景全部代理绑定，或选择控制器、代理骨骼、绑定组进行检查。结果列出控制器、代理骨骼和参考动画范围。工具通过节点身份识别改名后的对象，并核对所有权、层级和连接。'
HELP['spring.controller_clear']='用户选择控制器、代理骨骼或绑定组。工具将当前结果采样后烘焙到独立动画层，再恢复原连接并移除自身创建的代理节点。动画层在范围外权重为零，原动画继续生效。关闭保留结果时，工具直接恢复原动画。关闭独立动画层时，原输入需要是普通关键帧或固定数值。其他对象或连接加入代理节点后，用户需要先移出这些对象或恢复连接。操作支持整次撤销。'
for key in ('spring.controller_bind','spring.controller_inspect','spring.controller_clear'):SOURCES[key]='Yanbin Bai · springMagic 30400（2021），源码797–853行；独立实现参考动画代理骨链、矩阵转换、连接恢复、身份记录与范围内结果烘焙'

FORMS['spring.pose_reset']=[('mode','姿态处理方式','choice','rotate',[('仅清零当前旋转','rotate'),('按原工具清零旋转与骨骼方向','legacy'),('沿首骨段拉直骨链','straight')]),('hierarchy','处理所选骨骼及其子骨骼','bool',False),('key_pose','在当前帧设置关键帧','bool',False)]
FORMS['spring.bind_pose']=[('pose','绑定姿态节点（空白自动查找）','source',''),('global_pose','恢复世界绑定位置','bool',True),('key_pose','在当前帧设置关键帧','bool',False)]
FORMS['workbench.script_editor']=[('dock','停靠到Maya右侧','bool',True)]
HELP['spring.pose_reset']='用户选择骨骼。仅清零当前旋转会保留jointOrient和rotateAxis。原工具模式会同时清零旋转、jointOrient和rotateAxis，并改变骨骼方向。拉直模式沿每条所选链的首骨段方向排列后续骨段，同时保留骨骼方向设置。用户可以处理子骨骼，或在当前帧设置关键帧。普通动画曲线需要开启关键帧选项，约束和动画层需要先使用独立代理。整批操作支持撤销。'
HELP['spring.bind_pose']='用户选择骨骼或蒙皮模型。工具查找场景已有的绑定姿态，恢复该记录中的全部对象。多个姿态对应同一对象时，用户需要指定姿态节点。恢复世界绑定位置会使用记录中的世界变换；关闭后，工具恢复本地姿态并保留外部父对象运动。对象带有偏移矩阵输入时，用户需要关闭世界位置恢复。普通动画曲线需要启用当前帧关键帧选项。工具检查全部目标的锁定与连接，并支持整批撤销。'
HELP['workbench.script_editor']='工具打开Maya自带的脚本编辑器，或将原生面板停靠到右侧。工具保留已有的脚本页和文字。用户可以重复显示编辑器，并在停靠与浮动之间切换。该操作需要Maya图形界面。'
SOURCES['spring.pose_reset']='Yanbin Bai · springMagic 30400，源码1112–1136行；skinMagic的springStraightCmd调用相同流程。新实现保留明确的原方向清零模式，并提供保留方向的旋转清零与骨链拉直。'
SOURCES['spring.bind_pose']='Yanbin Bai · springMagic 30400，源码1109–1136行；原GoToBindPose对应Maya2025原生dagPose恢复。skinMagic的springSetCmd调用相同流程。'
SOURCES['workbench.script_editor']='Yanbin Bai · springMagic源码302–310行与skinMagic的dockScriptEditorCmd；新实现使用Maya2025原生ScriptEditor面板和workspaceControl，保留已有编辑内容。'

FORMS['animation.offset_keys']=[('amount','偏移量（负值向前或降低）','float',1.,-100000.,100000.),('change','偏移类型','choice','time',[('关键帧时间','time'),('关键帧数值','value')]),('mode','偏移分配','choice','uniform',[('所有对象相同','uniform'),('逐对象递增','stagger'),('逐对象随机','random')]),('order','对象顺序','choice','selection',[('当前选择顺序','selection'),('反转选择顺序','reverse'),('名称顺序','name'),('反转名称顺序','name_reverse'),('随机顺序','random')]),('scope','关键帧范围','choice','auto',[('优先使用选中的关键帧','auto'),('对象全部关键帧','all'),('仅选中的关键帧','selected')]),('attributes','通道名称','optional_words','','留空使用通道盒选择；通道盒无选择时处理全部通道'),('seed','随机种子','int',0,0,2147483647)]
FORMS['animation.infinity']=[('side','延伸方向','choice','both',[('前后两侧','both'),('动画开始之前','pre'),('动画结束之后','post')]),('mode','延伸方式','choice','cycle',[('固定数值','constant'),('线性','linear'),('循环','cycle'),('循环并累加数值','cycleRelative'),('往返','oscillate')]),('attributes','通道名称','optional_words','','留空使用通道盒选择'),('scope','曲线来源','choice','all',[('所选对象或曲线','all'),('优先使用选中关键帧的曲线','auto'),('仅选中关键帧的曲线','selected')])]
FORMS['animation.select_time_curves']=[]
FORMS['workbench.graph_editor']=[('layout','编辑器布局','choice','window',[('独立曲线窗口','window'),('透视与曲线','Persp/Graph'),('透视、曲线与大纲','Persp/Graph/Outliner'),('透视、曲线与超级图','Persp/Graph/Hypergraph'),('透视与大纲','Persp/Outliner')]),('infinity','延伸曲线显示','choice','keep',[('保留当前设置','keep'),('显示','show'),('隐藏','hide'),('切换','toggle')])]
HELP['animation.offset_keys']='用户选择对象、动画曲线或曲线编辑器中的关键帧。自动范围优先处理选中的关键帧，其次使用通道盒选中的通道。逐对象递增从一倍偏移开始。随机时间采用整数帧；随机数值保留原工具的偏移量加一采样范围。固定种子可以重复随机结果。名称排序使用完整路径。工具在关键帧重合或共享曲线要求不同偏移时提示原因，整次操作支持撤销。'
HELP['animation.infinity']='用户选择对象或动画曲线，设置关键帧范围外的数值变化。循环累加会按首尾数值差逐周期叠加；往返会交替正放和倒放。用户可以单独设置前侧或后侧。工具支持通道筛选与整次撤销。'
HELP['animation.select_time_curves']='工具选择当前场景全部以时间为输入的动画曲线。驱动关键帧曲线使用属性数值作为输入，因此保留原选择工具的时间曲线范围。用户可以撤销选择操作。'
HELP['workbench.graph_editor']='工具打开 Maya 原生曲线编辑器或指定的组合布局。用户可以显示、隐藏或切换曲线在关键帧范围外的延伸。工具需要 Maya 图形界面。'
for _id in ('animation.offset_keys','animation.infinity','animation.select_time_curves','workbench.graph_editor'):
    SOURCES[_id]='Carlos Rico Adega，Offset Keyframes 1.1.0（2015）；原始 MEL 附 MIT 许可。工程独立实现 Python 场景操作。'

FORMS['animation.anchor_transform']=[('driver','跟随的驱动物体（留空固定在世界中）','source','','载入驱动物体后，再选择需要固定的控制器或骨骼'),('range_mode','时间范围','choice','selected',[('时间轴选区','selected'),('手动起止帧','manual'),('播放范围','playback')]),('start','开始帧','float',1.,-100000.,100000.),('end','结束帧（包含）','float',24.,-100000.,100000.),('sample','采样间隔','float',1.,.001,10000.),('driver_mode','驱动计算方式','choice','relative',[('保持相对驱动物体的位置','relative'),('按原工具矩阵顺序计算','legacy')]),('skip_uneditable','跳过锁定或受驱动的通道','bool',False),('include_shear','写入保持世界姿态所需的错切','bool',True)]
HELP['animation.anchor_transform']='用户选择脚部控制器、物体或骨骼，并指定需要固定的时间段。驱动物体留空时，工具保持范围首帧的世界姿态；填写驱动物体后，工具保持首帧的相对姿态。工具逐采样时刻写入位置、旋转、缩放与错切关键帧，并保留范围外关键帧。时间轴选区使用Maya显示的实际选中帧，手动结束帧包含在范围内。跳过不可编辑通道可能导致部分固定。操作支持整次撤销。'
SOURCES['animation.anchor_transform']='Robert Joosten · rjAnchorTransform 0.1.0 · 原包附GPL-3.0许可；作者上游为maya-anchor-transform 0.1.1；工程独立实现矩阵求解与关键帧写入。'

FORMS['animation.space_prepare']=[('translation','允许平移跟随','bool',True),('rotation','允许旋转跟随','bool',True)]
FORMS['animation.space_attach']=[('target','驱动物体（留空时使用最后选择）','source','','载入驱动物体后，再选择要附着的控制器'),('translation','新控制器允许平移跟随','bool',True),('rotation','新控制器允许旋转跟随','bool',True)]
FORMS['animation.space_detach']=[]
FORMS['animation.space_inspect']=[]
FORMS['animation.space_keys_select']=[]
FORMS['animation.space_key_jump']=[('direction','跳转方向','choice','next',[('下一切换帧','next'),('上一切换帧','previous')])]
FORMS['animation.space_intervals']=[('start','开始帧（留空使用播放范围）','optional_number','',''),('end','结束帧（留空使用播放范围）','optional_number','','')]
FORMS['animation.space_repair']=[('range_mode','修复范围','choice','current',[('当前切换帧','current'),('播放范围内全部切换帧','playback')])]
FORMS['animation.space_destroy']=[('mode','移除方式','choice','revert',[('恢复原层级与原动画','revert'),('烘焙世界动画后移除','bake')]),('start','烘焙开始帧（留空使用动画范围）','optional_number','',''),('end','烘焙结束帧（留空使用动画范围）','optional_number','',''),('sample','烘焙采样步长','float',1.,0.001,100.)]
FORMS['animation.space_adopt_legacy']=[]
HELP['animation.space_prepare']='选择控制器。工具在其上方创建父级控制组和补偿组，并保留控制器的现有动画。引用控制器需要先在来源场景准备这些组。两个方向不能同时关闭。操作可以整次撤销。'
HELP['animation.space_attach']='选择需要附着的控制器，再指定驱动物体。首次操作会创建父级控制组、补偿组与父子约束。后续操作可以切换到另一驱动物体。工具在当前帧用阶梯关键帧切换约束权重，并补偿控制器位置。控制器自身的动画保持可编辑。Maya经典刚体会在附着帧进入被动状态，并为被动姿态记录阶梯关键帧。已有主动状态或被动姿态动画的刚体需要先单独处理。操作可以整次撤销。'
HELP['animation.space_detach']='选择已经附着的控制器。工具在当前帧把目标权重设为零，并用补偿组关键帧保持控制器位置。此前的附着关键帧保留。Maya经典刚体会在解除帧恢复主动状态；主动后的物体位置由刚体求解器决定。操作可以整次撤销。'
HELP['animation.space_inspect']='选择控制器。工具列出父级控制组、补偿组、当前驱动物体，以及各个目标的权重和切换关键帧。该操作只读取场景。'
HELP['animation.space_keys_select']='选择控制器或其补偿组。工具同时选中父级约束、补偿组和本工具创建的经典刚体曲线。用户可以在Maya时间轴或曲线编辑器中一起移动相关切换关键帧。选择操作支持撤销。'
HELP['animation.space_key_jump']='选择控制器。工具根据实际约束权重关键帧跳转到上一或下一切换帧。当前方向没有关键帧时会说明原因。时间位置变化支持撤销。'
HELP['animation.space_intervals']='选择控制器。工具按播放范围或手动起止帧显示自由状态与各个驱动物体占用的时间区间。右侧端点不属于该区间；下一条区间从该帧开始。打开时间条后，当前帧、切换关键帧、撤销和范围输入会自动刷新。右键单击彩色区间可以选择驱动物体、选择控制器或修复播放范围内的切换跳变。'
HELP['animation.space_repair']='用户一起移动了父级约束和补偿组的切换关键帧后，可以选择控制器并修复当前帧或播放范围。工具临时还原切换前的父级关系，计算该帧应保持的世界位置，然后重写补偿关键帧。工具保留当前时间和选择，整批修复支持撤销。'
HELP['animation.space_destroy']='选择本工具准备过的控制器。恢复模式删除本地父级约束和工具组，保留控制器原有局部动画。Maya经典刚体会恢复附着前的主动状态，并清除本工具创建的主动状态与被动姿态关键帧。引用控制器需要先在来源场景准备两层组，并记录父级及补偿组的原值；恢复时保留来源层级，清除宿主场景的约束与补偿关键帧。烘焙模式按动画范围逐帧记录世界姿态，移除本地工具组后写入控制器的平移与旋转关键帧。经典刚体会在采样后删除刚体和选择节点；共用求解器上的其他刚体会保留，空置的独立求解器会清理。本地控制器的烘焙会替换这些通道的原关键帧，范围外动画需要单独处理。引用控制器的烘焙会写入宿主场景的独立覆盖动画层；来源动画保留，指定范围外仍使用来源动画。额外子对象和锁定通道会被拒绝；本地控制器的非动画曲线输入也会被拒绝。整批操作可以撤销。'
HELP['animation.space_adopt_legacy']='选择旧版ZV Parent Master控制器。工具核对控制器、_SN补偿组、_PH父级控制组和可选的_PC父子约束的名称、层级及驱动连接。结构相符时，工具只添加身份标记和消息连接，原动画与世界姿态保持不变。已预备的引用层级可以通过宿主场景的引用编辑接管；不完整或混杂层级会被拒绝。操作可以整次撤销。'
for _id in ('animation.space_prepare','animation.space_attach','animation.space_detach','animation.space_inspect','animation.space_keys_select','animation.space_key_jump','animation.space_intervals','animation.space_repair','animation.space_destroy','animation.space_adopt_legacy'):
    SOURCES[_id]='Paolo Dominici · ZV Parent Master 1.3.2（原包MIT许可）；本工程独立实现父级控制组、补偿组、阶梯权重切换、跳变修复、本地销毁烘焙、引用层级恢复、经典刚体状态切换与烘焙及旧场景接管。引用动画使用宿主场景的覆盖层烘焙；本地烘焙会精简常数通道关键帧。'

FORMS['animation.reparent_create']=[('mode','代理方式','choice','animation',[('转移世界动画','animation'),('固定当前世界姿态','pin')]),('start','采样开始帧（留空使用动画范围）','optional_number','',''),('end','采样结束帧（留空使用动画范围）','optional_number','',''),('sample','采样步长','float',1.,0.001,100.),('locator_scale','定位器尺寸倍数','float',1.,0.01,100.)]
FORMS['animation.reparent_inspect']=[]
FORMS['animation.reparent_bake_delete']=[('start','烘焙开始帧（留空使用动画范围）','optional_number','',''),('end','烘焙结束帧（留空使用动画范围）','optional_number','',''),('sample','烘焙采样步长','float',1.,0.001,100.)]
HELP['animation.reparent_create']='选择本地控制器或骨骼。转移动画会在指定范围逐帧采样完整世界变换，并创建可编辑代理；固定姿态会让控制器在父级运动时保持当前世界姿态。工具清除控制器原有的变换关键帧，再用代理矩阵驱动控制器。请先确认采样范围覆盖需要保留的动画。整个创建操作可以撤销。引用、锁定、实例和已有外部通道输入会被拒绝。'
HELP['animation.reparent_inspect']='选择由本工具创建代理的控制器。工具列出代理、矩阵节点和代理关键帧。该操作只读取场景。'
HELP['animation.reparent_bake_delete']='选择由本工具创建代理的控制器。工具按指定范围采样代理驱动后的完整世界变换，把动画写回控制器，然后只删除本工具的代理和矩阵节点。工具还原原有偏移矩阵，并核对逐帧世界姿态。采样范围外的动画不会自动重建；整批操作可以撤销。'
FORMS['animation.reparent_relative']=[('target','相对目标（留空使用最后所选对象）','source','',''),('start','采样开始帧（留空使用动画范围）','optional_number','',''),('end','采样结束帧（留空使用动画范围）','optional_number','',''),('sample','采样步长','float',1.,0.001,100.),('locator_scale','定位器尺寸倍数','float',1.,0.01,100.)]
FORMS['animation.reparent_manual_prepare']=[]
FORMS['animation.reparent_manual_complete']=[('start','采样开始帧（留空使用动画范围）','optional_number','',''),('end','采样结束帧（留空使用动画范围）','optional_number','',''),('sample','采样步长','float',1.,0.001,100.)]
FORMS['animation.reparent_manual_cancel']=[]
HELP['animation.reparent_relative']='选择一个或多个控制器，并把最后选中的对象作为相对目标；也可以单独填写目标。工具先记录控制器世界动画，再把代理放到目标层级下。创建时控制器的世界姿态保持不变；后续移动目标会带动代理和控制器。目标位于控制器子层级时，工具会在修改前拒绝，以防依赖循环。'
HELP['animation.reparent_manual_prepare']='选择一个或多个本地控制器。工具创建定位器并自动选中它们，暂时不修改控制器动画。请在Maya视窗中移动或旋转定位器，把它们放到所需枢轴位置，然后执行“完成手动枢轴代理”。'
HELP['animation.reparent_manual_complete']='选择待完成的定位器，或重新选择对应控制器。工具把当前定位器位置作为手动枢轴，逐帧转移控制器世界动画，同时保留定位器与控制器之间的固定偏移。完成前请确认采样范围覆盖需要保留的动画。整个操作可以撤销。'
HELP['animation.reparent_manual_cancel']='选择待完成的定位器或对应控制器。工具只删除本次准备的定位器，保留控制器原有动画；取消操作可以撤销。'
for _id in ('animation.reparent_create','animation.reparent_inspect','animation.reparent_bake_delete','animation.reparent_relative','animation.reparent_manual_prepare','animation.reparent_manual_complete','animation.reparent_manual_cancel'):
    SOURCES[_id]='Dmitrii Kolpakov · reParent Pro 1.5.1（原包2020年源码，无开放许可声明）；本工程独立重建世界矩阵代理、固定姿态、相对目标、手动枢轴和烘焙清理。作者新版2.6.7为单独授权产品，本工程未安装或复制。'
FORMS['animation.reparent_freeze_main']=[('start','采样开始帧（留空使用动画范围）','optional_number','',''),('end','采样结束帧（留空使用动画范围）','optional_number','',''),('sample','采样步长','float',1.,0.001,100.)]
HELP['animation.reparent_freeze_main']='先选主控制器，再选一个或多个跟随控制器。工具逐帧记录跟随控制器的世界变换，把主控制器固定在当前帧姿态并清除它的平移旋转关键帧，然后把跟随控制器重新烘焙为原有世界动画。整个操作可以撤销。'
SOURCES['animation.reparent_freeze_main']='Dmitrii Kolpakov · reParent Pro 1.5.1 的 Freeze main 流程（原包源码 744–925 行，无开放许可声明）；本工程按世界矩阵独立重建。'
FORMS['animation.reparent_ik']=[('start','采样开始帧（留空使用动画范围）','optional_number','',''),('end','采样结束帧（留空使用动画范围）','optional_number','',''),('sample','采样步长','float',1.,0.001,100.),('follow_parent','代理跟随上段控制器的父级','bool',False),('locator_scale','定位器尺寸倍数','float',1.,0.01,100.)]
HELP['animation.reparent_ik']='按顺序选择上段、中段和末端三个 FK 控制器。工具建立临时 IK 骨链、末端定位器和极向量定位器，并把原有动画采样到定位器上。编辑末端或极向量定位器即可用 IK 方式调整手臂或腿；完成后用“烘焙并移除动画代理”写回三个控制器。上段和中段控制器绕骨链的扭转会按 IK 平面对齐。三个控制器共线时工具会在修改前拒绝。'
SOURCES['animation.reparent_ik']='Dmitrii Kolpakov · reParent Pro 1.5.1 的 IK 模式（原包源码 932–1258 行，无开放许可声明）；本工程用矩阵代理独立重建，并处理零长度与共线输入。'
FORMS['animation.curve_filter']=[('mode','过滤方式','choice','smooth',[('平滑 · 向相邻关键帧平均值靠拢','smooth'),('减幅 · 向平均值缩放','dampen'),('中间帧 · 在前后关键帧之间插值','twinner'),('精简 · 删除冗余关键帧','simplify'),('Butterworth 低通','butterworth')]),('strength','强度（0–100）','float',50.,-1.,100.),('start','开始帧（仅对象模式，可留空）','optional_number','',''),('end','结束帧（仅对象模式，可留空）','optional_number','','')]
HELP['animation.curve_filter']='在曲线编辑器选择关键帧后执行，只处理所选关键帧；没有选择关键帧时，处理所选对象的全部动画曲线，可用开始和结束帧限定范围。强度越大效果越强。中间帧方式中 0 表示贴近前一关键帧，100 表示贴近后一关键帧。原版的 Revert 按钮由 Maya 撤销代替。引用或锁定的动画曲线会被拒绝。'
SOURCES['animation.curve_filter']='JAY JMS · CurveFilter（原包仅有 Python 2 字节码，无可读源码与许可声明）。本工程根据界面和字节码中的名称独立定义五种过滤方式，不声称与原算法逐项一致。'
FORMS['scene.unlock_initial_shading']=[]
HELP['scene.unlock_initial_shading']='解除 initialShadingGroup、initialParticleSE 和 lambert1 的节点锁定，以及着色组成员属性的锁定。某些插件或恶意脚本锁定这些节点后，模型无法指定默认材质。该操作可以撤销。'
SOURCES['scene.unlock_initial_shading']='劲爆羊工具盒 · 解锁initialShadingGroup节点（原包为加密 .mst5 载荷，未解密）；本工程按工具名称描述的行为独立实现。'
FORMS['mesh.select_inward_faces']=[]
HELP['mesh.select_inward_faces']='选择一个或多个多边形模型。工具在临时副本上执行 Maya 的“统一法线”，比较每个面的朝向，把与相邻面朝向相反的面选中。原模型不修改。'
SOURCES['mesh.select_inward_faces']='劲爆羊工具盒 · 获取法线朝里的面（原包为加密 .mst5 载荷，未解密）；本工程按工具名称描述的行为独立实现。'
FORMS['workbench.recover_windows']=[]
HELP['workbench.recover_windows']='把位置落在屏幕外的 Maya 窗口移回主屏幕左上区域，窗口大小不变。只在 Maya 图形界面中可用。'
SOURCES['workbench.recover_windows']='劲爆羊工具盒 · 找回丢失的窗口（原包为加密 .mst5 载荷，未解密）；本工程按工具名称描述的行为独立实现。'
FORMS['scene.alembic_paths']=[('search','查找路径文字','text','',''),('replace','替换为','text','',''),('apply','执行替换（不勾选只预览）','bool',False)]
HELP['scene.alembic_paths']='列出场景中 Alembic 缓存节点的文件路径，并预览替换结果和新路径是否存在。勾选“执行替换”后写入新路径，可以撤销。留空选择时处理全部 Alembic 节点。'
SOURCES['scene.alembic_paths']='劲爆羊工具盒 · alembic路径修改器（原包为加密 .mst5 载荷，未解密）；本工程按工具名称描述的行为独立实现。'
FORMS['name.fix_duplicates']=[('scope','范围','choice','scene',[('整个场景','scene'),('所选物体及子层级','hierarchy')])]
HELP['name.fix_duplicates']='工具查找短名称不唯一的 DAG 节点，按从深到浅的顺序改名：名称去掉末尾数字后加新编号，形节点使用“父物体名Shape编号”。命名空间保留，实例只处理一次，引用和锁定节点跳过并报告。未知节点请使用“删除场景未知节点”。'
SOURCES['name.fix_duplicates']='MSTools · 搞定重名的物体和未知节点（检测全部重名节点@zj_v14），原文件无许可声明，本工程独立实现。'
FORMS['name.remove_namespaces']=[]
HELP['name.remove_namespaces']='工具从最深一层开始，把场景中所有非引用命名空间合并到根命名空间。名称冲突由 Maya 自动加编号。含引用或锁定节点的命名空间及其父命名空间保留并报告。'
SOURCES['name.remove_namespaces']='MSTools · 一键去掉空间名字（大肥羊牌贴心小工具，jgRemoveAllNamespaces），原文件无许可声明，本工程独立实现。'
FORMS['curve.lock_objects']=[('curve','曲线','source','','载入一条 NURBS 曲线'),('target','锁定对象','choice','joints',[('新建骨骼','joints'),('所选物体（按选择顺序）','objects'),('只创建控制器','controls')]),('count','创建数量','int',5,1,1000),('prefix','名称前缀','text','','留空使用曲线名称'),('create_controls','创建方块控制器','bool',False),('constraint','控制器约束方式','choice','point',[('点约束','point'),('父子约束','parent')]),('control_size','控制器大小','float',1.,.01,1000.),('joint_radius','骨骼大小','float',1.,.01,1000.),('control_offset','控制器偏移','text','0 0 0','X Y Z'),('group_objects','为物体创建组','bool',False)]
HELP['curve.lock_objects']='工具用 pointOnCurveInfo（按长度百分比）把对象的位移连接到曲线上：1 个放在中点，2 个放在三分点，3 个以上均匀分布并包含两端。开启控制器时，控制器组锁定在曲线上，骨骼或物体被约束到控制器。所选物体模式下，开启“为物体创建组”会把物体的位移和旋转转移到新组。'
SOURCES['curve.lock_objects']='MSTools · 将物体锁定在曲线上（Curve_locked），原文件无许可声明，本工程独立实现。'
FORMS['mesh.rock']=[('rock_type','石头类型','choice','boulder',[('圆石 Boulder','boulder'),('石英 Quartz','quartz'),('石笋 Stalagmite','stalagmite')]),('count','数量','int',5,1,200),('radius','分布半径','float',10.,0.,1000.),('height','高度比例（圆石）','int',2,1,20),('shear','倾斜（圆石）','float',0.,0.,5.),('noise','噪波（圆石）','float',.5,0.,3.),('global_scale','整体缩放','float',1.,.01,100.),('scale_min','最小缩放','float',.5,.01,10.),('scale_max','最大缩放','float',1.,.01,10.),('high_res','高精度（圆石）','bool',False),('seed','随机种子','optional_number','','留空表示每次不同')]
HELP['mesh.rock']='工具在原点生成一组石头模型：圆石为随机棱柱经扰动和平滑；石英为六棱柱加尖顶并随机倾斜，分布半径无效；石笋为多根锥柱合并后扰动平滑，至少 2 根。填写随机种子可得到相同结果。'
SOURCES['mesh.rock']='Rock Generator 2.5 · Terry Stoeger，Copyright (C) 1998-1999 Alias|Wavefront，仅授权其许可用户使用；本工程独立实现，不复制原代码。'
FORMS['file.export_sequence']=[('directory','输出目录','text','',''),('base_name','文件名称','text','model',''),('file_format','格式','choice','obj',[('OBJ','obj'),('Maya ASCII','ma'),('Maya Binary','mb'),('FBX','fbx'),('DAE','dae')]),('start','开始帧','int',1,-100000,100000),('end','结束帧','int',10,-100000,100000),('overwrite','覆盖已有文件','bool',False)]
HELP['file.export_sequence']='工具对每个所选物体逐帧导出所选内容，文件名为“文件名称 + 选择顺序号 + . + 帧号 + . + 扩展名”。执行后恢复当前帧和选择。已有文件默认不覆盖。导出的文件不受撤销影响。'
SOURCES['file.export_sequence']='Animate8 · 老船 · 模型序列输出动画工具；原文件声明限学习与个人创作，商用需授权。本工程独立实现。'
FORMS['attribute.move_user']=[('direction','方向','choice','up',[('上移','up'),('下移','down')]),('attributes','属性名','optional_words','','留空使用通道盒选择')]
HELP['attribute.move_user']='工具把所选自定义属性在通道盒中移动一位，多个属性作为一组移动。属性值、关键帧和连接保留。Maya 不记录属性顺序，撤销无法恢复顺序，请反向再执行一次。锁定属性会阻止执行。'
SOURCES['attribute.move_user']='Animate8 · 老船 · 属性移动绑定工具；原文件声明限学习与个人创作，商用需授权。本工程独立实现。'
FORMS['transform.randomize']=[('channel','通道','choice','translate',[('位移','translate'),('旋转','rotate'),('缩放','scale')]),('axes','轴向','text','xyz','x、y、z 的组合'),('minimum','最小值','float',0.,-100000.,100000.),('maximum','最大值','float',1.,-100000.,100000.),('uniform','各轴使用同一随机值（等比）','bool',False),('seed','随机种子','optional_number','','留空表示每次不同')]
HELP['transform.randomize']='工具为每个所选物体在最小值和最大值之间设置随机通道值。等比选项让同一物体的各轴使用同一值。锁定或有输入连接的通道会阻止执行。'
SOURCES['transform.randomize']='Animate8 · 老船 · 批量随机摆放物体动画工具；原文件声明限学习与个人创作，商用需授权。本工程独立实现。'
FORMS['select.random']=[('mode','方式','choice','percent',[('百分比','percent'),('个数','count')]),('value','数值','float',50.,0.,100000000.),('seed','随机种子','optional_number','','留空表示每次不同')]
HELP['select.random']='工具从当前选择的物体或点、线、面中随机保留一部分。随机个数需要至少为 1，且小于原选择数量。'
SOURCES['select.random']='MSTools · 随机选择（小静），原文件无许可声明，本工程独立实现。'
FORMS['attribute.channel_flags']=[('translate','位移','choice','keyable',[('不修改','skip'),('可设关键帧','keyable'),('可设关键帧并锁定','keyable_locked'),('隐藏','hidden'),('隐藏并锁定','hidden_locked')]),('rotate','旋转','choice','keyable',[('不修改','skip'),('可设关键帧','keyable'),('可设关键帧并锁定','keyable_locked'),('隐藏','hidden'),('隐藏并锁定','hidden_locked')]),('scale','缩放','choice','keyable',[('不修改','skip'),('可设关键帧','keyable'),('可设关键帧并锁定','keyable_locked'),('隐藏','hidden'),('隐藏并锁定','hidden_locked')]),('visibility','显示','choice','keyable',[('不修改','skip'),('可设关键帧','keyable'),('可设关键帧并锁定','keyable_locked'),('隐藏','hidden'),('隐藏并锁定','hidden_locked')]),('hierarchy','包含所有子物体','bool',False)]
HELP['attribute.channel_flags']='工具设置所选变换节点、骨骼和 IK 手柄的位移、旋转、缩放与显示通道的可设关键帧和锁定状态。其他节点类型不处理，引用或锁定节点跳过并报告。'
SOURCES['attribute.channel_flags']='Animate8 · 老船 · 通道盒变换及显示属性编辑动画工具；原文件声明限学习与个人创作，商用需授权。本工程独立实现。'
FORMS['attribute.toggle_visibility']=[('shapes','应用到形节点','bool',False),('lock','锁定显示属性','bool',True)]
HELP['attribute.toggle_visibility']='工具把所选物体（或其形节点）的显示属性取反，可同时锁定。显示属性有输入连接时拒绝执行。'
SOURCES['attribute.toggle_visibility']='Animate8 · 老船 · 批量隐藏/显示物体绑定工具；原文件声明限学习与个人创作，商用需授权。本工程独立实现。'
FORMS['mesh.fix_far_smooth']=[]
HELP['mesh.fix_far_smooth']='适用于远离原点、平滑后出现凹凸的模型。工具把原模型上游的平滑节点细分设为 0，复制一个 *_fix 模型：顶点移到原点附近，变换节点补回偏移，再用包裹变形跟随原模型，原模型隐藏。随后对 *_fix 模型执行平滑。'
SOURCES['mesh.fix_far_smooth']='MSTools · 修复模型过远出错（大肥羊牌贴心小工具，smooth_fix），原文件无许可声明，本工程独立实现。'
FORMS['mesh.select_duplicate_faces']=[('decimals','比较精度（小数位）','int',4,0,8)]
HELP['mesh.select_duplicate_faces']='工具比较每个所选模型的面中心（物体空间，按小数位取整），选择与前面某个面中心重合的面。'
SOURCES['mesh.select_duplicate_faces']='MSTools · 查找模型相同的面，原文件无许可声明，本工程独立实现。'
FORMS['file.open_project_folder']=[('folder','子目录','text','','留空打开工程根目录，例如 scenes 或 images/tmp'),('open_folder','在资源管理器中打开','bool',True)]
HELP['file.open_project_folder']='工具列出当前工程目录下的子目录，并在资源管理器中打开工程根目录或指定子目录。'
SOURCES['file.open_project_folder']='MSTools · 快速打开工程目录（cx_openCurrentProjectWindow），原文件无许可声明，本工程独立实现。'
FORMS['security.scan_scene_scripts']=[('remove','删除找到的恶意脚本节点','bool',False)]
HELP['security.scan_scene_scripts']='工具检查当前场景的 scriptNode：名称或脚本含“普天同庆”病毒特征字符串，或同时出现 fopen、fprint、fclose 时判定为恶意。默认只报告；开启删除后解锁并删除，可撤销。引用中的节点只报告。删除后需要保存场景。'
SOURCES['security.scan_scene_scripts']='HolyPipe 红鲸影视 · 普天同庆查杀工具 20200623.0（文件声明版权所有，无开放许可），本工程按其判定规则独立实现。'
FORMS['security.scan_user_scripts']=[('directories','检查目录','optional_words','','留空检查 Maya 用户脚本目录'),('quarantine','隔离感染文件（改名）','bool',False)]
HELP['security.scan_user_scripts']='工具检查用户脚本目录中的 .mel 和 .py 文件是否含“普天同庆”病毒特征字符串。默认只报告；开启隔离后把文件改名为 *.ubik_quarantine，不删除文件。'
SOURCES['security.scan_user_scripts']='HolyPipe 红鲸影视 · 普天同庆查杀工具 20200623.0（文件声明版权所有，无开放许可），本工程按其判定规则独立实现。'
FORMS['security.scan_ma_files']=[('directory','扫描目录','text','',''),('recursive','包含子目录','bool',True),('fix','修复（先备份为 .putiantongqing）','bool',False)]
HELP['security.scan_ma_files']='工具按原查杀工具规则扫描目录中的 .ma 文件。默认只报告；开启修复后先备份为 *.ma.putiantongqing，再删除被感染的 script 节点段落，其他内容不变。'
SOURCES['security.scan_ma_files']='HolyPipe 红鲸影视 · 普天同庆查杀工具 20200623.0（文件声明版权所有，无开放许可），本工程按其判定规则独立实现。'
FORMS['file.rename_textures']=[('template','命名模板','text','Project_Char_Part_Attr','Attr 会替换为属性命名'),('target_dir','另存目录','text','','留空保存到贴图所在目录'),('tokens','属性命名','text','baseColor=BaseColor color=BaseColor specularColor=Specular emissionColor=Emission normalCamera=Bump aiMatteColor=Matte','属性=名称，空格分开'),('shader_types','材质类型','text','aiStandardSurface standardSurface lambert phongE blinn aiLayerShader phong layeredShader','空格分开'),('preview','只预览','bool',False)]
HELP['file.rename_textures']='工具找到所选模型材质上游的 file 节点，判断贴图连接到材质的哪个属性，按模板生成新文件名并复制贴图（UDIM 复制全部贴图块），然后把 file 节点指向新文件。新文件会覆盖已有文件或彼此重名时拒绝执行。原贴图保留；撤销只恢复节点路径，不删除复制出的文件。'
SOURCES['file.rename_textures']='MSTools · rename_shader_textures v1.09（小静），原文件无许可声明，本工程独立实现。'
FORMS['animation.time_warp']=[('scope','包裹范围','choice','selected',[('所选物体的动画曲线','selected'),('场景全部动画曲线','all')]),('start','开始帧（留空用播放范围）','optional_number','',''),('end','结束帧（留空用播放范围）','optional_number','','')]
HELP['animation.time_warp']='工具创建一条 animCurveTT 时间曲线（开始帧对开始帧、结束帧对结束帧，线性），连接到所选物体或场景全部位移、旋转、缩放类动画曲线的时间输入。在曲线编辑器中移动时间曲线的结束关键帧即可整体拉长或压缩动画，也可以添加关键帧做局部变速。工具同时创建 timeWarpLoc 定位器，其 warpedTime 属性显示包裹后的时间。时间输入已有连接的曲线会被拒绝。原版 0–100 区间外为常量，这里改为线性延伸。'
SOURCES['animation.time_warp']='Animate8 · 时间包裹工具.mel 41–77 行（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。）'
FORMS['animation.noise_expression']=[('translate','移动随机','bool',True),('rotate','旋转随机','bool',False),('scale','缩放随机','bool',False),('axes','轴向','text','xyz','x、y、z 的组合'),('minimum','最小随机系数','float',0.,0.,10000.,3),('maximum','最大随机系数','float',.5,0.,10000.,3),('seed','随机种子','int',0,0,2147483647)]
HELP['animation.noise_expression']='选择多个物体，第一个物体作为控制物体。工具为每个所选物体的所选通道创建 noise(time×频率×随机系数)×振幅×随机系数 表达式，缩放通道使用 (噪波×振幅+振幅)×scl。频率和振幅属性（沿用原版名称 trsFrequcy、trsAmplitude、rotFrequcy、rotAmplitude、sclFrequcy、sclAmplitude、scl）添加在控制物体上。已锁定或已有输入的属性会跳过并列出。'
SOURCES['animation.noise_expression']='Animate8 · 随机表达式动画工具.mel 12–343 行（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。）'
FORMS['animation.delay_expression']=[('channel','延迟通道','choice','translate',[('位移','translate'),('缩放','scale')]),('axes','轴向','text','x','x、y、z 的组合'),('minimum','最小随机系数','float',1.,.01,10000.,3),('maximum','最大随机系数','float',1.,.01,10000.,3),('seed','随机种子','int',0,0,2147483647)]
HELP['animation.delay_expression']='先选择驱动物体，再按顺序选择跟随物体。工具为每个跟随物体建立一个枢轴位于该物体的父组，组的通道读取驱动物体在 (当前帧 − 延迟×序号) 时的位移或缩放值，再乘以 (1+额外系数×序号) 和随机系数。位移方式还使用二次偏移项 trsDelay_bias。驱动物体上的 delayExpressionTrsOn 或 sclDelayExpressionOn 属性通过 condition 节点开关全部表达式。'
SOURCES['animation.delay_expression']='Animate8 · 位移延迟表达式工具.mel 57–136 行、缩放延迟表达式工具.mel 56–126 行（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。）'
FORMS['animation.tween_key']=[('ratio','比例（0 = 前一帧，100 = 后一帧）','float',50.,-100.,200.,1),('time','插帧时间（留空用当前帧）','optional_number','',''),('attributes','通道名称','optional_words','','留空使用通道盒选择；无选择时处理全部动画曲线'),('special_tick','标记为特殊关键帧','bool',False)]
HELP['animation.tween_key']='在当前帧为所选物体的动画曲线插入关键帧，数值 = 前一关键帧 + (后一关键帧 − 前一关键帧) × 比例。比例小于 0 或大于 100 时产生过冲。新关键帧的入切线沿用前一关键帧的出切线，出切线沿用后一关键帧的入切线；任一侧为 fixed 时使用全局默认切线，后一关键帧为 step 时保持 step。当前帧前后缺少关键帧的曲线会跳过。原版的交互滑块、按钮组和选择集管理窗口不迁移。'
SOURCES['animation.tween_key']='tweenMachine 3.0.0b1c · Justin S Barrett（justinsbarrett.com）。文件内没有许可证文字，本工程按 tween() 102–192 行的行为独立实现，未复制代码。'
FORMS['camera.shake']=[('camera','摄像机','source','','留空使用当前选择'),('connection','连接方式','choice','parent',[('父子关系','parent'),('父约束','constrain')]),('animation','摄像机原动画','choice','transfer',[('转移到控制器','transfer'),('删除','delete')]),('magnitude','总强度','float',1.,-500.,500.,3),('frequency_rot','旋转频率','float',1.,-500.,500.,3),('amplitude_rot','旋转振幅','float',1.,-500.,500.,3),('frequency_trans','位移频率','float',1.,-500.,500.,3),('amplitude_trans','位移振幅','float',1.,-500.,500.,3),('seed','随机种子','int',0,0,99999)]
HELP['camera.shake']='工具为透视摄像机建立 控制器 > Top > Mid > Low 定位器层级。摄像机的位移和旋转动画曲线转移到控制器（或删除），摄像机作为 Low 的子物体或被 Low 父约束。表达式用噪波驱动 Mid 的 XYZ 旋转和 XY 位移。控制器上有 magnitude、seedRot、frequencyRot、amplitudeRot、seedTrans、frequencyTransX/Y、amplitudeTransX/Y 九个属性；magnitude 为 0 时关闭抖动。节点名称带摄像机名，可以为多个摄像机分别建立。引用、锁定或被约束的摄像机会被拒绝。'
SOURCES['camera.shake']='Camera Shaker Maker · Copyright 2010 Rob Skiena, All rights reserved。本工程只参考 camShakerMaker 108–303 行的层级与通道布局，噪波表达式与转移流程独立实现。'
FORMS['animation.mirror_pair']=[('mode','配对方式','choice','name',[('按名称替换自动配对','name'),('两个所选物体（先输出后输入）','two')]),('search','选择物体字符','text','_l',''),('replace','查找物体字符','text','_r','')]
HELP['animation.mirror_pair']='按名称方式：对每个所选物体，把名称中的查找字符换成替换字符，找到唯一的对称物体后建立配对。两个物体方式：第一个为输出，第二个为输入。配对用 gtAnimCuvreMirrorConnetAttr 属性之间的连接记录，与原工具兼容。未匹配的物体列在结果中。'
SOURCES['animation.mirror_pair']='Animate8 · 镜像角色动画曲线工具.mel（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。） 148–235 行'
FORMS['animation.mirror_select']=[('role','选择类型','choice','outputs',[('场景中的输出物体','outputs'),('场景中的输入物体','inputs'),('所选物体中未配对的物体','unpaired')])]
HELP['animation.mirror_select']='选择场景中全部配对输出物体或输入物体，或在当前选择中找出没有配对的物体。'
SOURCES['animation.mirror_select']='Animate8 · 镜像角色动画曲线工具.mel（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。） 237–494 行'
FORMS['animation.mirror_copy']=[('mode','拷贝方式','choice','pose',[('当前姿态','pose'),('动画曲线','curves')]),('translate','应用位移','bool',True),('rotate','应用旋转','bool',True),('scale','应用缩放','bool',False),('flip','反向通道','optional_words','tx','空格分隔，例如 tx ry rz'),('key','姿态方式时设置关键帧','bool',False)]
HELP['animation.mirror_copy']='选择配对的一侧执行。姿态方式把当前通道值写到配对物体；动画曲线方式复制动画曲线并替换配对物体已有的曲线。反向通道中列出的通道取负值。锁定的通道跳过；被非关键帧节点控制的通道跳过并列出。不要同时选择配对的两侧。原版隐藏的驱动关键帧分支没有界面入口，不迁移。'
SOURCES['animation.mirror_copy']='Animate8 · 镜像角色动画曲线工具.mel（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。） 496–1268 行'
FORMS['animation.mirror_shape']=[('color','颜色索引（-1 保持）','int',-1,-1,31)]
HELP['animation.mirror_shape']='用配对物体的曲线形状替换所选控制器的形状，控制点在局部坐标中取反（等同原版的三轴 -1 缩放）。保留原形状名称和显示属性的输入连接。原版按 _l/_r 固定设置颜色 22/13，这里改为可选颜色索引。'
SOURCES['animation.mirror_shape']='Animate8 · 镜像角色动画曲线工具.mel（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。） 1271–1391 行'
FORMS['animation.inbetween_shape_bake']=[('playback','使用播放范围','bool',True),('start','开始帧','int',1,-1000000,1000000),('end','结束帧','int',24,-1000000,1000000),('hide_source','完成后隐藏来源','bool',True)]
HELP['animation.inbetween_shape_bake']='工具在开始帧复制模型作为烘焙模型，用结束帧的形状作为混合变形目标（权重 1），中间每一帧的形状作为该目标的中间帧（权重 = 帧进度，保留三位小数；超过 999 帧时按步长取样），权重从 0 到 1 线性设置关键帧。拓扑在范围内需要保持一致。每帧一个独立目标的方式使用已有的“变形模型转逐帧形状动画”（animation.deformer_sequence）。'
SOURCES['animation.inbetween_shape_bake']='Animate8 · 物体动画烘培工具.mel 39–121 行 gtBakeGeoProc（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。）'
FORMS['animation.vertex_bake']=[('playback','使用播放范围','bool',True),('start','开始帧','int',1,-1000000,1000000),('end','结束帧','int',24,-1000000,1000000)]
HELP['animation.vertex_bake']='工具复制所选模型（世界坐标、无历史），每帧把来源顶点的世界位置写成副本的顶点偏移（pnts）并设置关键帧。结果不依赖骨骼或变形器，可以导出到其他软件。顶点多、帧数多时耗时较长。'
SOURCES['animation.vertex_bake']='Animate8 · 模型顶点烘焙关键帧工具.mel 27–73 行（劲爆羊工具盒 · Animate8 老船动画吧 MEL（文件头仅写“仅供学习研究，未经授权请勿商用”，无开放许可）；本工程按读取的行为独立实现。）'
FORMS['animation.ghost_create']=[('frames','残影帧','choice','current',[('当前帧','current'),('范围内每一帧','range'),('控制器在范围内的关键帧','keys')]),('start','开始帧（留空用播放范围）','optional_number','',''),('end','结束帧（留空用播放范围）','optional_number','',''),('key_source','关键帧控制器','source','','关键帧方式使用'),('source','模型来源','choice','selection',[('所选模型','selection'),('场景中可见的蒙皮模型','skinned')]),('slot','颜色槽','choice','A',[('A','A'),('B','B')]),('color','线条颜色','choice','red',[('黑','black'),('白','white'),('灰','grey'),('红','red'),('绿','green'),('蓝','blue'),('黄','yellow')]),('line_width','线宽','float',.1,.001,100.,3),('smooth','平滑一级','bool',False),('replace','先删除已有残影','bool',False),('face_set','只保留集合中的面','text','','可选：面集合名称，原版固定为 ghostSet')]
HELP['animation.ghost_create']='工具在指定帧复制模型并合并为冻结的残影模型，放在隐藏组 ubikGhosts 下，用 pfxToon 轮廓线显示。同一帧再次生成会替换旧残影。A、B 两个颜色槽各有一个轮廓节点。看不到线条时，在视图显示过滤中启用 Strokes。完成动画后使用“删除动画残影”清理场景。'
SOURCES['animation.ghost_create']='bhGhost 1.32 · Brian Horgan（graphite9.com），免费提供、“as is”，无许可证文字。本工程按读取的行为独立实现。 参考 bhGhostFrame 356–414 行、bhGhostIt 417–831 行、bhAddAllSkinned 1263–1289 行。'
FORMS['animation.ghost_clear']=[('scope','范围','choice','all',[('全部残影','all'),('当前帧残影','current')]),('remove_trackers','同时删除跟踪球','bool',False)]
HELP['animation.ghost_clear']='删除全部残影与轮廓节点，或只删除当前帧的残影。原版 Bust1 把残影缩放为 0，这里直接删除。'
SOURCES['animation.ghost_clear']='bhGhost 1.32 · Brian Horgan（graphite9.com），免费提供、“as is”，无许可证文字。本工程按读取的行为独立实现。 参考 bhBustIt / bhBust1 293–353 行、bh_deleteGhostTrackers 1255–1261 行。'
FORMS['animation.ghost_display']=[('visible','显示残影','bool',True),('slot','颜色槽','choice','all',[('全部','all'),('A','A'),('B','B')]),('color','线条颜色','choice','keep',[('保持','keep'),('黑','black'),('白','white'),('灰','grey'),('红','red'),('绿','green'),('蓝','blue'),('黄','yellow')]),('line_width','线宽（留空保持）','optional_number','',''),('hide_on_playback','播放时隐藏','bool',False)]
HELP['animation.ghost_display']='切换残影显示，修改线条颜色和线宽。播放时隐藏通过 hideOnPlayback 显示层实现，关闭该选项会删除这个显示层。'
SOURCES['animation.ghost_display']='bhGhost 1.32 · Brian Horgan（graphite9.com），免费提供、“as is”，无许可证文字。本工程按读取的行为独立实现。 参考 bh_LineThickness 833–860 行、bhToggleGhosts 862–875 行、颜色 878–1057 行、bhHideGhostsSetup 199–243 行。'
FORMS['animation.ghost_tracker']=[('radius','球体半径','float',1.,.001,10000.,3)]
HELP['animation.ghost_tracker']='选择一个控制器或物体，工具创建一个父约束到该物体的低面数球体。选择球体后生成残影，可以显示该点的运动轨迹。'
SOURCES['animation.ghost_tracker']='bhGhost 1.32 · Brian Horgan（graphite9.com），免费提供、“as is”，无许可证文字。本工程按读取的行为独立实现。 参考 bh_addGhostTracker 1206–1253 行。'
FORMS['scene.hud_info']=[('mode','操作','choice','create',[('创建或更新','create'),('移除','remove')]),('artist','动画作者','text','',''),('scene_name','显示场景文件名','bool',True),('date','显示日期时间','bool',True),('frame','显示当前帧','bool',True),('scene_number','镜头号','text','',''),('status','当前状态','text','','例如 Work In Progress')]
HELP['scene.hud_info']='在视图中显示动画作者、场景文件名、日期时间、镜头号、当前状态和当前帧。文本为空的行不显示。HUD 属于界面状态，不进入撤销；需要 Maya 图形界面。'
SOURCES['scene.hud_info']='劲爆羊工具盒 · HUD信息设置工具.mel 118–261 行（作者未署名，无许可证文字）；本工程独立实现。'
FORMS['pose.to_shelf']=[('mode','按钮内容','choice','pose',[('所选物体的当前姿态','pose'),('当前选择','selection')]),('label','按钮标签','text','',''),('shelf','工具架（留空用当前工具架）','text','','')]
HELP['pose.to_shelf']='姿态方式记录所选物体全部可写、未锁定、可设关键帧的属性值，按钮执行时逐个恢复，失败的属性跳过。选择方式记录完整路径，按钮执行时重新选择仍存在的物体。需要 Maya 图形界面；按钮随 Maya 工具架保存。'
SOURCES['pose.to_shelf']='Pose 2 Shelf v1.1 · Erick Miller（Highend3d.com，2002），文件内没有许可证文字；本工程按 87–182 行的行为独立实现。'
FORMS['vehicle.wheel_roll']=[('diameter','车轮直径（0 = 按包围盒）','float',0.,0.,100000.),('axis','转动轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('forward','前进方向（父空间）','choice','Z',[('X','X'),('Y','Y'),('Z','Z')]),('start_frame','复位帧','int',1,-100000,100000),('reverse','反向','bool',False)]
HELP['vehicle.wheel_roll']='选择车轮或其滚动组后执行。工具在每帧按车轮沿前进方向的位移累加转角：转角 = 位移 /（π × 直径）× 360。复位帧及之前转角回到初始值。车轮上会添加 rollDiameter、autoRoll、rollStartFrame 属性。动画需要从复位帧开始顺序播放。'
SOURCES['vehicle.wheel_roll']='老船@动画吧 Animate8 · 汽车载具轮胎自动转动绑定工具（2016，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.path_drive']=[('name','名称','text','vehicle',''),('length','路径长度','float',36.,.001,1000000.)]
HELP['vehicle.path_drive']='选择一个载具根节点后执行。工具创建路径主控制器、沿 +Z 的十段路径曲线和按播放范围设置关键帧的运动路径，并把根节点放到运动节点下。主控制器的 travelDistance 显示已行驶距离。编辑曲线 CV 可修改路线。'
SOURCES['vehicle.path_drive']='老船@动画吧 Animate8 · 汽车载具轮胎自动转动绑定工具（2016，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.front_steer']=[('path','路径曲线','source','','')]
HELP['vehicle.front_steer']='载入路径曲线，再选择两个或更多前轮。工具转动每个前轮的父组，所以前轮应有各自的父组。转向控制器的 autoSteer 为 10 时沿路径切线自动转向，为 0 时由控制器的 Y 旋转手动转向，中间值混合两者。'
SOURCES['vehicle.front_steer']='老船@动画吧 Animate8 · 汽车载具轮胎自动转动绑定工具（2016，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.ground_contact']=[('ground','地面模型或曲面','source','','')]
HELP['vehicle.ground_contact']='载入地面模型或 NURBS 曲面，再选择车轮。工具在车轮上方插入一个初始为单位矩阵的偏移组，按最近地面点相对初始位置的高度差移动车轮，不修改车轮自身通道。groundStick（0–10）控制附着强度。'
SOURCES['vehicle.ground_contact']='老船@动画吧 Animate8 · 汽车载具轮胎自动转动绑定工具（2016，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.body_follow']=[('body','车身节点','source','','')]
HELP['vehicle.body_follow']='载入车身，再选择至少三个车轮。车轮应分布在车身局部前后和左右两侧，且不在车身层级内。工具在车身上方插入跟随组：随车轮平均高度移动，按前轮和左侧车轮的高度差俯仰和侧倾。'
SOURCES['vehicle.body_follow']='老船@动画吧 Animate8 · 汽车载具轮胎自动转动绑定工具（2016，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.track_curve']=[]
HELP['vehicle.track_curve']='按顺序选择至少三个链节。工具通过链节轴心创建周期曲线，并重建为每个链节一段。'
SOURCES['vehicle.track_curve']='老船@动画吧 Animate8 · MAYA链条履带自动滚动绑定工具（2017，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.track']=[('curve','链条曲线','source','',''),('count','链节数量（0 = 自动）','int',0,0,2000),('spacing','链节间距','float',0.,-100000.,100000.),('forward','控制器前进方向','choice','Z',[('X','X'),('Y','Y'),('Z','Z')]),('start_frame','复位帧','int',1,-100000,100000)]
HELP['vehicle.track']='载入闭合曲线后选择链节。只选一个链节时按曲线长度 /（链节 Z 向长度 + 间距）复制链节；选多个链节时把它们按最近曲线位置附着到曲线上。工具创建放大 1.2 倍的控制器：控制器沿前进方向移动时链节自动沿曲线滚动，roll 属性按百分比手动偏移，reverse 反向，autoRoll 关闭自动。'
SOURCES['vehicle.track']='老船@动画吧 Animate8 · MAYA链条履带自动滚动绑定工具（2017，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.gear_roll']=[('source','驱动来源','source','','链条控制器或主动齿轮'),('mode','驱动方式','choice','track',[('链条控制器的行驶距离','track'),('主动齿轮的旋转','gear')]),('axis','转动轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('reverse','反向','bool',False)]
HELP['vehicle.gear_roll']='载入驱动来源后选择齿轮。链条方式按 trackTravel /（π × 齿轮直径）× 360 转动；齿轮方式按两个齿轮包围盒直径之比反向转动。齿轮上的 gearRatio 属性可调整速度和方向。原工具为每个齿轮创建关节并蒙皮，本工具直接驱动齿轮的旋转通道。'
SOURCES['vehicle.gear_roll']='老船@动画吧 Animate8 · MAYA链条履带自动滚动绑定工具（2017，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['vehicle.track_joints']=[]
HELP['vehicle.track_joints']='选择链节后执行。工具在链节中心创建根关节，为每个链节创建一个通过矩阵跟随链节的子关节，可用于把整条履带合并为一个蒙皮模型。'
SOURCES['vehicle.track_joints']='老船@动画吧 Animate8 · MAYA链条履带自动滚动绑定工具（2017，声明“仅供学习研究和个人创作使用，未经授权请勿商用”，无开放许可）。本工程按 MEL 行为独立实现。'
FORMS['rig.ribbonize']=[('prefix','前缀','text','ribbon',''),('control_count','控制器数量','int',5,2,200),('joint_count','绑定骨骼数量','int',29,2,1000),('add_fk','添加 FK 控制器','bool',False),('deformer','曲面变形方式','choice','skin',[('蒙皮（skinCluster）','skin'),('线变形器（wire）','wire')])]
HELP['rig.ribbonize']='选择一个 NURBS 曲面。工具先把较长方向转为 U。开放曲面使用蒙皮时，调用 jt.ribbon 的曲面模式创建驱动骨骼、原生蒙皮、毛囊和绑定骨骼。周期曲面（圆柱）或选择线变形器时，工具按 ao_ribbonizer 结构创建总控制器、IK 控制器、控制骨骼和毛囊：U 方向闭合时控制器和骨骼按 1/n 均匀分布，接缝处不重复；线变形器模式用一条经过 2n-1 个采样点的曲线驱动曲面，控制骨骼蒙皮到该曲线，控制器的 rotateX 驱动线变形器扭转。添加 FK 时，在 IK 控制器上方创建一条 FK 控制链；U 方向闭合时跳过 FK。'
SOURCES['rig.ribbonize']='Orkhan Ashrafov · ao_ribbonizer.py 2.0（2018，文件只有版权声明，没有许可文本；作者后续在 Gumroad 免费发布 oa_ribbonizer 2.0.1）。本工程复用 jt.ribbon，独立实现方向判断、FK 层、周期曲面与线变形器模式。'
FORMS['rig.skirt']=[('chains','链条数量','int',8,1,500),('joints','每条骨骼数','int',5,2,500),('along','骨骼方向','choice','V',[('沿 V 方向（链条沿 U 分布）','V'),('沿 U 方向（链条沿 V 分布）','U')]),('end_control','末端也创建控制器','bool',False),('prefix','前缀','text','skirt','')]
HELP['rig.skirt']='选择一个 NURBS 曲面（通常已蒙皮到身体）。工具在曲面上按网格采样，创建多条 FK 控制链：控制器偏移组随曲面变形移动并对准下一个采样点，曲面法线作为上方向；蒙皮骨骼链跟随控制器。分布方向为闭合或周期时，链条不在接缝处重复。'
SOURCES['rig.skirt']='ChenLiang.Miao · skirtRig v1.5 / createCtrl.py（2019，无许可声明）。本工程按原节点结构独立实现。'
FORMS['uv.transfer']=[('sources','UV 来源模型','optional_words','','留空时最后选择的模型作为来源；多个名称用空格分开'),('match','对应方式','choice','single',[('一个来源传给全部目标','single'),('按顶点数对应','vertex_count'),('按 vtx[0] 最近位置对应','nearest')]),('space','采样空间','choice','topology',[('拓扑 · 相同拓扑','topology'),('世界空间 · 不同拓扑需位置重合','world'),('物体空间','local')]),('hierarchy','包含所选组的子模型','bool',False),('shading','同时传递材质','bool',False),('delete_history','完成后删除目标历史','bool',True)]
HELP['uv.transfer']='选择目标模型，最后选择 UV 来源模型后执行；也可以在“UV 来源模型”中填写一个或多个来源。拓扑空间要求来源和目标的顶点数与面数相同，不同拓扑（例如重拓扑后的模型）请使用世界空间，并保证两者形状和位置重合。已蒙皮或有变形器的目标会把 UV 写入底层原始形状，不影响变形。按顶点数对应时，多个来源顶点数相同的目标会被跳过并在结果中列出。传递所有 UV 集。'
SOURCES['uv.transfer']='大肥羊 · 不同拓扑传递UV工具、批量传递UV；老船（Animate8.com）· 多边形uv传递工具。原包未附开放许可，本工程按读取到的命令参数独立实现。'
FORMS['uv.select_problem_faces']=[('check','检查内容','choice','overlap',[('UV 重叠的面','overlap'),('跨越 UV 象限的面','cross_tile')]),('uv_set','UV 集','text','','留空使用当前 UV 集')]
HELP['uv.select_problem_faces']='选择模型或组后执行，选中有问题的面。重叠检查找出 UV 边相交的面，以及完全叠在一起或互相包含的面；跨象限检查找出 UV 跨过整数 U 或 V 边界的面，正好落在边界上的面不算。没有 UV 的面不参与检查。'
SOURCES['uv.select_problem_faces']='KaiJun Fan · check_core（check_uv_overlapping、check_functions.uv_face_cross_quadrant），经大肥羊 KaiJun_Fan_UV检查工具调用。原代码无许可声明，本工程独立实现。'
FORMS['uv.checker_material']=[('action','操作','choice','assign',[('指定到所选模型或面','assign'),('恢复默认材质','unassign'),('只修改重复次数','repeat'),('删除棋盘格材质','delete')]),('repeat','重复次数（1=1K … 32=32K）','int',4,1,64),('texture','贴图文件','text','','留空使用 Maya 程序棋盘格；也可填写 UV 检查图路径')]
HELP['uv.checker_material']='为所选模型或面指定 ubikUvChecker 材质，用于检查 UV 拉伸和密度。重复次数对应原工具的 1K/2K/4K/8K/16K/32K 按钮。恢复默认材质会把所选对象指定为 initialShadingGroup，不会还原原来的材质。删除时，场景中使用棋盘格的对象全部改为默认材质。'
SOURCES['uv.checker_material']='Erik Lehmann · EL Checker Pattern v2.0（Copyright (c) 2019 Erik Lehmann；JBY 修改版）。原包未附许可文本，本工程独立实现；原包自带的 PNG 检查图不随工程发布。'
FORMS['mesh.select_components']=[('kind','组件类型','choice','triangles',[('三角面','triangles'),('四边面','quads'),('多边面（N-Gon）','ngons'),('凹面','concave'),('带洞面','holed'),('重叠面（Lamina）','lamina'),('非流形边与顶点','nonmanifold'),('边界边','border')])]
HELP['mesh.select_components']='选择模型或组后执行，选中对应类型的面、边或顶点；没有找到时清空选择。不会修改 Maya 的多边形选择约束设置。'
SOURCES['mesh.select_components']='大肥羊 · 找三角面大法、找边缘线大法；Erik Lehmann · SelectBadGeo v1.1（MIT License，Copyright (c) 2017 Erik Lehmann）。本工程用 OpenMaya 独立实现。'
FORMS['mesh.select_every_nth_edge']=[('mode','选择方式','choice','loop',[('沿循环边','loop'),('沿环形边','ring'),('沿边界','border'),('隔行选择整条循环边','ring_loops')]),('step','间隔（每 N 条选一条）','int',2,1,999)]
HELP['mesh.select_every_nth_edge']='先选择一条或多条边。沿循环、环形或边界方向每隔 N 条选一条；隔行选择整条循环边时，沿环形方向每隔 N 条取一条，再扩展为整条循环边（原“隔行选线大法”，N=2）。'
SOURCES['mesh.select_every_nth_edge']='大肥羊 · 隔行选线大法；Erik Lehmann · EL_NthEdge v1.0（Copyright (c) 2019 Erik Lehmann）。两者合并，使用 Maya 自带 polySelect -everyN。'
FORMS['mesh.unsmooth']=[('flip','交换原始点与面中心点','bool',False)]
HELP['mesh.unsmooth']='选择经过一次平滑细分（Smooth 1 级）的四边面模型，删除面中心点所在的循环边，恢复为细分前的布线。模型需为全四边面且连续。默认按顶点编号判断原始点；结果顶点数不符时会撤销并报错，可勾选交换后重试。执行一次只减少一级。'
SOURCES['mesh.unsmooth']='大肥羊 · 反向smooth模型。原代码无许可声明；本工程按拓扑分类独立实现。'
FORMS['mesh.arc_edge_loop']=[('even','均匀间距','bool',True)]
HELP['mesh.arc_edge_loop']='在一个模型上选择一段连续、不闭合的边，把中间顶点移到经过两端点和中点的圆弧上。均匀间距按弧长等分；不勾选时保持原边长比例。三点共线时排成直线。需要继续手动调整时使用“边圆弧控制曲线”。'
SOURCES['mesh.arc_edge_loop']='Joe Wu（im3djoe.com）· arcEdgeLoop 1.0（2020）。原代码无许可声明，本工程独立实现；贝塞尔曲线与 wire 调整见“边圆弧控制曲线”。'
FORMS['mesh.curve_to_tube']=[('radius','管道半径','float',0.1,0.0001,10000.),('sections','截面段数','int',8,3,64)]
HELP['mesh.curve_to_tube']='选择曲线，或选择模型上的一段边后执行。沿曲线挤出圆形截面并转成多边形，保留历史；在生成的模型上调整 tubeRadius 和 profileAngle 可实时修改半径与截面旋转。截面圆和 NURBS 曲面被隐藏保留。'
SOURCES['mesh.curve_to_tube']='大肥羊 · 线生成poly大法。原代码无许可声明，本工程独立实现。'
FORMS['mesh.texture_thumbnail_update']=[('mode','操作','choice','toggle',[('切换','toggle'),('开启','on'),('关闭','off')])]
HELP['mesh.texture_thumbnail_update']='设置 Maya 的 renderThumbnailUpdate（材质和贴图缩略图自动刷新）。场景较大时关闭可减少卡顿。此设置不进入撤销队列。'
SOURCES['mesh.texture_thumbnail_update']='大肥羊 · 贴图自动刷新开关。'
FORMS['name.compose']=[('placement','放置方式','choice','replace',[('替换原名称','replace'),('加在原名称前','prefix'),('加在原名称后','suffix')]),('text','前段文字','text','',''),('variable','变量','choice','number',[('数字','number'),('小写字母 a–z','lower'),('大写字母 A–Z','upper'),('无','none')]),('start','开始值（字母 1=a）','int',1,0,100000),('padding','数字位数（0=自动）','int',0,0,32),('suffix','后段文字','text','',''),('single_plain','只有一个节点时不加变量','bool',False),('reorder','按新顺序排到同级最前','bool',False)]
HELP['name.compose']='按选择顺序把节点命名为“前段文字 + 变量 + 后段文字”，可替换原名称，或加在原名称前后。数字位数为 0 时按数量自动补零；字母变量在超过 25 个节点时全部使用两位字母（aa、ab…），最多 676 个。只在原名称前后加固定文字或查找替换请使用“批量重命名”。'
SOURCES['name.compose']='Brian Escribano · reName It 2.1.0（meljunky.com，Highend3d）；Erik Lehmann · EL_CompactRenamer v1.0（Copyright (c) 2019 Erik Lehmann）。本工程独立实现，复用 name.rename 的冲突检查与 UUID 改名流程。'
FORMS['name.from_reference']=[('search','查找文字','text','L_',''),('replacement','替换文字','text','R_','')]
HELP['name.from_reference']='只选择两个节点。把第一个节点名称中的查找文字替换一次后，作为第二个节点的新名称，例如 L_arm_ctl → R_arm_ctl。'
SOURCES['name.from_reference']='Brian Escribano · reName It 2.1.0 的 Swap 功能。'
FORMS['name.attribute_rename']=[('attribute','原属性名','text','',''),('new_name','新属性名','text','','')]
HELP['name.attribute_rename']='在所选节点上把一个自定义属性改名，连接和数值保持不变。所有节点都需要有该属性，且没有同名的新属性。'
SOURCES['name.attribute_rename']='Brian Escribano · reName It 2.1.0 的属性改名功能。'
FORMS['render.solo_lights']=[('mode','模式','choice','solo',[('只显示所选灯光','solo'),('显示全部灯光','show_all')])]+[('render','渲染方式','choice','none',[('不渲染，保留修改','none'),('渲染到新窗口后恢复','window'),('区域渲染后恢复','region')])]
HELP['render.solo_lights']='选择一个或多个灯光后执行：其他灯光的显示被关闭。渲染方式为“不渲染”时保留修改，可用撤销恢复；选择渲染方式时在 Maya 界面中渲染当前帧，然后恢复灯光显示。批处理模式只能用“不渲染”。引用或锁定的灯光被跳过。'
SOURCES['render.solo_lights']='测试渲染工具.mel gtautoLights 10-34。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['render.texture_switch']=[('enabled','贴图参与渲染','bool',False)]+[('render','渲染方式','choice','none',[('不渲染，保留修改','none'),('渲染到新窗口后恢复','window'),('区域渲染后恢复','region')])]
HELP['render.texture_switch']='对场景全部材质（或所选材质）有贴图输入的颜色、透明、法线等属性切换 shadingConnection 状态，用于无贴图的光照测试。关闭后再次执行并勾选“贴图参与渲染”即可恢复。注意：Maya 不把 shadingConnection 记入撤销。选择渲染方式时渲染后自动全部恢复。'
SOURCES['render.texture_switch']='测试渲染工具.mel gtsmartMaterial 37-67、gtsmartNoMaterial 69-100（区域渲染）。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['material.replace_type']=[('template','模板材质','source','','载入一个准备好的材质，再选择要替换的材质'),('delete_old','删除原材质','bool',False)]
HELP['material.replace_type']='为每个所选材质复制一份模板材质，转移 color、transparency、ambientColor、incandescence 的贴图连接或数值和 normalCamera 连接（模板没有 color 时使用 baseColor，没有 incandescence 时使用 emissionColor），然后把原材质的着色组改接到新材质，按面指定保持不变。'
SOURCES['material.replace_type']='批量替换材质类型MEL程序小工具.mel gtMaterialRemap 191-271。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['light.array']=[('shape','载体形状','choice','sphere',[('球形','sphere'),('平面','plane'),('圆柱','cylinder')]),('light_type','灯光类型','choice','directional',[('方向光','directional'),('点光','point'),('聚光灯','spot'),('环境光','ambient'),('区域光','area'),('体积光','volume')]),('size','半径或宽度','float',10.,.001,100000.),('ratio','平面长宽比','float',1.,.001,1000.),('height','圆柱高度比','float',2.,.001,1000.),('u_count','U 段数','int',6,4,40),('v_count','V 段数','int',6,4,40),('bottom','球形包含下半球','bool',True),('name','名称','text','sky','载体命名为 名称SkyLights')]
HELP['light.array']='创建 NURBS 载体，在每个不重复的控制点放一盏灯并作为载体子物体。球形和圆柱的灯光朝向载体中心。载体上的颜色、强度、阴影等属性驱动全部灯光，强度默认 3/灯光数；区域光和体积光的大小由 lightScale 控制。载体本身不参与渲染。'
SOURCES['light.array']='灯光创建工具.mel gtLightRendering 141-155、gtConnectLight 157-548、gtLightscylinder 550-656、gtLightsSphere 659-788、gtLightsplane 790-888。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['texture.bake_normal']=[('output_directory','输出目录','text','','留空使用工程 sourceimages'),('name','贴图名称','text','normalBumpTexture',''),('resolution','贴图尺寸','int',512,32,8192),('file_format','贴图格式','choice','tif',[('tif','tif'),('png','png'),('jpg','jpg'),('iff','iff'),('tga','tga'),('bmp','bmp'),('exr','exr')]),('connect','连接到低模材质','bool',True)]
HELP['texture.bake_normal']='选择两个多边形模型，面数多的作为高模。使用 Maya surfaceSampler 烘焙切线空间法线，可选通过 file 和 bump2d（切线法线模式）连接到低模材质的 normalCamera。贴图文件写入不可撤销，撤销只移除连接。材质 normalCamera 已有输入时拒绝。'
SOURCES['texture.bake_normal']='烘焙法线贴图工具.mel gtNormTextureMake 116-364（选项 1）。原工具用 convertSolidTx 烘焙相机空间法线网络并以 vectorProduct 网络接回；本工程改用 surfaceSampler 与 bump2d。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['texture.connect_normal']=[('file_path','法线贴图文件','text','','完整路径')]
HELP['texture.connect_normal']='为所选模型的材质创建 file、place2dTexture 和 bump2d（切线法线），连接到 normalCamera。材质已有法线输入时拒绝。'
SOURCES['texture.connect_normal']='烘焙法线贴图工具.mel 选项 2，366-428。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['texture.remove_normal']=[]
HELP['texture.remove_normal']='删除所选模型材质 normalCamera 上的 bump2d、aiNormalMap 或原工具的 vectorProduct 网络，以及只被该网络使用的 file、setRange、place2dTexture。'
SOURCES['texture.remove_normal']='烘焙法线贴图工具.mel 选项 3，432-479。老船 · animate8.com（MEL，声明仅供学习研究，未授权商用，无开放许可）。本工程按读取到的行为独立重写。'
FORMS['render.aov_list']=[]
HELP['render.aov_list']='列出场景中全部 aiAOV 的名称、节点和启用状态。需要 Arnold（mtoa）。'
SOURCES['render.aov_list']='AOV管理工具.py refresh_aov 172-247（无作者与许可声明）。'
FORMS['render.aov_edit']=[('action','操作','choice','enable',[('创建','create'),('启用','enable'),('停用','disable'),('删除','delete'),('选择节点','select')]),('names','AOV 名称','text','','多个名称用空格分开；留空使用所选 aiAOV 节点'),('layer_override','作为当前渲染层覆盖','bool',False)]
HELP['render.aov_edit']='创建 AOV 时填写 Arnold 内置或自定义名称，例如 diffuse_direct specular Z。启用或停用时勾选“作为当前渲染层覆盖”，工具在 Render Setup 当前层建立 <层名>_Aov_overrides_On/Off 两个集合，并把 AOV 移入对应集合；defaultRenderLayer 不支持层覆盖。旧版渲染层的 editRenderLayerAdjustment 方式不迁移。'
SOURCES['render.aov_edit']='AOV管理工具.py set_aov_state 277-291、set_overrides_aov 292-399、delete_aov 463-475、select_aov_nodes 262-275；也替代 TianCG maya_Arnold_Aov分层渲染管理的 AOV 创建功能（原件只有加密 dll）。'
FORMS['render.set_mask']=[('action','操作','choice','create',[('创建','create'),('删除','delete')])]
HELP['render.set_mask']='选择一个或多个对象集合。每个集合生成一个与集合同名的 RGB AOV：集合内模型为白色，其他为黑色（aiUtility 平面着色 + tripleShadingSwitch）。删除操作移除该集合的遮罩节点和 AOV。'
SOURCES['render.set_mask']='AOVsArnoldMasker 1.0 · Evchin Ivan 2014（ivanevchin@gmail.com），create_aov 31-113、delete_aov 116-144；无许可声明，独立重写。'
FORMS['render.id_mask']=[('action','操作','choice','assign',[('给所选物体指定 ID','assign'),('移除所选物体 ID','remove'),('创建 ID AOV','create_aov'),('清理 ID AOV','clear')]),('id_number','ID 编号','int',1,1,999),('start_id','AOV 起始 ID','int',1,1,999),('max_id','AOV 最大 ID','int',3,1,999)]
HELP['render.id_mask']='每三个 ID 合成一个 RGB 遮罩：ID1-3 写入形状属性 mtoa_constant_ID1_3 的 R、G、B 通道，依此类推。创建 ID AOV 时为每组生成 aiUserDataColor 和名为 IDa_c 的 AOV。移除只删除 mtoa_constant_ID 开头的属性。'
SOURCES['render.id_mask']='Arnold_ID.mel Create_ID 117-238、Remove_objectID 242-260、Create_Aov 286-348、Clear_node 351-368；ArnoldMasks.mel 物体遮罩 CreateMasks 48-72、SetMaskAttr 85-99、SetRed/Green/BlueColor 101-146（无作者与许可声明）。'
FORMS['render.shader_mask']=[('channel','遮罩通道','choice','red',[('红','red'),('绿','green'),('蓝','blue')])]
HELP['render.shader_mask']='选择材质后执行：在 color（或 baseColor）前插入 aiWriteColor，原贴图或颜色保持不变，并把所选通道写入 AOV <材质>_mask。已插入遮罩的材质被跳过。'
SOURCES['render.shader_mask']='ArnoldMasks.mel ArnoldRedMask/GreenMask/BlueMask 177-244（无作者与许可声明）。'
FORMS['render.shape_attributes']=[('attribute','属性名','text','primaryVisibility','例如 castsShadows aiOpaque aiSubdivType rsObjectId'),('value','数值','text','1','布尔 0/1；枚举可填名称；颜色填三个数'),('action','操作','choice','set',[('设置数值','set'),('选择等于数值的形状','select_value'),('选择最小值形状','select_min'),('选择最大值形状','select_max'),('在通道盒显示','show'),('在通道盒隐藏','hide')])]
HELP['render.shape_attributes']='对所选物体及其层级下全部可渲染形状（有 primaryVisibility 的形状）操作一个渲染属性，可用于 Maya、Arnold 和已加载的 Redshift 属性。没有此属性的形状被跳过。'
SOURCES['render.shape_attributes']='attrManager.py · VK Attribute Manager 1.5.5（vk.vkpost@gmail.com），属性表 16-169、command 484-592、convertSelectionToShapes 595-613；无许可声明，独立重写。'
FORMS['render.standin_edit']=[('mode','视口显示模式','choice',-1,[('保持不变',-1),('Bounding Box',0),('Per Object Bounding Box',1),('Polywire',2),('Wireframe',3),('Point Cloud',4),('Shaded Polywire',5),('Shaded',6)]),('draw_override','绘制覆盖','choice',-1,[('保持不变',-1),('使用全局设置',0),('使用本地设置',1),('Bounding Box',2),('禁用绘制',3),('禁用加载',4)]),('path','代理文件路径','text','','留空不修改'),('scope','范围','choice','selection',[('所选节点','selection'),('场景全部','all')])]
HELP['render.standin_edit']='修改所选物体层级下（或场景全部）aiStandIn 的视口显示模式、绘制覆盖和 .ass 路径。'
SOURCES['render.standin_edit']='AR代理修改.mel bl 183-190、ass.dso 168-176；HyperScene场景管理工具.py change_ass_display 1910-1922（无作者与许可声明）。'
FORMS['render.proxy_flags']=[('action','操作','choice','render_off',[('关闭渲染','render_off'),('打开渲染','render_on'),('显示','show'),('隐藏','hide')]),('target','对象类型','choice','both',[('gpuCache 和 aiStandIn','both'),('gpuCache','gpu'),('aiStandIn','standin')]),('scope','范围','choice','selection',[('所选节点','selection'),('场景全部','all')])]
HELP['render.proxy_flags']='按原工具预设一次设置 gpuCache 或 aiStandIn 的投射阴影、主可见性、反射折射和 Arnold 可见性；显示和隐藏只改形状 visibility。'
SOURCES['render.proxy_flags']='HyperScene场景管理工具.py set_gpucache_renderset 1982-2016、change_gpu_attr 2051-2063、set_ass_renderset 2065-2083（V1.5.6，无作者与许可声明）。'
FORMS['scene.proxy_stats']=[]
HELP['scene.proxy_stats']='只读统计 transform、gpuCache、aiStandIn（文件数、平均与最大复用）、mesh 与总面数、instancer 和显示手柄数量。'
SOURCES['scene.proxy_stats']='HyperScene场景管理工具.py analysis_of_the_scene 3653-3876，不区分其内部组件（unt）。'
FORMS['texture.analyse']=[('select_missing','选择缺失贴图节点','bool',False)]
HELP['texture.analyse']='按目录分组 file、psdFileTex 和 aiImage 节点，报告未指定、缺少目录和文件缺失的节点；UDIM、<f> 等标记按文件匹配检查。'
SOURCES['texture.analyse']='File Texture Manager 4.0.4 · Crow Yeh (YE Feng)，All Rights Reserved；FTM_FileTextureAnalyst 164-256。独立重写。'
FORMS['texture.relocate']=[('operation','操作','choice','set',[('只重设路径','set'),('复制文件','copy'),('移动文件','move')]),('target_directory','目标目录','text','',''),('source_directory','源目录','text','','留空使用节点当前路径'),('new_folder','新建子目录','text','',''),('replace_old','文件名中查找','text','',''),('replace_new','替换为','text','',''),('prefix','前缀','text','',''),('suffix','后缀','text','','加在序列号和扩展名之前'),('update_path','复制或移动后更新节点路径','bool',True),('overwrite','覆盖已有文件','bool',False),('scope','范围','choice','selection',[('所选节点','selection'),('场景全部','all')])]
HELP['texture.relocate']='对所选（或全部）贴图节点按 替换→后缀→前缀 生成新文件名，把文件复制或移动到目标目录，或只把路径改到目标目录。文件复制和移动不可撤销；撤销只恢复节点路径。'
SOURCES['texture.relocate']='File Texture Manager 4.0.4 · Crow Yeh (YE Feng)；FTM_Function 1301-1500、FTM_FCFileRegularName 354-446。原工具复制或移动后不改路径，本工程默认同时更新路径。'
FORMS['texture.substitute_root']=[('old_root','旧根目录','text','',''),('new_root','新根目录','text','',''),('scope','范围','choice','selection',[('所选节点','selection'),('场景全部','all')])]
HELP['texture.substitute_root']='把贴图路径中第一次出现的旧根目录替换为新根目录（Windows 上不区分大小写），并报告新路径缺失的文件。'
SOURCES['texture.substitute_root']='File Texture Manager 4.0.4 · Crow Yeh (YE Feng)；FTM_Substitute 972-1023。'
FORMS['texture.filter_type']=[('filter_type','过滤方式','choice',1,[('Off',0),('Mipmap',1),('Box',2),('Quadratic',3),('Quartic',4),('Gaussian',5)]),('scope','范围','choice','selection',[('所选节点','selection'),('场景全部','all')])]
HELP['texture.filter_type']='设置 file 和 psdFileTex 节点的 filterType。'
SOURCES['texture.filter_type']='File Texture Manager 4.0.4 · Crow Yeh (YE Feng)；FTM_FilterSetup 754-793。'
FORMS['scene.diagnose']=[('read_proxy_textures','读取代理文件内的贴图路径','bool',True),('use_arnold_api','可用时用 Arnold API 读取 .ass','bool',False)]
HELP['scene.diagnose']='只读检查：丢失贴图与代理文件、中文路径、代理文件内的贴图（.ass/.ass.gz 按文本读取 image 与 MayaFile 节点的 filename；Redshift .rs 按字节扫描路径字符串）、未冻结的蒙皮模型、顶层节点过多、引用带入的渲染层和显示层、按面指定材质、重名、多层命名空间、未知节点、嵌套引用、中文工程目录和用户名、多余 persp 相机、疑似临时节点。结果按原工具的权重计算毒性指数，并给出 0 到 6 星的综合评价。删除未知节点请使用 scene.remove_unknown。'
SOURCES['scene.diagnose']='劲爆羊 ZCheck_JBY.py CheckTheScene 202-616（无许可声明）。代理内贴图读取与星级评分按 checkTexture 350-466、theValueUP 344-347、评分阈值 324-338 独立实现。'
FORMS['scene.merge_namespaces']=[('import_references','先导入全部引用','bool',True)]
HELP['scene.merge_namespaces']='可选先导入全部已加载引用（最多 5 层嵌套），然后把全部命名空间合并到根命名空间。导入引用不保证能被撤销，执行前请保存文件。属于未导入引用的命名空间会被跳过。'
SOURCES['scene.merge_namespaces']='劲爆羊 ZCheck_JBY.py ClearScene.deleteNameSpace 159-161、discusRef 168-183。'
FORMS['mesh.geo_group']=[('name','总组名称','text','geo','顶层组名称')]
HELP['mesh.geo_group']='工具创建顶层模型总组（已存在时直接使用），并把场景中所有顶层模型和空组放入该组。相机、灯光和骨骼保持原位。'
SOURCES['mesh.geo_group']='绑定前模型清理工具：AdvancedSkeleton modelCleaner（MSTools/绑定/绑定前模型清理工具.mel，未附许可声明）；独立实现。'
FORMS['mesh.rebuild_clean']=[('freeze','冻结变换','bool',True)]
HELP['mesh.rebuild_clean']='用户选择模型或模型总组。工具删除历史（变形器会被烘焙）、可选冻结变换，再用相同网格数据新建形状节点，代替原工具导出 OBJ 再导入的做法。材质（含逐面材质）、双面、平滑显示设置和形状上的标量自定义属性会保留，形状名称不变。'
SOURCES['mesh.rebuild_clean']='绑定前模型清理工具：AdvancedSkeleton modelCleaner（MSTools/绑定/绑定前模型清理工具.mel，未附许可声明）；以场景内复制网格数据代替 OBJ 往返，独立实现。'
FORMS['scene.rig_cleanup']=[('image_planes','删除图像平面','bool',True),('intermediate','删除未使用的中间模型','bool',True),('place3d','三维贴图坐标移到世界层级','bool',True),('references','删除无效引用节点','bool',True)]
HELP['scene.rig_cleanup']='工具清理整个场景：删除图像平面、没有被变形器使用的中间模型和不对应任何引用文件的引用节点，并把三维贴图坐标节点移到世界层级。仍被变形器使用的中间模型会跳过并列出。'
SOURCES['scene.rig_cleanup']='绑定前模型清理工具（AdvancedSkeleton modelCleaner（MSTools/绑定/绑定前模型清理工具.mel，未附许可声明））与模型检查绑定工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['scene.delete_audio']=[]
HELP['scene.delete_audio']='工具删除场景中全部音频节点。原工具的确认对话框由 Maya 撤销代替。场景没有音频时给出提示。'
SOURCES['scene.delete_audio']='MSTools/绑定/删除场景中音频文件.mel（作者未署名，无许可声明）；独立实现。'
FORMS['name.unique']=[('scope','范围','choice','selected',[('当前选择及子层级','selected'),('整个场景','scene')])]
HELP['name.unique']='工具找出短名称重复的变换节点。层级最浅的节点保留原名，其余节点在名称末尾追加或递增数字，直到名称唯一。引用和锁定节点会跳过。'
SOURCES['name.unique']='模型检查绑定工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））、AdvancedSkeleton modelCleaner 与改名工具包 makeObjsUnique 按钮；独立实现。'
FORMS['name.shapes']=[('scope','范围','choice','selected',[('当前选择','selected'),('当前选择及子层级','hierarchy'),('整个场景','scene')])]
HELP['name.shapes']='工具把形状节点改为“变换名Shape”。一个变换有多个形状时依次命名为 Shape1、Shape2…。中间形状（变形器原始形状）不改名。'
SOURCES['name.shapes']='批量改名工具1 BRrenShap、模型检查绑定工具 gtRenameShapestoMesh（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））、AdvancedSkeleton modelCleaner；独立实现。'
FORMS['name.strip_namespace']=[('scope','范围','choice','selected',[('当前选择及子层级','selected'),('整个场景','scene')])]
HELP['name.strip_namespace']='工具把名称中带命名空间的变换节点移到根命名空间，只保留最后一段名称。引用节点无法改名，会跳过。形状名称可以随后用“按变换名称重命名形状”整理。'
SOURCES['name.strip_namespace']='模型检查绑定工具 gtRemoveNameSpaces（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））与 AdvancedSkeleton modelCleaner；独立实现。'
FORMS['mesh.center_vertices']=[('mode','方式','choice','select',[('选择中心顶点','select'),('修正到对称平面','snap')]),('axis','对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('tolerance','容差','float',.001,0.,1000.)]
HELP['mesh.center_vertices']='选择方式：工具选择世界坐标在对称平面容差范围内的顶点。修正方式：用户选择顶点时，工具把这些顶点的对称轴坐标设为 0；用户选择模型时，只修正容差范围内的顶点。'
SOURCES['mesh.center_vertices']='模型检查绑定工具 gtMeshSelectMiddleVex / gtMeshModifyMiddleVex（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现，增加轴向选项。'
FORMS['mesh.delete_half']=[('side','删除侧','choice','positive',[('正方向（角色左侧）','positive'),('负方向（角色右侧）','negative')]),('axis','对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('tolerance','容差','float',.001,0.,1000.)]
HELP['mesh.delete_half']='工具按物体空间坐标删除接触指定一侧顶点的全部面，中心线上的顶点保留。'
SOURCES['mesh.delete_half']='模型检查绑定工具 gtss_delHalf（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['mesh.mirror_combine']=[('axis','对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('merge_distance','合并距离','float',.01,0.,1000.)]
HELP['mesh.mirror_combine']='工具沿物体本地对称平面复制并镜像模型，与原模型合并，再合并接缝处距离内的顶点。结果保留原名称和父级，法线方向保持一致。缩放为负数或带子物体的模型会被拒绝。'
SOURCES['mesh.mirror_combine']='模型检查绑定工具 gtMeshMirrorCombineModel（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['mesh.mirror_shape']=[('direction','方向','choice','positive_to_negative',[('正方向到负方向（左到右）','positive_to_negative'),('负方向到正方向（右到左）','negative_to_positive')]),('axis','对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('tolerance','中心容差','float',.0001,0.,1000.)]
HELP['mesh.mirror_shape']='用户选择模型时，工具要求两侧顶点数量相同，把来源侧每个顶点的镜像位置写到目标侧最近的顶点。用户选择顶点时，只处理所选来源侧顶点；同时选择了目标侧顶点时，只在这些顶点中寻找对应点。'
SOURCES['mesh.mirror_shape']='模型检查绑定工具 gtMeshMirrorProc / gtMeshVextMirrorProc（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['controller.face_frame']=[('name','角色名称','text','name','控制框命名为 名称_faceFrame'),('size','外框半宽','float',6.,.001,10000.)]
HELP['controller.face_frame']='工具创建表情控制总框（外框和内框两条形状）和控制钮计数属性。名称已被使用时给出提示。'
SOURCES['controller.face_frame']='表情控制框工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['controller.face_slider']=[('frame','表情控制框','source','','留空使用当前选择'),('kind','类型','choice','square',[('方形','square'),('横向','horizontal'),('竖向','vertical'),('眼睛','eye')]),('control','控制钮名称','text','faceCon',''),('diagonal','方形斜向 45°','bool',False),('v_min','上下限制最小','float',-1.,-1000.,1000.),('v_max','上下限制最大','float',1.,-1000.,1000.),('h_min','左右限制最小','float',-1.,-1000.,1000.),('h_max','左右限制最大','float',1.,-1000.,1000.),('label','创建文字标签','bool',True)]
HELP['controller.face_slider']='工具在控制框中添加一个子框和限制移动范围的控制钮。方形使用上下和左右限制；横向只用左右限制；竖向只用上下限制；眼睛类型创建主控制和上下眼皮控制，范围固定为左右 ±1、上下 ±0.5。文字标签使用 Times New Roman 曲线。子框放在总框原点，用户随后移动排布。'
SOURCES['controller.face_slider']='表情控制框工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['controller.face_frame_display']=[('mode','状态','choice','finish',[('完成控制（子框与文字设为模板）','finish'),('编辑控制钮（恢复可选择）','edit')])]
HELP['controller.face_frame_display']='完成控制：总框和控制钮设为颜色 22，子框与文字标签设为模板显示，避免误选。编辑控制钮：恢复子框与文字的显示覆盖。'
SOURCES['controller.face_frame_display']='表情控制框工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['rig.secondary_controls']=[('mesh','目标模型','source','','留空时在选择中包含一个模型'),('mirror','镜像','choice','none',[('无','none'),('X 轴','X'),('Y 轴','Y'),('Z 轴','Z')]),('color','颜色','choice','red',[('红','red'),('黄','yellow'),('蓝','blue')]),('size','控制器大小','float',.5,.001,1000.)]
HELP['rig.secondary_controls']='用户放置定位器后选择定位器和模型。工具复制模型，复制模型用 blendShape 跟随原模型并隐藏原模型。每个定位器生成毛囊（按 UV 吸附原模型）、次级骨骼和球形控制器；骨骼的 parentInverseMatrix 接入 skinCluster 的 bindPreMatrix，抵消毛囊带来的二次位移。次级骨骼初始权重为 0，用户需要绘制权重。模型需要有效 UV。'
SOURCES['rig.secondary_controls']='劲爆羊 · SECtrl v1.1（MSTools/绑定/次级绑定小工具.mel，无许可声明）；独立实现。'
FORMS['joint.curve_shapes']=[('radius','圆环半径','float',1.,.001,1000.),('offset_group','创建偏移组并清零骨骼','bool',True)]
HELP['joint.curve_shapes']='用户选择根骨骼。工具给层级中每个非末端骨骼添加圆环曲线形状，使骨骼可以直接作为控制器选择。开启偏移组时，工具为每个骨骼创建对齐的 _grp 组并清零骨骼平移、旋转和骨骼方向。'
SOURCES['joint.curve_shapes']='骨骼动力学工具 soul2（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['rig.hair_chain']=[('tip_pin','创建尾端约束','bool',False)]
HELP['rig.hair_chain']='用户选择单链根骨骼。工具沿骨骼创建曲线，建立 nucleus、hairSystem 与毛囊，用输出曲线驱动样条 IK，并在末端骨骼创建控制球。控制球的 active 同时控制解算和 IK 混合，其余属性连接 hairSystem 的刚度、阻尼、质量、重力、湍流和碰撞参数。尾端约束使用 Rubber Band 毛发约束，强度由 tipPin 控制。系统放在 LOC_根骨骼_grp 中，位于根骨骼原父级下。'
SOURCES['rig.hair_chain']='骨骼动力学工具 FY_MakeJointChainDynamic（大肥羊牌贴心小工具，无许可声明）；独立实现，直接建立 nHair 节点网络。'
FORMS['rig.hair_collider']=[]
HELP['rig.hair_collider']='用户选择一个动力学控制球。工具在骨骼链中部创建 Collide Sphere 毛发约束并连接到该系统。碰撞球可以移动和缩放。'
SOURCES['rig.hair_collider']='骨骼动力学工具 ceatecollSphere（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['rig.hair_air']=[('name','风场名称','text','air_FY','')]
HELP['rig.hair_air']='工具创建 air 风场，并添加强度和三个方向分量的基础值、随机幅度和频率属性。表达式用 noise(time) 驱动风场强度与方向。'
SOURCES['rig.hair_air']='骨骼动力学工具 FY_air（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['rig.hair_connect']=[]
HELP['rig.hair_connect']='用户先选择一个或多个动力学控制球，最后加选动力场或碰撞球。工具把动力场连接到各 hairSystem，或把碰撞球接入各系统的下一个空闲约束输入。'
SOURCES['rig.hair_connect']='骨骼动力学工具 collideWithChain / FY_ConnectMayaFields（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['rig.hair_bake']=[('start','开始帧（可留空）','optional_number','','留空使用播放范围'),('end','结束帧（可留空）','optional_number','','留空使用播放范围')]
HELP['rig.hair_bake']='用户选择动力学控制球。工具按帧解算并烘焙对应骨骼链的平移和旋转。烘焙后删除动力学系统即可播放烘焙结果。'
SOURCES['rig.hair_bake']='骨骼动力学工具 bake_joint（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['rig.hair_remove']=[]
HELP['rig.hair_remove']='用户选择动力学控制球。工具把骨骼链移回原父级并显示末端骨骼，再删除 IK、输出曲线、毛囊、hairSystem 和定位器组。共享的 nucleus 和单独的碰撞球、风场保留。'
SOURCES['rig.hair_remove']='骨骼动力学工具 del_hair_syst（大肥羊牌贴心小工具，无许可声明）；独立实现。'
FORMS['controller.curve_proxy']=[('shape','曲线形状','choice','cube',[('方盒','cube'),('球形（三个圆环）','sphere')])]
HELP['controller.curve_proxy']='用户选择模型或曲面形状的控制器（例如 ADV 面部控制）。工具清零其平移和旋转，按包围盒大小在几何中心创建曲线控制器，用它驱动原控制器的平移、旋转和缩放，再隐藏原控制器并互换名称（原控制器改为“名称Old”）。再次选择曲线控制器执行时，工具删除曲线控制器并恢复原控制器。'
SOURCES['controller.curve_proxy']='老船 · ADV 表情曲线控制器绑定工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现。'
FORMS['rig.ik_control_orient']=[('mode','编辑方式','choice','joint',[('局部坐标（对齐末端骨骼）','joint'),('世界坐标','world')]),('ik_handle','IK 手柄','source','','IK 手柄不是控制器子物体时载入；只能编辑一个控制器'),('mirror','位移反向对称','bool',False)]
HELP['rig.ik_control_orient']='用户选择 IK 控制器。工具暂时移出子物体，在控制器上方插入“控制器名rotOffsetGrp”组，使控制器轴向对齐 IK 末端骨骼或世界坐标，再放回子物体并以保持偏移方式重建控制器驱动的单目标父约束和方向约束。位移反向对称时组的缩放为 -1。多目标约束（ADV IK/FK 切换）会被拒绝。'
SOURCES['rig.ik_control_orient']='老船 · ADV 手掌 IK 控制器轴向编辑工具（老船 · animate8.com（原文件声明仅供学习研究和个人创作，未附开放许可））；独立实现通用部分。'
FORMS['layout.snap_to_ground']=[('ground','地面模型','source','','载入地面模型，再选择要落地的物体'),('mode','落地基准','choice','pivot',[('枢轴点','pivot'),('包围盒底部中心','bottom')])]
HELP['layout.snap_to_ground']='从每个物体的枢轴点或包围盒底部向正下方投射射线，把物体移到地面模型的命中点。物体下方没有地面时跳过（原工具同样忽略地面以下的物体）。地面不需要 UV。'
SOURCES['layout.snap_to_ground']='Snap To Ground Tool · Ryan Nolan（原包为混淆的 Python，无许可声明）。本工程按其射线落地逻辑独立实现。'
FORMS['layout.arrange_grid']=[('columns','每行个数','int',4,1,9999),('spacing_x','横向间隔','float',0.,-999.,9999.),('spacing_y','竖向间隔','float',0.,-999.,9999.),('plane','排布平面','choice','xy',[('+X +Y','xy'),('+X +Z','xz'),('+Z +Y','zy')]),('order','排序','choice','area',[('按包围盒面积从小到大','area'),('按选择顺序','selection')])]
HELP['layout.arrange_grid']='按包围盒把所选物体逐行排开：第一列中心在世界原点，同行物体边到边保持横向间隔，行与行按最高物体保持竖向间隔，深度方向中心归零。每行个数大于物体数时按物体数处理。原工具的回到原位按钮由 Maya 撤销代替。'
SOURCES['layout.arrange_grid']='我東 · 排布工具 Arrange_tool V1.2（无许可声明）。本工程按原逻辑独立实现。'
FORMS['layout.distribute']=[('axis','分布轴','choice','x',[('X','x'),('Y','y'),('Z','z')]),('direction','方向','choice','plus',[('正方向','plus'),('负方向','minus')]),('spacing','间距','float',0.,0.,100000.)]
HELP['layout.distribute']='按选择顺序把物体沿指定世界轴首尾相接排开，第一个物体不动，相邻包围盒之间留出间距。只移动分布轴上的位置。'
SOURCES['layout.distribute']='EL Distribute v1.0 · Copyright (c) 2019 Erik Lehmann（无开放许可）。本工程按原逻辑独立实现，以第一个物体为基准计算绝对位置。'
FORMS['layout.scatter_surface']=[('ground','地面模型','source','','载入地面模型，再选择一个或多个放置物体'),('count','数量','int',20,1,100000),('seed','随机种子','int',0,0,2147483647),('offset','升降（Y 偏移）','float',0.,-100000.,100000.),('rotate_min','随机旋转最小值','float',0.,-360.,360.),('rotate_max','随机旋转最大值','float',0.,-360.,360.),('scale_min','随机缩放最小值','float',1.,.001,1000.),('scale_max','随机缩放最大值','float',1.,.001,1000.),('align_normal','对齐地面法线','bool',False),('keep_rotation','叠加原物体旋转（相对旋转）','bool',False)]
HELP['layout.scatter_surface']='在地面模型表面按面积均匀地随机取点，每点复制一个随机选中的放置物体，可加 Y 偏移、绕自身 Y 轴随机旋转、随机统一缩放，并可让物体 Y 轴对齐命中面的法线。结果放在 <地面>_scatter_grp 组中。需要在视图中点击或拖动放置时使用“视图点击放置物体”。'
SOURCES['layout.scatter_surface']='我東 · 栽树工具 Place_tool V2.1（无许可声明）。本工程按原逻辑独立实现。'
FORMS['layout.zero_axis']=[('axis','轴向','choice','x',[('X','x'),('Y','y'),('Z','z')])]
HELP['layout.zero_axis']='把所选物体（按枢轴点）或组件在指定世界轴上的坐标设为 0。'
SOURCES['layout.zero_axis']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['file.obj_export']=[('folder','导出文件夹','text','','不存在时自动创建'),('groups','导出组 Groups','bool',False),('point_groups','导出点组 Point Groups','bool',False),('materials','导出材质 Materials','bool',False),('smoothing','导出光滑组 Smoothing','bool',True),('normals','导出法线 Normals','bool',True),('overwrite','覆盖已有文件','bool',True)]
HELP['file.obj_export']='把每个所选多边形物体单独导出为 <物体名>.obj。物体短名重复时拒绝导出。需要 objExport 插件，工具会自动加载。'
SOURCES['file.obj_export']='Multi OBJ Tool v1.1 · Paul "MoP" Greveson（无许可声明）。本工程按原逻辑独立实现。'
FORMS['file.obj_import']=[('folder','OBJ 文件夹','text','',''),('pattern','文件名过滤','text','*.obj','使用 * 匹配任意文字，不区分大小写'),('multiple_objects','作为多物体导入','bool',True),('namespace','使用文件名作为名称空间','bool',False)]
HELP['file.obj_import']='导入文件夹中所有匹配的 OBJ 文件。不使用名称空间且不作为多物体导入时，以文件名作为重命名前缀。Maya 的文件导入不进入撤销队列。导入后新物体保持选中，不需要时直接删除即可。'
SOURCES['file.obj_import']='Multi OBJ Tool v1.1 · Paul "MoP" Greveson（无许可声明）。本工程按原逻辑独立实现。'
FORMS['mesh.md_cloth_retopo']=[('shaped','成型布料模型','source','','Marvelous Designer 导出的立体布料'),('flat','平面版片模型','source','','与成型布料 UV 对应、平放在 XY 平面的版片'),('cell_size','网格尺寸','float',1.,.001,10000.),('straight_angle','删除近直线边界点的角度','float',160.,90.,180.),('keep_history','保留传递历史','bool',False)]
HELP['mesh.md_cloth_retopo']='在平面版片上铺一层均匀四边形网格并按版片轮廓裁切，删除轮廓上接近直线的多余点，再从版片传递 UV，最后按 UV 从成型布料传递位置，得到布线均匀的立体布料。网格尺寸越小，面越密。两个模型需要有对应的 UV。两个字段都留空时，可以先选择成型布料，再选择平面版片。'
SOURCES['mesh.md_cloth_retopo']='劲爆羊牌快速处理MD布料模型2.0（无许可声明）。本工程按原步骤独立实现，网格同时覆盖版片宽和高。'
FORMS['curve.dynamic_rope']=[('radius','绳子半径','float',1.,.001,1000.),('u_number','截面段数 U','int',20,3,1000),('v_number','长度段数 V','int',200,1,10000),('substeps','解算子步数','int',3,1,100),('collisions','最大碰撞迭代','int',4,1,100),('friction','摩擦','float',.5,0.,1.),('stretch','拉伸阻力','float',10.,0.,500.)]
HELP['curve.dynamic_rope']='先选择碰撞模型（可选），最后选择一条曲线。工具把曲线转为 nHair 动力学曲线，两端各约束到一个小球，沿曲线挤出圆形截面并转为多边形绳子，碰撞模型设为被动碰撞体。移动小球并播放时间线即可解算。'
SOURCES['curve.dynamic_rope']='MayaDynamicRope_Tool 1.0（反编译的 Python 2 文本，作者 QQ 2384230095，无许可声明）。本工程按原步骤独立实现，用消息属性记录节点。'
FORMS['curve.dynamic_rope_reset']=[]
HELP['curve.dynamic_rope_reset']='停止播放，回到开始帧，并把两端小球移回创建时的位置。请选择绳子组或其中的小球。'
SOURCES['curve.dynamic_rope_reset']='MayaDynamicRope_Tool 1.0 · Initial Dynamic。'
FORMS['curve.dynamic_rope_finish']=[]
HELP['curve.dynamic_rope_finish']='保留当前帧的绳子形状：曲线、截面圆、挤出曲面和多边形绳子放入 <曲线>_Rope 组，删除动力学节点、两端小球和原曲线。'
SOURCES['curve.dynamic_rope_finish']='MayaDynamicRope_Tool 1.0 · Finish。'
FORMS['curve.dynamic_rope_remove']=[]
HELP['curve.dynamic_rope_remove']='删除整个绳子设置并重新显示原曲线。'
SOURCES['curve.dynamic_rope_remove']='MayaDynamicRope_Tool 1.0 · Delete Dynamic。'
FORMS['mesh.cut_plane']=[('divisions','平面段数','int',25,1,1000),('axis','平面法线轴','choice','y',[('X','x'),('Y','y'),('Z','z')])]
HELP['mesh.cut_plane']='在所选模型的枢轴点创建边长为最大包围盒边 1.5 倍的细分平面。可以先雕刻平面形成裂缝形状，再用“布尔切分”切开模型。'
SOURCES['mesh.cut_plane']='实体多边形剪切工具 · 老船@动画吧 animate8.com（声明仅供学习研究）。本工程按原逻辑独立实现。'
FORMS['mesh.boolean_split']=[('keep_cutters','保留切割物体','bool',False),('soft_angle','软硬边角度','float',40.,0.,180.)]
HELP['mesh.boolean_split']='先选择主体模型，再选择切割模型或切割平面。工具生成切割物体之外（_outside）和之内（_inside）两部分，并删除原主体。切割平面会先沿法线方向加厚成实体，所以平面法线一侧为 _inside。'
SOURCES['mesh.boolean_split']='实体多边形剪切工具（老船@动画吧）与 KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.boolean']=[('operation','运算方式','choice','difference',[('差集','difference'),('并集','union'),('交集','intersection')]),('soft_angle','软硬边角度','float',45.,0.,180.),('live','保留历史（切割物体显示为包围盒）','bool',False)]
HELP['mesh.boolean']='先选择主体模型，再选择一个或多个切割模型。默认删除历史；保留历史时，切割物体以包围盒显示并放入 <结果>_cutters 组，移动它们可以实时修改结果，完成后用“烘焙布尔结果”。'
SOURCES['mesh.boolean']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.boolean_bake']=[]
HELP['mesh.boolean_bake']='删除所选布尔结果的历史，并删除参与运算的切割物体和空组。'
SOURCES['mesh.boolean_bake']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.bake_pivot']=[]
HELP['mesh.bake_pivot']='删除历史，把枢轴放到包围盒中心，并让位移等于该中心、旋转保持当前世界旋转，模型形状不变。'
SOURCES['mesh.bake_pivot']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.flip_mirror']=[('mode','方式','choice','flip_world',[('世界轴原地翻转','flip_world'),('局部轴原地翻转','flip_local'),('镜像复制','mirror_copy'),('镜像实例','mirror_instance')]),('axis','轴向','choice','x',[('X','x'),('Y','y'),('Z','z')]),('pivot','镜像中心','choice','center',[('所选物体包围盒中心','center'),('世界原点','world')])]
HELP['mesh.flip_mirror']='原地翻转会冻结变换并保持法线方向正确。镜像复制会复制模型并冻结旋转和缩放；镜像实例保留实例关系。镜像中心只用于镜像方式。'
SOURCES['mesh.flip_mirror']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.select_edges']=[('mode','边类型','choice','hard',[('硬边','hard'),('软边','soft'),('相邻面夹角不大于指定角度','flat')]),('max_angle','最大角度','float',0.,0.,180.)]
HELP['mesh.select_edges']='在所选面、边范围内（或整个所选模型上）选择硬边、软边，或相邻面夹角不大于指定角度的边（可用于选出可溶解的边）。'
SOURCES['mesh.select_edges']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.normal_state']=[('operation','操作','choice','lock',[('锁定法线','lock'),('解锁法线','unlock'),('软边','soft'),('硬边','hard'),('按角度设置软硬边','angle'),('设为面法线','to_face'),('按所选面平均','face_average'),('按距离平均','average'),('球形发散','spherical')]),('angle','软硬边角度','float',30.,0.,180.),('distance','平均距离','float',.1,.0001,100000.)]
HELP['mesh.normal_state']='对所选模型或顶点、边、面执行法线操作。按所选面平均时，每个顶点只使用相连的所选面。球形发散让法线从模型中心指向顶点。'
SOURCES['mesh.normal_state']='NormalEditTool · Bread（QQ 21788985，无许可声明）。本工程按原功能独立实现，全部写入都可撤销。'
FORMS['mesh.normal_direction']=[('mode','方式','choice','set',[('设为指定轴向','set'),('分量增加','add'),('分量乘以','multiply'),('朝向目标','toward'),('背离目标','away')]),('axis','轴向','choice','y',[('+X','x'),('-X','-x'),('+Y','y'),('-Y','-y'),('+Z','z'),('-Z','-z')]),('amount','增加量或倍数','float',.1,-1000.,1000.),('target','目标物体','source','','朝向与背离方式使用'),('strength','强度（0–1）','float',.5,0.,1.)]
HELP['mesh.normal_direction']='在物体空间中调整所选顶点的法线。分量增加前会先锁定法线；分量增加与乘以只使用轴向的字母部分。朝向或背离目标时，强度 1 表示完全指向或背离目标。'
SOURCES['mesh.normal_direction']='NormalEditTool · Bread（无许可声明）。原工具的定位器固定命名为 Create，这里改为任意目标物体。'
FORMS['mesh.normal_copy']=[]
HELP['mesh.normal_copy']='记录所选顶点的平均法线（物体空间）。'
SOURCES['mesh.normal_copy']='NormalEditTool · Bread · copyNormal。'
FORMS['mesh.normal_paste']=[]
HELP['mesh.normal_paste']='把记录的法线写入所选顶点。'
SOURCES['mesh.normal_paste']='NormalEditTool · Bread · pasteNormal。'
FORMS['mesh.transfer_attributes']=[('source','来源模型','source','','载入来源模型，再选择目标模型'),('attribute','传递内容','choice','normals',[('法线','normals'),('顶点位置','positions'),('UV','uvs')]),('sample_space','采样空间','choice','world',[('世界','world'),('局部','local'),('UV','uv'),('组件','component')]),('keep_history','保留传递历史','bool',False)]
HELP['mesh.transfer_attributes']='从来源模型向所选模型传递法线、顶点位置或 UV。不保留历史时会删除目标模型的全部构建历史，带蒙皮的模型请勾选保留历史。'
SOURCES['mesh.transfer_attributes']='NormalEditTool · Bread · ModelTransmit / VertexTransfer。'
FORMS['curve.from_tubes']=[('threshold','CV 阈值','float',.01,0.,1000.),('reverse','反转曲线','bool',False),('wire','同时创建线变形','bool',False),('dropoff','线变形衰减距离','float',50.,.001,100000.)]
HELP['curve.from_tubes']='为所选模型（或组内模型）中每个管状部分创建中心曲线，曲线枢轴在起点。支持两端开口的管子、极点封口（如胶囊）、四边面封口（封口边角为三价点，如细分的长方体）和圆环；圆环沿较短的环线切开，曲线首尾重合。无法识别的部分会在结果中列出。需要骨骼时，对生成的曲线使用“曲线生成骨骼”。'
SOURCES['curve.from_tubes']='Curves from tubes v1.0 · Anton Jukov（无许可声明）。本工程按其环到环行走、三价点封口切除与圆环切开算法独立实现。'
FORMS['curve.pivot_to_start']=[]
HELP['curve.pivot_to_start']='把所选曲线的旋转和缩放枢轴移到第一个 CV。'
SOURCES['curve.pivot_to_start']='大肥羊牌贴心小工具（无许可声明）。本工程独立实现。'
FORMS['curve.from_edge_loops']=[]
HELP['curve.from_edge_loops']='选择模型上的一条边。工具沿该边的环形边方向，为每一条循环边创建一条三次曲线（例如从毛发模型提取发丝曲线）。'
SOURCES['curve.from_edge_loops']='大肥羊牌贴心小工具 · 提取毛发曲线大法（无许可声明）。本工程独立实现。'
FORMS['curve.mesh_intersection']=[]
HELP['curve.mesh_intersection']='选择两个或多个相交的多边形模型，工具用 Paint Effects 卡通线的相交线生成曲线，放入 all_curve_<模型> 组，并删除卡通线节点。'
SOURCES['curve.mesh_intersection']='大肥羊牌贴心小工具（无许可声明）。本工程独立实现。'
FORMS['camera.clone_bake']=[('start','开始帧（可留空）','optional_number','','留空使用播放范围'),('end','结束帧（可留空）','optional_number','','留空使用播放范围')]
HELP['camera.clone_bake']='为所选摄像机（立体摄像机组会包含左右摄像机）在世界根层级创建 copy_<名称>，逐帧烘焙世界位移、旋转和焦距、胶片背、镜头挤压比、快门角度，烘焙后不再依赖原摄像机。'
SOURCES['camera.clone_bake']='大肥羊牌贴心小工具 · 克隆摄像机大法（无许可声明）。本工程独立实现。'
FORMS['mesh.warp_textures']=[('folder','输出文件夹','text','','留空使用工程 images 文件夹'),('base_uv','基础 UV（贴图当前使用）','text','map1',''),('work_uv','工作 UV（目标）','text','uv2',''),('file_format','输出格式','choice','png',[('PNG','png'),('TIFF','tif'),('JPEG','jpg'),('TGA','tga'),('IFF','iff'),('EXR','exr')]),('x_resolution','宽度','int',2048,1,16384),('y_resolution','高度','int',2048,1,16384),('tiled','平铺','bool',True),('overwrite','覆盖已有文件','bool',True),('alpha','输出 Alpha','bool',True)]
HELP['mesh.warp_textures']='用 Maya 的 polyWarpImage 把所选模型材质上的每张 file 贴图从基础 UV 重新排布到工作 UV，输出 <模型>_<file节点>_warp.<格式>。该操作只写文件，不改场景。'
SOURCES['mesh.warp_textures']='mayaWarpImg 0.0.4 · MineClever（无许可声明）。本工程独立实现，接受任意材质类型。'
FORMS['mesh.uv_sets']=[('operation','操作','choice','set_current',[('设为当前 UV 集','set_current'),('复制到目标 UV 集','copy')]),('uv_set','UV 集','text','map1',''),('target_set','目标 UV 集','text','','复制时使用；不存在时创建')]
HELP['mesh.uv_sets']='把所选模型的当前 UV 集统一设为指定 UV 集，或把一套 UV 复制到另一套。'
SOURCES['mesh.uv_sets']='mayaWarpImg 0.0.4 · MineClever · UV 预处理。'
FORMS['playblast.capture']=[('camera','摄像机','source','','留空使用所选摄像机或当前视图摄像机'),('width','宽度','int',1920,16,8192),('height','高度','int',1080,16,8192),('start','开始帧（留空用时间滑条）','optional_number','',''),('end','结束帧（留空用时间滑条）','optional_number','',''),('output_dir','输出目录','text','','留空使用工程 movies 目录'),('file_name','文件名','text','','留空使用场景名'),('format','输出格式','choice','image',[('图片序列','image'),('AVI','avi'),('QuickTime（需系统支持）','qt')]),('compression','图片格式','choice','png',[('PNG','png'),('JPG','jpg'),('TIF','tif'),('IFF','iff')]),('quality','质量','int',100,1,100),('show_hud','显示 HUD 信息','bool',True),('company','公司名','text','',''),('project','项目名','text','',''),('author','制作人','text','',''),('clean_view','拍屏时隐藏辅助显示','bool',True),('apply_resolution','写入渲染分辨率','bool',True),('overwrite','覆盖同名文件','bool',False),('open_viewer','完成后打开播放器','bool',False),('dry_run','只检查参数','bool',False)]
HELP['playblast.capture']='用指定摄像机、分辨率和帧范围拍屏。图片序列写入“输出目录/文件名/文件名.####.png”，视频写入“输出目录/文件名.avi”。HUD 显示公司、项目、制作人、镜头名、帧范围、FPS、日期、摄像机、焦距和当前帧，拍屏结束后移除并恢复原 HUD 与视图显示。写入渲染分辨率可用一次撤销恢复。后台 mayapy 中只能离屏输出默认视图，不切换摄像机。遮幅请先用“拍屏遮幅”创建。'
SOURCES['playblast.capture']='劲爆羊 · CrazySheep Pre-viz Tool v1.60（外部版，MEL，无许可声明）。HUD 内容、分辨率预设与视图清理按原逻辑重写；原窗口内嵌视图、质量预设和 QuickTime 压缩菜单不迁移。'
FORMS['playblast.shot_mask']=[('camera','摄像机','source','','留空使用所选摄像机或当前视图摄像机'),('top_left','左上文字','text','{scene}','可用 {scene} {camera} {date} {user} {focal}'),('top_center','顶部居中文字','text','',''),('top_right','右上文字','text','{camera}',''),('bottom_left','左下文字','text','{user}',''),('bottom_center','底部居中文字','text','{date}',''),('bottom_right','右下文字','text','',''),('counter','显示帧号','bool',True),('counter_slot','帧号位置','choice','bottom_right',[('左上','top_left'),('顶部居中','top_center'),('右上','top_right'),('左下','bottom_left'),('底部居中','bottom_center'),('右下','bottom_right')]),('counter_padding','帧号位数','int',4,1,6),('border_thickness','遮幅厚度（画面高度比例）','float',.05,.001,.49),('top_border','上遮幅','bool',True),('bottom_border','下遮幅','bool',True),('border_opacity','遮幅不透明度','float',1.,0.,1.),('font','字体','text','Microsoft YaHei','中文需使用中文字体'),('text_scale','文字缩放','float',1.,.1,2.)]
HELP['playblast.shot_mask']='在摄像机近裁剪面前方生成多边形遮幅、六个位置的文字和帧号，并父约束到摄像机。文字在创建时替换模板变量；帧号由表达式随时间切换数字显隐。同一摄像机再次执行会替换旧遮幅。遮幅为几何体，拍屏、渲染和后台模式都能看到；修改渲染分辨率或焦距后请重新执行。'
SOURCES['playblast.shot_mask']='Chris Zurbrigg · shot_mask.py v1.02（2014）与 zshotmask 插件（2018），均声明 All rights reserved，无开放许可。本工程按摄像机视锥独立实现，不复制代码、不加载插件。'
FORMS['playblast.shot_mask_remove']=[('camera','摄像机','source','','留空使用所选摄像机或当前视图摄像机')]
HELP['playblast.shot_mask_remove']='删除该摄像机的遮幅、遮幅材质和帧号表达式。'
SOURCES['playblast.shot_mask_remove']='Chris Zurbrigg · shot_mask / zshotmask 的 delete 功能（独立实现）。'
FORMS['particle.explosion']=[('name','名称','text','explosion',''),('scale','整体缩放','float',1.,.001,1000.),('debris','碎块粒子','bool',True),('collide','所选物体作为碰撞体','bool',True),('shatter','碎裂碎块（solidShatter）','bool',True),('shards','碎块数量','int',5,2,50),('rigid','碎块旧版刚体','bool',True),('fire','Fire 燃烧特效','bool',True),('debris_smoke','碎块烟尾','bool',True),('seed','随机种子','int',1,0,99999)]
HELP['particle.explosion']='创建火花、火焰拖尾、火球核心、烟雾和可选碎块五层粒子，带关键帧发射率、重力、扰乱、阻力、空气场、ageNormalized 颜色/透明/自发光/辉光 ramp 和 particleCloud 材质，全部放在“名称_ctrl”定位器下。执行前选择的多边形或 NURBS 曲面作为碰撞物体；有碰撞体时碎块粒子用 event 每粒子属性判断碰撞，碰撞后停止旋转。碎裂调用 Maya 自带 solidShatter 把方块切成碎块，其中一块作为碎块粒子的替换物体；刚体为碎块加旧版主动刚体和随机冲量；Fire 在碎块和替换物体上创建 Maya 旧版火焰特效（第 20 帧开始）；碎块烟尾从每个碎块粒子发射烟雾，发射率逐粒子衰减。粒子从第 0 帧开始，碎裂和 Fire 较慢。'
SOURCES['particle.explosion']='老船 · Animate8 粒子爆炸工具（MEL）。按原数值重写；碎裂和 Fire 调用 Maya 2025 自带的 solidShatter.mel 与 fireEffect.mel，刚体用旧版 rigidBody；不可撤销的 event 命令改用 event 每粒子属性。'
FORMS['particle.lights']=[('count','灯光数量','int',100,1,5000),('red_min','红色最小','float',.1,0.,10.),('red_max','红色最大','float',1.,0.,10.),('green_min','绿色最小','float',.1,0.,10.),('green_max','绿色最大','float',1.,0.,10.),('blue_min','蓝色最小','float',.1,0.,10.),('blue_max','蓝色最大','float',1.,0.,10.),('intensity_min','亮度最小','float',.5,0.,100.),('intensity_max','亮度最大','float',1.5,0.,100.),('intensity_scale','亮度缩放','float',1.,0.,100.),('hold','粒子消失后保留灯光','bool',False),('start','开始帧（留空用时间滑条）','optional_number','',''),('end','结束帧（留空用时间滑条）','optional_number','',''),('seed','随机种子','int',1,0,99999)]
HELP['particle.lights']='选择一个粒子物体。按帧解算指定范围，为前 N 个粒子各创建一盏随机颜色和亮度的点光源，并烘焙位移和显隐关键帧。开始帧应不晚于粒子起始帧。'
SOURCES['particle.lights']='老船 · Animate8 粒子灯光工具（MEL）。原工具用运行时表达式驱动灯光再单独烘焙，本工程一次解算并直接烘焙。'
FORMS['particle.trail_curves']=[('start','开始帧（留空用时间滑条）','optional_number','',''),('end','结束帧（留空用时间滑条）','optional_number','',''),('degree','曲线阶数','choice',3,[('三阶',3),('一阶',1)]),('step','采样间隔帧','int',1,1,100)]
HELP['particle.trail_curves']='选择一个粒子物体。逐帧解算，为每个粒子 ID 生成一条经过其位置的曲线。'
SOURCES['particle.trail_curves']='老船 · Animate8 粒子轨迹生成曲线动画工具（MEL）。原工具临时改写粒子表达式在播放时追加曲线点；本工程直接读取粒子位置，不需要复制表达式。'
FORMS['particle.tornado']=[('name','名称','text','tornado',''),('controls','控制器数量','int',5,4,50),('rate','发射率','float',500.,0.,100000.),('root_radius','底部半径','float',.4,.1,1000.),('top_grow','顶部扩张','float',2.5,.1,1000.),('spiral','螺旋数','float',.75,.1,100.),('seed','随机种子','int',1,0,99999)]
HELP['particle.tornado']='生成带簇控制器的随机引导曲线和多点粒子，粒子沿曲线随年龄上升并按半径螺旋展开。发射率、底部半径、顶部扩张和螺旋数在“名称_ctrl”上可动画。'
SOURCES['particle.tornado']='老船 · Animate8 粒子龙卷风工具（MEL），按原表达式公式重写。'
FORMS['particle.speed_emission']=[('rate','发射数量系数','int',500,0,1000000),('speed','速度系数','float',1.,0.,1000.),('random_speed','随机速度系数','float',1.,0.,1000.),('normal_speed','法线速度系数','float',1.,0.,1000.),('threshold','移动阈值','float',0.,0.,1000.),('create_missing','没有发射器时新建','bool',True)]
HELP['particle.speed_emission']='选择带动画的物体。物体每帧移动距离乘以系数驱动其点发射器的发射率和速度，低于阈值时不发射。系数属性 gtRate 等加在粒子物体上，可动画。'
SOURCES['particle.speed_emission']='老船 · Animate8 物体发射粒子工具（MEL）。距离改用世界矩阵计算，原工具使用本地 translate。'
FORMS['particle.texture_relief']=[('plane','目标平面','source','',''),('instance','替换物体','source','',''),('texture','纹理节点或贴图路径','text','',''),('rows','行数','int',30,2,200),('columns','列数','int',30,2,200),('height','高度倍率','float',1.,0.,1000.),('cut','黑色处隐藏','bool',False),('sequence','贴图为序列帧','bool',False),('mode','模式','choice','live',[('实时物体（控制器 multiH / cut）','live'),('粒子替换','particles'),('实时物体 + 粒子替换','both'),('烘焙关键帧','bake')]),('start','烘焙开始帧（留空用时间滑条）','optional_number','',''),('end','烘焙结束帧（留空用时间滑条）','optional_number','','')]
HELP['particle.texture_relief']='在平面 UV 网格上实例替换物体，按纹理亮度设置 Y 缩放（亮度×倍率+0.1），开启“黑色处隐藏”时亮度为 0 的位置隐藏。实时模式在“平面名_reliefCon”控制器上提供 multiH（高度倍率）、cut（黑色处隐藏）、showObj / showInstance / showParticle 显示开关，由表达式实时取色，适合序列贴图；粒子替换模式用目标约束在平面上的粒子和 instancer 显示。控制器和结果跟随平面移动。烘焙模式在帧范围多于一帧时写关键帧。'
SOURCES['particle.texture_relief']='老船 · Animate8 粒子替换浮雕工具（MEL）。控制属性 multiH / cut / showObj / showInstance / showParticle 与粒子替换模式按原逻辑重写；原逐物体表达式合并为一个表达式，控制器改为约束跟随平面而不改变平面层级。'
FORMS['particle.bake_instances']=[('mode','烘焙方式','choice','timeline',[('时间滑条','timeline'),('当前帧','current'),('指定范围','range')]),('start','开始帧（留空用时间滑条）','optional_number','',''),('end','结束帧（留空用时间滑条）','optional_number','','')]
HELP['particle.bake_instances']='选择粒子物体或粒子替换节点。逐帧读取 instancer 的实例矩阵，为每个粒子 ID 复制一个物体并烘焙位移、旋转、缩放和显隐。'
SOURCES['particle.bake_instances']='老船 · Animate8 粒子替换烘焙工具（MEL）。改用 instancer 的实际实例矩阵，覆盖所有旋转与瞄准映射；按粒子 ID 对应物体。'
FORMS['animation.path_growth']=[('name','名称','text','grow',''),('path_object','路径动画物体','source','',''),('profile','截面曲线','source','',''),('start','开始中心帧','int',10,-100000,100000),('end','结束中心帧','int',120,-100000,100000),('start_range','开始随机范围','int',10,0,100000),('end_range','结束随机范围','int',10,0,100000),('scale_min','缩放最小','float',1.,.001,1000.),('scale_max','缩放最大','float',1.,.001,1000.),('tail','拖尾帧数','float',48.,1.,100000.),('seed','随机种子','int',1,0,99999),('live_timing','实时生长时间（grow_* 属性可改、可重新随机）','bool',True),('flutter','飘动（旧版软体 + 弹簧 + 扰乱场）','bool',False),('magnitude_min','扰乱场强度最小','float',3.,0.,100.),('magnitude_max','扰乱场强度最大','float',5.,0.,200.),('phase_min','扰乱场相位速度最小','float',.5,0.,200.),('phase_max','扰乱场相位速度最大','float',1.,0.,200.),('frequency_min','扰乱场频率最小','float',.5,0.,10.),('frequency_max','扰乱场频率最大','float',1.5,0.,20.)]
HELP['animation.path_growth']='选择路径曲线。每条曲线重建后，复制的动画物体沿路径运动，截面沿曲线挤出并随物体生长，拖尾帧数由“名称_grp.tailLength”控制。实时生长时间在“名称_grp”上提供 grow_startCenter / grow_startRange / grow_endCenter / grow_endRange / grow_seed，修改后立即重新计算每条曲线的开始和结束帧，改 grow_seed 即重新随机。飘动把路径曲线转为旧版软体：生长物体经过的点被释放（part_goalPP、part_releaseDistance），再由扰乱场和弹簧带动飘动；field_* 属性控制扰乱场随机范围。会修改并移动所选曲线。'
SOURCES['animation.path_growth']='老船 · Animate8 路径生长动力学动画工具（MEL）。grow_edit 原在第 1 帧用表达式改关键帧，改为表达式直接计算生长时间；飘动按原逻辑使用旧版软体、目标、扰乱场和弹簧。'
FORMS['animation.pixel_boxes']=[('size','像素尺寸','float',.2,.001,1000.),('solid','实心填充','bool',False),('attach','用毛囊附着模型','bool',True)]
HELP['animation.pixel_boxes']='选择多边形物体。在包围盒网格上判断内外，生成表层或实心方块；附着时每个方块挂在最近 UV 的毛囊下，随模型变形。方块的 pixelNormalColor 属性记录法线绝对值。'
SOURCES['animation.pixel_boxes']='老船 · Animate8 像素方盒子动画工具（MEL）。nearestPointOnMesh 插件改用 OpenMaya 最近点查询。'
FORMS['animation.pfx_tubes']=[('flow_speed','生长速度','float',15.,.001,10000.),('brush_width','笔刷宽度','float',1.,.001,1000.)]
HELP['animation.pfx_tubes']='选择曲线，为每条曲线连接一个开启 timeClip 的 Paint Effects 笔刷，笔触沿曲线生长；笔触放在 PFX_Tubes 组下。'
SOURCES['animation.pfx_tubes']='Dariusz Lacheta（Destroyer）· PFX v1.2.2（MEL，无许可声明），按笔刷预设独立重写。'
FORMS['animation.pfx_timing']=[('operation','操作','choice','start_current',[('从当前帧开始','start_current'),('整组对齐到当前帧','offset_to_current'),('改生长速度并保持进度','flow_speed'),('反转开始顺序','reverse_order'),('设置笔刷宽度','width'),('随机宽度','random_width'),('随机开始时间','random_start'),('随机偏移开始时间','random_offset'),('随机生长速度','random_flow'),('印章密度','stamp_density'),('管道截面数','tube_sections'),('笔触采样密度','sample_density'),('开启屏幕空间宽度','screen_width_on'),('关闭屏幕空间宽度','screen_width_off'),('反转曲线方向','reverse_curves')]),('value','数值','float',1.,0.,100000.),('minimum','最小值','float',0.,-100000.,100000.),('maximum','最大值','float',1.,-100000.,100000.),('keyed','设置宽度时打关键帧','bool',False),('seed','随机种子','int',1,0,99999)]
HELP['animation.pfx_timing']='选择笔触（或其上层组）批量修改笔刷的开始时间（秒）、生长速度、宽度和密度。随机操作使用最小值和最大值；屏幕空间宽度使用最小值和最大值作为像素宽度。反转曲线方向时选择曲线。'
SOURCES['animation.pfx_timing']='Dariusz Lacheta（Destroyer）· PFX v1.2.2（MEL，无许可声明）的时间与笔刷控制，独立重写。'
FORMS['camera.crane_rig']=[('name','名称','text','crane',''),('height','立柱高度','float',5.,0.,100000.),('arm_length','摇臂长度','float',10.,.001,100000.),('focal_length','焦距','float',35.,2.5,3500.),('track','弯曲轨道','bool',True),('track_length','轨道长度','float',20.,.001,100000.),('track_arc','轨道弯曲角度（180 为整圆）','float',0.,-180.,180.),('joints','关节臂显示','bool',True)]
HELP['camera.crane_rig']='创建摇臂摄像机：主控制器（焦距、裁剪面、抖动幅度与速度、高级控制开关）→ 平移 → 升降 → 摇臂水平/俯仰/滚转 → 臂上推拉 → 机头，摄像机瞄准独立目标控制器，抖动由噪声表达式驱动。弯曲轨道：主控制器 trackPosition 沿轨道移动整个摇臂，trackLength 为轨道长度，trackArc 为弯曲角度（180 时轨道闭合成圆）。关节臂显示：三节骨骼跟随立柱、摇臂和机头；jointDisplay 切换普通/模板/参考显示。'
SOURCES['camera.crane_rig']='神级真实摄像机：入口导入包内 resource/scripts/camRig.ma（Maya 2018，无作者与许可）。本工程按该资产的控制链、弯曲轨道（bend + pointOnSurfaceInfo）和关节臂独立重建，不导入原文件。'
FORMS['mesh.bool_sets']=[('action','操作','choice','save',[('保存 · 为所选模型的全部面建立 BoolSet_ 选择集','save'),('转为包含的边','edges'),('转为内部硬边','inner_hard'),('转为边界边（切口轮廓）','perimeter'),('转为完全包含的面','faces'),('删除全部布尔选择集','delete')])]
HELP['mesh.bool_sets']='布尔运算前选择主体和切割模型执行“保存”，每个模型的全部面记入一个 BoolSet_<模型名> 选择集。布尔运算后，面的选择集成员关系保留在结果模型上；执行转换操作即可选出来自某个模型的边、内部硬边、切口轮廓或面。删除操作清除全部布尔选择集。原工具会把所选物体改名为 polyObjSel#，这里不改名。'
SOURCES['mesh.bool_sets']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.edge_constraint']=[('mode','约束','choice','hard',[('只保留硬边','hard'),('只保留相邻面夹角不大于指定角度的边','flat'),('关闭约束','off')]),('max_angle','最大角度','float',0.,0.,180.)]
HELP['mesh.edge_constraint']='开启后 Maya 的多边形选择约束持续生效：之后在视图中框选边，只会选中硬边，或相邻面夹角在 0 到指定角度之间的边（用于找可溶解的边）。用完后选择“关闭约束”。这是 Maya 的工具状态，不属于场景修改，没有撤销记录。'
SOURCES['mesh.edge_constraint']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.edge_display']=[('mode','显示方式','choice','soft_hard',[('硬边实线、软边虚线','soft_hard'),('标准（全部实线）','standard')]),('scope','范围','choice','selected',[('所选模型','selected'),('场景中全部模型','all')])]
HELP['mesh.edge_display']='设置模型的边显示方式：硬边实线、软边虚线，或全部边按标准显示。同时把该方式设为新建模型的默认值（Maya 首选项，不能撤销）；模型本身的设置可以撤销。引用模型在“全部模型”范围中跳过。'
SOURCES['mesh.edge_display']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.group_named']=[('name','组名','text','group1','字母、数字、下划线'),('center_pivot','枢轴居中','bool',True)]
HELP['mesh.group_named']='把所选物体放入一个新组并命名，组的枢轴放在所选物体中心。所选物体有同一父级时新组放在该父级下，否则放在世界下。名字已存在时 Maya 自动加数字后缀。'
SOURCES['mesh.group_named']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['mesh.instance_to_object']=[('freeze','同时冻结旋转和缩放（原工具行为）','bool',False)]
HELP['mesh.instance_to_object']='为每个所选实例模型复制一份独立的形状节点，断开与其他实例的共享；材质与变换保持不变。可同时冻结旋转和缩放（保持法线方向），用于镜像实例之后。不是实例的模型会跳过。'
SOURCES['mesh.instance_to_object']='KTools v1.00 · Klaudio Ladavac（作者声明不得分享或修改，无开放许可）。本工程只按功能独立实现，未复制代码。'
FORMS['layout.place_brush']=[('ground','地面模型','source','','载入地面模型，多个用逗号分开；再选择放置物体'),('count','软选择开启时每次放置数量','int',5,1,1000),('offset','升降（Y 偏移）','float',0.,-100000.,100000.),('rotate_min','随机旋转最小值','float',0.,-360.,360.),('rotate_max','随机旋转最大值','float',0.,-360.,360.),('scale_min','随机缩放最小值','float',1.,.001,1000.),('scale_max','随机缩放最大值','float',1.,.001,1000.),('align_normal','对齐地面法线','bool',False),('keep_rotation','叠加原物体旋转（相对旋转）','bool',False)]
HELP['layout.place_brush']='先选择一个或多个放置物体，再执行。之后在视图中点击或拖动：鼠标下方命中地面的位置会放置一个随机选中的放置物体副本，可加 Y 偏移、绕自身 Y 轴随机旋转、随机统一缩放，并可让 Y 轴对齐命中面的法线。Maya 软选择开启时，每次在 3 倍软选择半径（屏幕像素）内随机放置指定数量。每次按下到松开鼠标为一步撤销。结果放在 placeBrush_grp 组中。按 Q 退出。只能在 Maya 图形界面中使用。'
SOURCES['layout.place_brush']='我東 · 栽树工具 Place_tool V2.1（无许可声明）。本工程按原逻辑独立实现。'
FORMS['mesh.arc_edge_wire']=[('control_points','控制点数','int',3,2,5),('dropoff','衰减距离（DropOff）','float',1.,.01,10000.),('arc','先排列为圆弧','bool',True),('even','均匀间距','bool',True)]
HELP['mesh.arc_edge_wire']='在一个模型上选择一段连续、不闭合的边后执行。可先把边排成圆弧，再沿边生成贝塞尔控制曲线，并用线变形器驱动模型；执行后中间锚点已选中，移动它们即可调整边的形状。衰减距离决定周围顶点受影响的范围，之后可在 <模型>_arcWire 节点的 dropoffDistance[0] 上修改。调整完成后执行“完成圆弧控制曲线”。'
SOURCES['mesh.arc_edge_wire']='Joe Wu（im3djoe.com）· arcEdgeLoop 1.0（2020）。原代码无许可声明，本工程独立实现。'
FORMS['mesh.arc_edge_wire_finish']=[]
HELP['mesh.arc_edge_wire_finish']='选择圆弧控制曲线或被控制的模型后执行（不选择时处理场景中全部圆弧控制曲线）：删除模型的构建历史以固定当前形状，并删除控制曲线。与原工具相同，模型上的全部构建历史都会被删除。'
SOURCES['mesh.arc_edge_wire_finish']='Joe Wu（im3djoe.com）· arcEdgeLoop 1.0（2020）。原代码无许可声明，本工程独立实现。'
FORMS['model.braid']=[('curve','路径曲线','source','','可留空，使用所选曲线（可多选）'),('loops','循环数','float',10.,.01,100000.),('samples','每圈采样数','int',16,4,256),('radius_a','起点半径（半径 A）','float',1.,.001,100000.),('radius_b','终点半径（半径 B）','float',1.,.001,100000.),('offset','相位偏移（度）','float',0.,-360.,360.),('random_amount','随机（0–1）','float',0.,0.,.99),('reverse','反转路径方向','bool',False),('tube_radius','模型管半径（0 = 只建曲线）','float',0.,0.,100000.),('tube_sides','模型管边数','int',8,3,64),('seed','随机种子','int',0,0,2147483647)]
HELP['model.braid']='选择一条或多条路径曲线后执行。每条曲线生成三股编织线：截面为 8 字形，每圈按采样数取点，三股相位相差 1/3；半径从半径 A 线性过渡到半径 B；随机量让每个点在 (1-随机) 到 1 倍之间缩放。模型管半径大于 0 时，为每股曲线创建 Maya 原生 sweepMeshCreator 管道模型，管道按 B/A 比例收细，截面和半径可在节点上继续修改；编辑编织曲线后模型跟随。结果放在 <曲线>_braid_grp 组中。原工具的“反转”会直接反转原曲线，这里只反转取样方向，不修改原曲线。'
SOURCES['model.braid']='braid 1.0 · Alexandre Jum（chokram@gmail.com，无许可声明）。本工程按原逻辑独立实现，截面方向改为平行移动标架以避免翻转。'
FORMS['model.spiral']=[('curve','路径曲线','source','','可留空，使用所选曲线（可多选）'),('loops','循环数','float',10.,.01,100000.),('sides','每圈点数（平滑）','int',8,3,256),('radius','半径','float',1.,.001,100000.),('offset','起始角度（度）','float',0.,-360.,360.),('random_amount','随机（0–1）','float',0.,0.,.99),('reverse','反向旋转','bool',False),('tube_radius','模型管半径（0 = 只建曲线）','float',0.,0.,100000.),('tube_sides','模型管边数','int',8,3,64),('seed','随机种子','int',0,0,2147483647)]
HELP['model.spiral']='选择一条或多条路径曲线后执行。每条曲线生成一条绕路径旋转的螺旋曲线：每圈按点数取点，半径固定，随机量让每个点在 (1-随机) 到 1 倍之间缩放，反向旋转改变螺旋的旋向。模型管半径大于 0 时，同时用 Maya 原生 sweepMeshCreator 沿螺旋线生成管道模型。结果放在 <曲线>_spiral_grp 组中。'
SOURCES['model.spiral']='spiral 1.0 · Alexandre Jum（chokram@gmail.com，无许可声明）。本工程按原逻辑独立实现，并增加可选的管道模型。'
FORMS['model.cable']=[('profile','截面','choice','round',[('圆形（正多边形）','round'),('星形','star'),('圆角矩形','rect'),('扁平带','flat')]),('radius','半径','float',.2,.0001,100000.),('sides','截面边数','int',8,3,128),('strands','股数（大于 1 时为多股线缆）','int',1,1,64),('strand_scale','单股缩放','float',.5,.01,1.),('twist','扭转（度）','float',0.,-100000.,100000.),('taper','末端缩放','float',1.,0.,100.),('segments','长度分段（0 = 按精度自动）','int',0,0,10000),('sag','下垂量（端点模式）','float',0.,-100000.,100000.),('sag_points','下垂曲线点数','int',12,2,1000)]
HELP['model.cable']='选择曲线时，为每条曲线生成一根线缆模型。按顺序选择两个或多个物体（定位器、模型等，不含曲线）时，在相邻两物体的枢轴之间生成曲线，中点沿 -Y 下垂指定距离，再生成线缆。线缆使用 Maya 原生 sweepMeshCreator 节点，截面类型、半径、边数、股数、扭转、末端缩放等都可以在节点上继续修改；编辑曲线后模型跟随。结果放在 cable_grp 组中。'
SOURCES['model.cable']='Wire Tools 0.2 · Piotr Makal（wireMeshCreator 节点插件，无许可声明）。Maya 2025 的 sweepMeshCreator 与原节点结构相同，本工程直接驱动原生节点，不加载原插件。'
FORMS['model.hair_cards']=[('scalp','头皮模型','source','','可留空；也可在选择毛发曲线后加选一个头皮模型'),('width','宽度','float',1.,.0001,100000.),('taper','尖端缩放','float',.2,0.,100.),('width_segments','宽度分段','int',2,1,100),('length_segments','长度分段','int',10,1,1000),('curvature','弯曲（占宽度比例）','float',0.,-2.,2.),('twist','扭转（度）','float',0.,-100000.,100000.),('flip','翻转正面','bool',False)]
HELP['model.hair_cards']='选择毛发曲线（可加选一个头皮模型）后执行。每条曲线在根部生成一条截面曲线：有头皮时截面平铺在头皮切面上（按根部最近点法线），否则按曲线自身标架；弯曲使截面拱起。截面沿曲线挤出，尖端缩放和扭转写在 extrude 节点上，再转成多边形面片，分段写在 nurbsTessellate 节点上，UV 自动铺满 0–1。编辑毛发曲线后面片跟随。结果放在 hairCards_grp 组中，截面曲线和 NURBS 中间面隐藏在 hairCards_src 下。'
SOURCES['model.hair_cards']='hairStripsGen 1.0 · Abhishek Karmakar（原实现只有 .pyc，无可读源码和许可声明）。本工程未反编译，按命令名、插件外壳和字节码中的字符串常量推断行为后独立实现，不声称与原工具逐项一致。'
FORMS['model.curve_array']=[('curve','路径曲线','source','','可留空，使用选择中的曲线'),('count','数量（0 = 按长度自动）','int',0,0,100000),('spacing','自动数量时的间距','float',0.,-100000.,100000.),('front_axis','模型前方轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('up_axis','模型上方轴','choice','Y',[('X','X'),('Y','Y'),('Z','Z')]),('inverse_front','反转前方','bool',False),('inverse_up','反转上方','bool',False),('order','多个模型的排列','choice','sequence',[('顺序 · 第一个模型重复 N 次后依次插入其余模型','sequence'),('随机','random')]),('change_after','第一个模型重复次数','int',1,1,10000),('rotate_x','旋转 X','float',0.,-360.,360.),('rotate_y','旋转 Y','float',0.,-360.,360.),('rotate_z','旋转 Z','float',0.,-360.,360.),('translate_x','平移 X','float',0.,-100000.,100000.),('translate_y','平移 Y','float',0.,-100000.,100000.),('translate_z','平移 Z','float',0.,-100000.,100000.),('twist','扭转（度）','float',0.,-100000.,100000.),('twist_step','逐个递增扭转','float',0.,-100000.,100000.),('scale','缩放','float',1.,.0001,100000.),('scale_step','逐个递增缩放比例','float',0.,-1.,100.),('bank','倾斜（Bank）','bool',False),('bank_scale','倾斜强度','float',1.,-100000.,100000.),('bank_limit','倾斜限制（度）','float',90.,0.,180.),('random_position','随机位置（%）','float',0.,0.,100.),('random_twist','随机扭转（±度）','float',0.,0.,360.),('random_rotate_x','随机旋转 X（±度）','float',0.,0.,360.),('random_rotate_y','随机旋转 Y（±度）','float',0.,0.,360.),('random_rotate_z','随机旋转 Z（±度）','float',0.,0.,360.),('random_translate_x','随机平移 X（±）','float',0.,0.,100000.),('random_translate_y','随机平移 Y（±）','float',0.,0.,100000.),('random_translate_z','随机平移 Z（±）','float',0.,0.,100000.),('random_scale','随机缩放（±比例）','float',0.,0.,1.),('seed','随机种子','int',0,0,2147483647),('ground','地面模型（贴地，可留空）','source','','载入地面模型后，副本沿上方轴贴到地面最近点'),('follow_normal','贴地时对齐地面法线','bool',False),('display_type','显示类型','choice','normal',[('正常','normal'),('模板','template'),('参考','reference')]),('level_of_detail','细节级别','choice','full',[('完整','full'),('包围盒','bounding_box')]),('instance','使用实例','bool',True)]
HELP['model.curve_array']='载入或选择路径曲线，再选择一个或多个模型（按选择顺序排列）。每个副本放在一个组里，用 motionPath 附着在曲线上并沿曲线朝向；数量为 0 时按曲线长度除以（第一个模型沿前方轴的长度 + 间距）计算。旋转、平移和逐轴随机旋转/平移加在副本自身上；扭转、递增和随机扭转作用于 motionPath 的 frontTwist。勾选倾斜时 motionPath 在转弯处按倾斜强度侧倾，最大不超过倾斜限制。载入地面模型时，每个副本在路径位置上沿上方轴移到地面最近点，可选对齐地面法线并保持前方沿路径；移动或编辑地面后副本跟随。结果组上的 twist、pieceScale、bankScale、bankLimit、displayType（正常/模板/参考）、levelOfDetail（完整/包围盒）属性统一控制扭转、缩放、倾斜和显示方式；编辑曲线后副本跟随。闭合曲线上副本均匀分布一整圈，开放曲线从起点排到终点。需要行驶滚动动画时使用 vehicle.track。'
SOURCES['model.curve_array']='TreadCreator 0.1.2 · Håvard Dalen（Creativecrash，无许可声明）。本工程按原逻辑独立实现建模阵列部分（含倾斜、贴地、逐轴随机与显示控制），履带行驶动画由第 019 批 vehicle.track 处理。'
FORMS['model.place_on_components']=[('source','放置模型','source','','载入要放置的模型（螺丝等）；GPU 缓存方式也可填 .abc 文件路径；再选择目标模型上的点、边或面'),('rotate','旋转（度）','float',0.,-180.,180.),('random_rotate','随机旋转（0 到 N 度）','float',0.,0.,360.),('scale','缩放','float',1.,.001,1000.),('random_scale','随机缩放（±）','float',0.,0.,10.),('depth','深度（沿法线）','float',0.,-100000.,100000.),('between','相邻两点之间的中间数量','int',0,0,1000),('mode','放置方式','choice','copy',[('复制','copy'),('实例','instance'),('GPU 缓存','gpu_cache')]),('cache_dir','GPU 缓存目录','text','','留空时使用工程的 cache/alembic'),('seed','随机种子','int',0,0,2147483647)]
HELP['model.place_on_components']='载入放置模型，再选择目标模型上的点、边或面后执行。每个组件中心放置一个副本：外层组移动到组件中心并把 +Y 轴对齐法线，副本自身的 rotateY、translateY、scale 对应旋转、深度和缩放，之后可直接调整。中间数量大于 0 时，在按选择顺序相邻的两个组件之间等距插入副本，并吸附到模型表面最近点。放置模型按自身原点和 +Y 轴放置。GPU 缓存方式使用 Maya 自带 gpuCache 插件：放置模型是多边形时，先按其自身原点和 +Y 轴导出一个 .abc 到缓存目录（留空时为工程的 cache/alembic），每个副本是读取该文件的 gpuCache 节点；放置模型也可以直接填写已有的 .abc 文件路径，用作自己的零件库。撤销不会删除已导出的 .abc 文件。需要螺丝等零件时，先用 model.hardware_part 在原点生成零件再载入。结果放在 <模型>_placed_grp 组中。需要在视图中点击放置时使用 layout.place_brush。'
SOURCES['model.place_on_components']='Rapid Screws v1.3 汉化版 · Joe Wu（im3djoe.com，无许可声明）；3DG NUT · Jayant Bhatt（声明仅限教育和个人用途，禁止商用）。本工程按原放置逻辑独立实现（含 GPU 缓存方式），不复制原包的 .abc 与 FBX 模型库。'
FORMS['model.hardware_part']=[('kind','零件','choice','hex_nut',[('六角螺母','hex_nut'),('方螺母','square_nut'),('垫圈','washer'),('六角螺栓','hex_bolt'),('盘头螺丝','pan_screw'),('内六角圆柱头螺丝','socket_screw'),('管子','pipe'),('法兰管','flange')]),('size','尺寸（头部或外半径）','float',1.,.0001,100000.),('length','杆或管长度','float',3.,.0001,100000.),('recess','螺丝头槽型','choice','cross',[('无','none'),('一字','slot'),('十字','cross'),('内六角','hex')]),('segments','圆周分段','int',24,3,256),('depth','深度（沿法线）','float',0.,-100000.,100000.)]
HELP['model.hardware_part']='选择模型上的点、边或面时，在每个组件中心生成一个零件并把 +Y 轴对齐法线；没有选择组件时在原点生成一个。零件由 polyCylinder、polyPipe、polyCube 原生几何体和 polyCBoolOp 布尔节点组成并保留构造历史，隐藏的输入物体和历史节点上的半径、高度、分段可以继续修改。螺丝和螺栓的头部在 +Y 一侧，杆朝 -Y 插入表面；槽型只用于盘头和内六角螺丝。不生成螺纹。结果放在 <零件>_grp 组中。需要大量轻量副本时，在原点生成一个零件，再把它载入 model.place_on_components 并选择 GPU 缓存方式。'
SOURCES['model.hardware_part']='3DG NUT · Jayant Bhatt（84 个 FBX 零件，声明仅限教育和个人用途，禁止商用）；Rapid Screws v1.3 · Joe Wu（.abc 螺丝库，无许可声明）。本工程不复制模型库，改为独立实现的参数化零件生成。'
FORMS['uv.ratio']=[('straight','拉直到 U 或 V 方向','bool',True)]
HELP['uv.ratio']='选择一行相连的 UV（或边）后执行：保持这条 UV 线的总长度，按对应模型边的长度比例重新分配每段 UV 的长度。选择两个 UV 时，工具沿 UV 循环找到两者之间的线段；两个 UV 相邻时处理整条循环。只选一个 UV 时，工具把通过它的两条循环分别拉直到互相垂直的 U、V 方向，并按模型长度分配两条循环的 UV 长度。勾选拉直时整条线对齐到最接近的 U 或 V 方向，不勾选时每段保持原来的方向。多选时线的一端（编号较小的端点）保持不动，一个或两个 UV 时所选 UV 保持不动。'
SOURCES['uv.ratio']='Ari（cgjishu.net）· AriTools AriUVRatio.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.gridding']=[('scope','范围','choice','shell',[('整个 UV 壳网格化','shell'),('只移动所选 UV（补全直角）','selected')]),('spacing','行列间距（整壳）','choice','world',[('按模型边长','world'),('保持当前 UV 间距','keep'),('均匀','uniform')]),('fit','尺寸（整壳）','choice','density',[('保持 UV 边总长（纹素密度不变）','density'),('填满原来的包围框','bounds')])]
HELP['uv.gridding']='选择 UV、面或模型后执行。整壳网格化处理包含所选内容的 UV 壳：把由四边面组成的规则网格壳排成横平竖直的网格。每一列（行）的间距取这一列所有相邻 UV 的平均模型边长、平均 UV 间距或固定值；工具自动选择与原布局最接近的方向，并放回原来的位置。含三角面、多边面、极点或首尾相接（例如圆柱整圈）的壳会被跳过并在结果中列出。只移动所选 UV 时需要选择 UV：如果某个四边面的另外三个角已经排成直角，所选的第四个角就移到矩形的对角位置；新补全的 UV 又可以作为相邻面的基准，反复进行到不再变化。未选择的 UV 不会移动，最后选中无法补全的 UV。'
SOURCES['uv.gridding']='Ari（cgjishu.net）· AriTools AriUVGridding.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.fit']=[('reference','参考 UV','components','','选择参考 UV 或面后点“载入选择”；留空使用下面的参考范围'),('rect','参考范围','text','0 0 1 1','U最小 V最小 U最大 V最大'),('axis','适配轴向','choice','both',[('U 和 V','both'),('只适配 U','u'),('只适配 V','v')]),('uniform','单轴时等比缩放','bool',False),('offset_u','U 偏移','float',0.,-100.,100.),('offset_v','V 偏移','float',0.,-100.,100.),('pick','多个参考时','choice','order',[('按顺序轮流','order'),('随机','random')]),('seed','随机种子（0 为每次不同）','int',0,0,999999)]
HELP['uv.fit']='选择要摆放的 UV 壳后执行，每个壳的包围框被缩放并移动到参考范围。参考可以是一组 UV 组件（每个壳的包围框是一个参考范围，这些壳本身不会被移动），也可以直接填写数值范围。只适配 U 或 V 时另一方向不变；勾选等比缩放时另一方向使用相同比例。有多个参考范围时可以按顺序轮流或随机分配，用于把木板、砖块等 UV 随机摆到贴图的不同区域。'
SOURCES['uv.fit']='Ari（cgjishu.net）· AriTools AriUVFit.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.shell_transform']=[('operation','操作','choice','rotate_ccw',[('逆时针旋转 90 度','rotate_ccw'),('顺时针旋转 90 度','rotate_cw'),('U 方向翻转','flip_u'),('V 方向翻转','flip_v'),('随机旋转 0/90/180/270 度','random_rotate_90'),('随机旋转 0/180 度','random_rotate_180'),('随机 U 翻转','random_flip_u'),('随机 V 翻转','random_flip_v')]),('keep_bounds','旋转 90 度后保持原包围框','bool',True),('seed','随机种子（0 为每次不同）','int',0,0,999999)]
HELP['uv.shell_transform']='每个所选 UV 壳绕自己的包围框中心旋转或翻转。勾选保持包围框时，旋转 90 度后壳会被拉伸回原来的矩形范围，适合已经排好槽位的贴图。随机操作对每个壳单独取值。'
SOURCES['uv.shell_transform']='Ari（cgjishu.net）· AriTools AriUVFit.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.pixel_scale']=[('pixels','像素数','float',1.,.01,4096.),('direction','方向','choice','grow',[('扩大','grow'),('缩小','shrink')]),('axis','轴向','choice','both',[('U 和 V','both'),('只 U','u'),('只 V','v')]),('pivot_u','U 轴心','choice','center',[('左','min'),('中','center'),('右','max')]),('pivot_v','V 轴心','choice','center',[('下','min'),('中','center'),('上','max')]),('width','贴图宽度','int',1024,1,65536),('height','贴图高度','int',1024,1,65536),('border_only','只移动壳边界 UV','bool',False)]
HELP['uv.pixel_scale']='把每个所选 UV 壳的包围框扩大或缩小指定的贴图像素数。轴心在中间时两侧各变化指定像素；轴心在一侧时只有另一侧移动。只移动边界 UV 时，壳内部的 UV 不动，适合给贴图边缘留出或收回出血像素。'
SOURCES['uv.pixel_scale']='Ari（cgjishu.net）· AriTools AriUVPixelScale.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.select_flipped']=[('check','检查内容','choice','flipped',[('翻转的面','flipped'),('扭曲或翻转的面（两个以上反向角）','folded'),('有反向角的面（含凹面）','concave')])]
HELP['uv.select_flipped']='选择模型、面或 UV 后执行，在当前 UV 集中逐个面检查每个角的转向，选中翻转、扭曲或含反向角的面。没有 UV 的面不参与检查，面积为零的角不算反向。可以和“UV 壳原位旋转与翻转”配合修正。'
SOURCES['uv.select_flipped']='Ari（cgjishu.net）· AriTools AriUVReversSelector.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.edge_texel_density']=[('action','操作','choice','measure',[('只测量','measure'),('缩放 UV 壳到目标密度','scale'),('缩放模型块（相连的几何体）到目标密度','scale_mesh_shell'),('缩放整个模型的顶点到目标密度','scale_mesh'),('缩放变换节点到目标密度','scale_transform')]),('texture_size','贴图尺寸','int',1024,1,65536),('target_pixels','目标像素数','float',512.,.001,1e7),('per_length','每多少场景单位','float',100.,.0001,1e7),('axis','UV 缩放轴向','choice','both',[('U 和 V','both'),('只 U','u'),('只 V','v'),('沿所选边方向','edge')]),('pivot','UV 缩放轴心','choice','selection',[('所选边 UV 的中心','selection'),('UV 壳中心','shell'),('UV 壳左下角','shell_min'),('UV 原点','origin')]),('mesh_pivot','模型缩放轴心','choice','shell',[('所选边的中心','selection'),('模型块或模型的中心','shell'),('物体缩放轴心','object')]),('space','长度空间','choice','world',[('世界空间','world'),('物体空间','local')]),('ignore_seams','忽略 UV 接缝边','bool',False)]
HELP['uv.edge_texel_density']='选择模型边后执行。测量时报告这些边的纹素密度：贴图尺寸 × UV 长度 ÷ 模型长度，换算为“每多少场景单位多少像素”，并给出与目标的百分比；接缝边两侧的 UV 长度取平均，勾选忽略 UV 接缝边时只统计两侧 UV 相连的边。缩放 UV 壳时，每个包含所选边的 UV 壳按自己所选边的密度单独缩放到目标值，沿边方向缩放要求每个壳只选一条边。缩放模型时 UV 不变，改为缩放几何体：模型块方式对每个包含所选边的相连几何体单独缩放顶点，整个模型方式缩放模型的全部顶点，两者使用模型缩放轴心；变换节点方式按变换节点自己的轴心相对缩放（缩放属性锁定或有输入连接时拒绝执行）。原工具随选择变化自动刷新的功能改为执行一次测量。'
SOURCES['uv.edge_texel_density']='Ari（cgjishu.net）· AriTools AriUVScaleChecker.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.snap_sew']=[('mode','方式','choice','uvs',[('只移动对侧 UV','uvs'),('移动对侧整个 UV 壳（含旋转缩放）','shell')]),('keep','固定侧','choice','selected',[('所选 UV 不动','selected'),('对侧 UV 不动','partner')]),('offset_u','U 偏移','float',0.,-10.,10.),('offset_v','V 偏移','float',0.,-10.,10.),('merge','完成后合并接缝 UV','bool',True)]
HELP['uv.snap_sew']='在接缝一侧选择 UV 后执行。只移动对侧 UV 时，接缝另一侧对应的 UV 被吸到所选 UV 的位置；移动整个壳时，对侧壳被平移、旋转并缩放，使所选相邻两 UV 之间的边与对侧的边重合。合并选项对接缝处相距 0.001 以内的 UV 执行 polyMergeUV。设置偏移后 UV 不会重合，也就不会合并。'
SOURCES['uv.snap_sew']='Ari（cgjishu.net）· AriTools AriUVAdsorption.mel、AriUVAdsorptionMove.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['mesh.grow_edge_ring']=[('steps','扩展步数','int',1,1,9999),('skip','间隔（0 为连续）','int',0,0,999),('invert','反向（只保留被跳过的边）','bool',False)]
HELP['mesh.grow_edge_ring']='选择边后执行，沿四边面向两侧逐步扩展环形边。间隔为 1 时每隔一步保留一组边；反向时只保留被跳过的边，不保留原来的边。遇到非四边面或边界时停止。'
SOURCES['mesh.grow_edge_ring']='Ari（cgjishu.net）· AriTools AriSelectEdgeRing.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['material.select_linked']=[]
HELP['material.select_linked']='只选模型或面：选择它们使用的材质。只选材质：选择指定了这些材质的模型和面。同时选择模型和材质：只在所选模型中选择使用这些材质的模型或面。同时选择面和材质：只保留所选面中使用这些材质的面。'
SOURCES['material.select_linked']='Ari（cgjishu.net）· AriTools AriSelectMaterialAndObject.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['mesh.select_special_edges']=[('kind','边类型','choice','crease',[('折痕值大于 0 的边','crease'),('平面上的硬边','planar_hard')]),('max_angle','平面硬边最大角度','float',1.,0.,180.)]
HELP['mesh.select_special_edges']='选择模型或组后执行。折痕边是 polyCrease 值大于 0 的边；平面硬边是两侧面法线夹角不超过指定角度、却被设为硬边的边，通常可以改为软边或删除。'
SOURCES['mesh.select_special_edges']='Ari（cgjishu.net）· AriTools AriPolygonCounter.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['mesh.center_crossing']=[('mode','方式','choice','select',[('选择跨越中心的面','select'),('修正：把越界顶点移到中心','fix')]),('axis','对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('tolerance','容差','float',.001,0.,1000.)]
HELP['mesh.center_crossing']='对称中心是模型缩放轴心所在的物体空间平面。选择方式选中顶点分布在中心两侧的面。修正方式在这些面中，把单独越到另一侧的那个顶点移到中心平面上，重复到不再变化（最多 50 次），最后选中移动过的顶点和仍然跨越中心的面（两侧顶点数相同时无法自动判断，需要手动处理）。镜像合并前使用，可避免镜像后出现重叠面。'
SOURCES['mesh.center_crossing']='Ari（cgjishu.net）· AriTools AriMirror.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['rig.mixamo']=[('name','绑定名称前缀','text','Mixamo',''),('size','控制器大小比例','float',1.,.01,100.),('fingers','创建手指控制器','bool',True),('arm_mode','手臂默认模式','choice','fk',[('FK','fk'),('IK','ik')]),('leg_mode','腿默认模式','choice','ik',[('FK','fk'),('IK','ik')])]
HELP['rig.mixamo']='选择 Mixamo 骨架中的任意关节（名称为 mixamorig:Hips、mixamorig1:Hips 或 mixamorig_Hips 一类）；不选择时自动查找场景中唯一的 Mixamo 骨架。工具创建总控制器、Hips 控制器，Spine、Neck、Head、Shoulder 的 FK 控制器（方向约束），手臂和腿的 FK 链与 IK 链（IK 带极向量控制器），两条链按切换控制器的 ikfk 属性（0 为 FK，1 为 IK）混合到绑定骨骼。脚的 IK 控制器带 footRoll（正值抬脚跟、负值抬脚尖）、toeRoll、toeTap、toeSide、heelPivot、ballPivot、toePivot 属性；手指控制器跟随绑定手骨骼。角色应为 Y 轴向上，朝向由左右大腿位置判断。绑定骨骼的平移或旋转已有关键帧或输入连接时会拒绝执行，请先删除动画；IK/FK 切换时用 rig.mixamo_match 对齐姿势。'
SOURCES['rig.mixamo']='Mixamo Maya Auto Control Rig 1.6.0（Copyright Mixamo 2012-2015，Dan Babcock；无开放许可，Python 2）。本工程只读原代码理解行为，未复制代码；控制器层级、IK/FK 混合与脚掌滚动按 Character.py / CharacterNode.py 的结构独立实现。'
FORMS['rig.mixamo_match']=[('target','切换到','choice','auto',[('自动（与当前相反）','auto'),('FK','fk'),('IK','ik')]),('set_key','在当前帧打关键帧','bool',False)]
HELP['rig.mixamo_match']='选择 rig.mixamo 创建的手臂或腿上的任意控制器（FK、IK、极向量或切换控制器，可多选不同肢体）。切换到 FK 时，FK 控制器旋转对齐当前 IK 骨骼；切换到 IK 时，先把脚的滚动属性归零，再把 IK 控制器对齐 FK 末端骨骼，并按 FK 骨骼平面放置极向量控制器，然后修改 ikfk 属性。可选在当前帧为改动的属性打关键帧。'
SOURCES['rig.mixamo_match']='Mixamo Maya Auto Control Rig 1.6.0（Copyright Mixamo 2012-2015，Dan Babcock；无开放许可，Python 2）。本工程只读原代码理解行为，未复制代码；控制器层级、IK/FK 混合与脚掌滚动按 Character.py / CharacterNode.py 的结构独立实现。原工具没有匹配命令（只有烘焙），本入口为 IK/FK 切换的补充。'
FORMS['mesh.md_border_curves']=[('angle','转角阈值（度）','float',30.,.1,179.),('annotate','显示段数标注','bool',True),('hide_mesh','隐藏版片模型','bool',True)]
HELP['mesh.md_border_curves']='选择平放的 MD 2D 版片模型。工具沿模型边界在转角大于阈值处断开，每段生成一条一阶曲线，放入 crv_GRP（同时建立 nurbs_GRP、poly_GRP），曲线使用不同的显示颜色并标注段数。后续用 mesh.md_edit_curves 调整段数，用 mesh.md_patch_surfaces 生成面片。'
SOURCES['mesh.md_border_curves']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.md_edit_curves']=[('mode','操作','choice','rebuild',[('按段数重建','rebuild'),('按当前段数均分','normalize'),('合并所选曲线','merge'),('在控制点处拆分','split')]),('spans','段数（重建）','int',4,1,1000),('index','拆分位置（第几个控制点）','int',1,1,10000),('reverse','从曲线末端计数','bool',False)]
HELP['mesh.md_edit_curves']='选择一条或多条曲线。重建：改为指定段数的一阶曲线；均分：保持段数，使控制点等距；合并：把两条或更多曲线接成一条，原曲线删除；拆分：在第 n 个控制点断开（可从末端计数），也可以只选择曲线上的一个控制点再执行。相邻版片的边界曲线段数应一致，面片才能对齐。段数标注随操作更新。'
SOURCES['mesh.md_edit_curves']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.md_patch_surfaces']=[('spans_u','U 段数（0 表示保留曲线点）','int',4,0,1000),('spans_v','V 段数（0 表示保留曲线点）','int',4,0,1000)]
HELP['mesh.md_patch_surfaces']='选择 3 条曲线（第一条为截面，后两条为轨道，生成双轨面）或 4 条首尾相接的边界曲线（生成边界面）。结果重建为一阶 NURBS 面片，放入 nurbs_GRP。任一段数为 0 时保留曲线的控制点分布。'
SOURCES['mesh.md_patch_surfaces']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.md_edit_surfaces']=[('mode','操作','choice','reverse',[('交换 U/V 方向','reverse'),('按 U 等参线拆分','split_u'),('按 V 等参线拆分','split_v')]),('index','等参线序号','int',1,1,10000),('reverse','从末端计数','bool',False)]
HELP['mesh.md_edit_surfaces']='选择 NURBS 面片。交换方向用于统一相邻面片的布线方向；拆分在第 n 条 U 或 V 等参线处把面片分为两块，两块保留原来的段数。'
SOURCES['mesh.md_edit_surfaces']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.md_surfaces_to_mesh']=[('threshold','合并距离','float',.001,0.,1000.),('hide_source','隐藏原面片','bool',True)]
HELP['mesh.md_surfaces_to_mesh']='选择 NURBS 面片和（或）多边形模型。面片按控制点转为四边面，与所选模型合并为一个模型，并在合并距离内焊接重合顶点。只选择一个多边形模型时只做顶点焊接。'
SOURCES['mesh.md_surfaces_to_mesh']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.md_wrap_retopo']=[('shaped','3D 布料模型','source','',''),('flat','2D 版片模型','source','','与 3D 布料拓扑一致'),('retopo','2D 重新拓扑模型','source','','平放在 2D 版片上'),('hide_retopo','隐藏 2D 重新拓扑模型','bool',True)]
HELP['mesh.md_wrap_retopo']='载入或按顺序选择 3D 布料、2D 版片、2D 重新拓扑模型。3D 布料与 2D 版片应来自同一次 MD 导出（拓扑一致）。工具把 2D 版片的布局写为重新拓扑模型的 UV，再在 UV 空间从 3D 布料取位置，生成 new_wrapped_mesh；3D 布料只在临时副本上改 UV，原模型不变。需要自动生成均匀网格时使用 mesh.md_cloth_retopo。'
SOURCES['mesh.md_wrap_retopo']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['mesh.zipper_edges']=[('loop','连续缝合','bool',True),('max_angle','继续缝合的最大夹角（度）','float',60.,1.,180.)]
HELP['mesh.zipper_edges']='在一个模型上选择两条共享一个顶点的边界边（裂口的起点）。工具把两条边另一端的顶点合并到中点；勾选连续缝合时沿裂口继续，直到下一对边界边的夹角大于设定值、两条边属于同一个面或找不到下一对。'
SOURCES['mesh.zipper_edges']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。原版的 en_zipperEdge 注明来自未知作者。'
FORMS['mesh.relax_interior']=[('iterations','次数','int',1,1,100)]
HELP['mesh.relax_interior']='选择模型时平均所有非边界顶点，边界保持不动；选择顶点时只平均所选顶点。用于整理包裹后的重新拓扑布线。'
SOURCES['mesh.relax_interior']='DS Marvelous Designer Retopo Toolkit 1.0.0（Derrick Sesson，derricksesson.com；文件只有作者头，没有许可文本）。本工程按其功能独立实现，窗口改为表单。'
FORMS['rig.face_jaw']=[('pivot','下颌转轴点','source','','定位器或关节；留空时按选择顺序取第一个'),('tip','下巴点','source','','留空时取选择中的第二个'),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Jaw','')]
HELP['rig.face_jaw']='按顺序选择下颌转轴点和下巴点。工具在下巴处创建控制器：左右移动转动下颌（偏航），上下移动开合下颌，Z 移动前后推动，Z 旋转歪斜。同时创建上颌组：只在下颌向上合拢时跟随，并跟随一半偏航。生成 Jaw_JNT 与 JawUp_JNT 两个关节，用于蒙皮下颌、牙齿和上唇。'
SOURCES['rig.face_jaw']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与权重表。对应 jaw.py 128-179 行。'
FORMS['rig.face_curve_joints']=[('joint_count','每条曲线关节数','int',7,2,200),('control_count','每条曲线控制器数','int',5,2,200),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','lip','')]
HELP['rig.face_curve_joints']='在模型上选择一段边线（眉毛、鼻翼）或一圈环形边（嘴唇、眼睑），也可以选择曲线。环形边在最左、最右点处分为上下两条曲线（前缀加 Up / Dn）。每条曲线重建后由 curve.cv_controls 的簇控制器驱动，并沿曲线均匀生成关节（pointOnCurveInfo 驱动位置），用于蒙皮。'
SOURCES['rig.face_curve_joints']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与权重表。对应 selection.py 25-77 行的边线转曲线和 lip.py / brow.py 中沿曲线分布的次级控制。'
FORMS['rig.eye_aim']=[('distance','瞄准距离（眼球直径倍数）','float',5.,.1,1000.),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Eye',''),('constrain','约束眼球模型','bool',True)]
HELP['rig.eye_aim']='选择眼球模型（或表示眼球中心的变换节点），角色朝向 +Z。每个眼球中心生成一个关节，关节瞄准前方的单眼控制器，单眼控制器都放在一个总瞄准控制器下。勾选约束眼球模型时，眼球用父子约束跟随关节。'
SOURCES['rig.eye_aim']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与权重表。对应 eye.py 409-489 行。'
FORMS['mesh.hard_bevel']=[('offset','倒角距离','float',0.15,0.,1000.),('segments','段数','int',1,1,100),('mitering','斜接方式','choice','auto',[('自动','auto'),('均匀','uniform'),('面片','patch'),('径向','radial'),('无','none')]),('chamfer','倒角（关闭时为物理折痕：只插入支撑边）','bool',True),('live_attributes','在物体上添加 hOffset/hDivisions/hMitering 控制属性','bool',True)]
HELP['mesh.hard_bevel']='选择模型时处理全部硬边；选择面时处理这些面上的硬边；选择边时只处理所选边。用 polyBevel3 倒角，并在物体变换节点上添加 hOffset、hDivisions、hMitering 属性驱动倒角节点，之后可在通道盒中继续调整。关闭“倒角”得到物理折痕（原 Physical Crease）。边界边不参与。也可用于 speedCut 的切割盒倒角。'
SOURCES['mesh.hard_bevel']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 切割盒倒角对应 speedCut QBoxBevel。'
FORMS['mesh.hard_bevel_copy']=[]
HELP['mesh.hard_bevel_copy']='先选择已有硬边倒角属性的源模型，再选择目标模型。把 hOffset、hDivisions、hMitering 的值复制到目标模型上已有的同名属性。没有这些属性的目标会被跳过。'
SOURCES['mesh.hard_bevel_copy']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.crease_edges']=[('action','操作','choice','set',[('设置折痕','set'),('清除折痕','clear'),('折痕值 +1','raise'),('折痕值 -1','lower')]),('preset','折痕强度','choice','medium',[('轻（2.0）','light'),('中（3.0）','medium'),('重（4.0）','heavy'),('自定义','custom')]),('value','自定义折痕值','float',3.,0.,10.)]
HELP['mesh.crease_edges']='选择模型时处理全部硬边（设置前先清除旧折痕），选择面时处理面上的硬边，选择边时处理所选边。之后把平滑预览级别设为最大折痕值取整加 1，并打开平滑网格预览。清除时选择模型会清除全部折痕。'
SOURCES['mesh.crease_edges']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.subd_smooth']=[('mode','方式','choice','crease',[('按折痕值细分（级别 = 最大折痕 + 1）','crease'),('按软硬边（硬边折痕 5，两次平滑）','smoothing_groups')]),('base_divisions','基础细分级别（软硬边方式）','int',2,0,5),('divisions','平滑细分级别（软硬边方式）','int',1,0,5)]
HELP['mesh.subd_smooth']='为模型添加 polySmooth 历史，细分级别连接到物体上的 hsSmoothDivisions（及 hsBaseDivisions）属性，可继续在通道盒中修改。软硬边方式先给全部硬边设置折痕 5 并细分，再清除折痕细分一次，用于从软硬边直接得到硬表面细分模型。'
SOURCES['mesh.subd_smooth']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 切割盒平滑对应 speedCut QBoxSmooth。'
FORMS['mesh.live_mirror']=[('action','操作','choice','add',[('添加镜像','add'),('移除本工具的镜像','remove')]),('axis','镜像轴','choice','x',[('X','x'),('Y','y'),('Z','z')]),('direction','保留一侧','choice','positive',[('正方向','positive'),('负方向','negative')]),('center','镜像中心','choice','object',[('包围盒中心','object'),('物体枢轴','pivot'),('世界原点','world')]),('cut','切掉另一侧再镜像（对称）','bool',True),('merge_distance','合并距离','float',0.001,0.,10.)]
HELP['mesh.live_mirror']='为模型添加 polyMirrorFace 历史，并在物体上添加 mAxis、mirrorSide、mPosition 属性驱动镜像节点。勾选“切掉另一侧”时得到对称模型（speedCut 的对称功能）；可用于切割栈的结果模型。“移除”删除本工具创建的镜像节点。'
SOURCES['mesh.live_mirror']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 对称切割对应 speedCut boolSymmetry。'
FORMS['mesh.boolean_operation']=[('operation','运算方式','choice','difference',[('差集','difference'),('并集','union'),('交集','intersection')])]
HELP['mesh.boolean_operation']='选择保留历史的布尔结果（例如“多边形布尔”勾选保留切割体，或其它 polyCBoolOp 结果），把最近的布尔节点改为所选运算方式。创建布尔请使用“多边形布尔”；差集加交集分片请使用“布尔切分”。'
SOURCES['mesh.boolean_operation']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.hard_edge_uv']=[('iterations','展开迭代次数','int',10,1,100)]
HELP['mesh.hard_edge_uv']='对每个模型做最佳平面投影，沿全部硬边切开 UV，再用 Unfold3D 展开并排布（自动加载 Maya 自带的 Unfold3D 插件）。模型没有硬边时拒绝执行。原版用当前摄像机方向投影，这里用最佳平面，展开后结果相同。'
SOURCES['mesh.hard_edge_uv']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['curve.hard_surface_edit']=[('mode','操作','choice','close',[('闭合曲线','close'),('连接为一条','attach'),('控制点加倍（保持次数）','double_cvs'),('加倍为线性曲线','linear_double'),('在交点处切断','intersect'),('闭合曲线转为多边形面','to_polygon')])]
HELP['curve.hard_surface_edit']='处理所选 NURBS 曲线：闭合、按顺序连接、加倍分段、重建为线性曲线、在相互交点处切断（至少两条），或把闭合曲线转为一个多边形面。连接和切断会删除原曲线。'
SOURCES['curve.hard_surface_edit']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 转多边形对应 CreasePlus 2.8 的 CpCurveToPoly 节点，这里一次性生成，不保留节点。'
FORMS['curve.corner_bevel']=[('offset','倒角距离','float',0.2,0.0001,1000.),('segments','段数','int',4,1,64),('fraction','距离按相邻边长比例（0–0.5）','bool',False)]
HELP['curve.corner_bevel']='选择一次（线性）曲线上的控制点，把这些拐角替换为二次贝塞尔圆角；只选择曲线时处理全部内部拐角。开放曲线的端点不处理。原 CreasePlus 2.8 用自定义节点保留可调历史，这里直接改写曲线。'
SOURCES['curve.corner_bevel']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 算法按 CpCurveBevel 节点行为独立实现。'
FORMS['mesh.curve_slice']=[('axis','挤出轴向','choice','y',[('X','x'),('Y','y'),('Z','z')]),('soft_angle','软边角度','float',40.,0.,180.)]
HELP['mesh.curve_slice']='选择一个或多个模型和一条闭合曲线。曲线沿所选世界轴挤出为穿过模型的实体，再用“布尔切分”把模型分成外部（_outside）和内部（_inside）两部分。原版按当前摄像机主方向挤出，这里改为参数。'
SOURCES['mesh.curve_slice']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.cutter_stack']=[]
HELP['mesh.cutter_stack']='选择一个模型作为基础模型。工具隐藏基础模型，创建 <名称>_hsStack 组，其中有实时结果模型 <名称>_result 和切割模型组 <名称>_cutters。基础模型保持可编辑，修改会实时反映到结果。之后用“添加或更改切割模型”加入切割体。'
SOURCES['mesh.cutter_stack']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.cutter_add']=[('operation','切割方式','choice','subtract',[('减去','subtract'),('合并','union'),('后切（合并之后再减去）','cut'),('断开（恢复普通模型）','detach')]),('box_size','新建切割盒尺寸（占模型最大边长的比例）','float',0.3,0.01,10.)]
HELP['mesh.cutter_add']='先选择切割栈的基础模型或结果，再选择切割模型。切割模型移入切割组，以线框显示并按方式着色，关闭渲染可见性，实时参与布尔。只选择结果时在模型中心新建一个切割盒。已连接的切割模型会改为新的方式；“断开”把它们移出布尔并恢复显示。'
SOURCES['mesh.cutter_add']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.cutter_display']=[('mode','显示','choice','toggle',[('切换显示/隐藏','toggle'),('全部显示','show'),('全部隐藏','hide'),('只显示所选切割模型','only_selected'),('包围盒显示','box'),('完整显示','full')])]
HELP['mesh.cutter_display']='选择切割栈（基础、结果或切割模型），或保留历史的布尔结果，统一设置其切割模型的显示。'
SOURCES['mesh.cutter_display']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。 包围盒与显示切换也对应 CreasePlus cpTglBox / cpTglBoolv。'
FORMS['mesh.cutter_array']=[('mode','阵列方式','choice','linear',[('线性','linear'),('环形','radial')]),('count','总数量','int',3,2,500),('axis','轴向','choice','x',[('X','x'),('Y','y'),('Z','z')]),('spacing','线性间距（切割模型长度的倍数）','float',1.5,0.,100.),('instance','使用实例（共享形状）','bool',True)]
HELP['mesh.cutter_array']='为所选模型创建阵列副本。线性阵列沿世界轴按包围盒长度乘间距排列；环形阵列绕轴均分 360 度，切割栈中的切割模型绕基础模型中心旋转，其它模型绕世界原点。切割栈中的副本以相同方式接入布尔。原版用表达式保持可调，这里生成静态副本。'
SOURCES['mesh.cutter_array']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.cutter_mirror']=[('axis','镜像轴','choice','x',[('X','x'),('Y','y'),('Z','z')])]
HELP['mesh.cutter_mirror']='选择切割栈中的切割模型，以基础模型中心为镜像面复制一份（冻结变换并保持法线朝外），以相同方式接入布尔。需要把切割模型本身做成对称时，对它使用“实时镜像”。'
SOURCES['mesh.cutter_mirror']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.cutter_bake']=[('mode','方式','choice','all',[('全部烘焙进基础模型','all'),('烘焙未选的切割模型（所选保持实时）','except_selected'),('输出最终模型并隐藏切割栈','finalize')]),]
HELP['mesh.cutter_bake']='“全部烘焙”把当前结果写入基础模型，切割模型断开后移入隐藏的 <名称>_baked 组，可继续添加新的切割模型。“烘焙未选”时所选切割模型在新的基础模型上保持实时。“输出最终模型”复制结果为独立模型 <名称>_done 并隐藏切割栈。恢复烘焙前状态请使用 Maya 撤销。'
SOURCES['mesh.cutter_bake']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.edge_loop_shape']=[('mode','方式','choice','space',[('均匀间距（两端固定）','space'),('拉直（开放边链）','straight'),('排成圆（闭合边环）','circle'),('松弛','relax'),('按边流调整','flow'),('所选面压平','planar'),('所选面区域圆形化','disc')]),('iterations','松弛迭代次数','int',1,1,100)]
HELP['mesh.edge_loop_shape']='选择边时按边链处理：均匀间距沿原折线重新分布顶点；拉直把中间顶点投影到首尾连线；排成圆按最佳拟合平面和平均半径等角排列；松弛用 polyAverageVertex；按边流调整用 polyEditEdgeFlow。选择面时：压平投影到平均法线平面；圆形化把区域边界排成圆并松弛内部顶点。三点圆弧请使用“边排列为圆弧”。'
SOURCES['mesh.edge_loop_shape']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.bevel_profile']=[('amount','调整量（正值更圆，负值更尖）','float',0.1,-1.,1.)]
HELP['mesh.bevel_profile']='沿倒角剖面选择一条或多条连续边链（每条至少 3 条边）。两端顶点不动，首尾两段的延长线交点作为拐角，中间顶点按 (1-k)·拐角 + k·顶点 移动，k = 1 + 调整量。'
SOURCES['mesh.bevel_profile']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.smart_connect']=[('edge_flow','连接边时按边流插入','bool',False),('soft','新边设为软边','bool',True)]
HELP['mesh.smart_connect']='按所选组件执行：多个顶点相互连接；一条内部边从中间分成两段；两条边界边之间补面；一整圈边界封口；其它边界边桥接；其它边相互连接；面原地挤出。只选一个顶点会被拒绝（原版为交互目标焊接工具）。'
SOURCES['mesh.smart_connect']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.smart_remove']=[]
HELP['mesh.smart_remove']='按所选组件执行：一个顶点删除；多个顶点或面合并到中心；一条边塌陷；所选边构成完整边环时删除边并清理顶点，否则塌陷。选择整个物体会被拒绝。'
SOURCES['mesh.smart_remove']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.combine_detach']=[('mode','操作','choice','combine',[('合并（保留第一个模型的名称、父级和枢轴）','combine'),('分离所选面为新物体','detach')])]
HELP['mesh.combine_detach']='合并：把所选模型合并为一个，名称、父级和旋转枢轴沿用第一个模型，并删除历史。分离：在一个模型上选择面，复制为新物体并从原模型删除这些面，新物体枢轴居中。'
SOURCES['mesh.combine_detach']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.quick_pivot']=[('mode','操作','choice','bottom',[('枢轴到包围盒底部中心','bottom'),('枢轴到世界原点','world'),('物体移动到世界原点（按枢轴）','origin'),('反冻结位移（位移 = 枢轴位置）','unfreeze')])]
HELP['mesh.quick_pivot']='处理所选物体的枢轴。反冻结位移先冻结位移，把枢轴移到原点后再冻结，然后用位移值把物体放回原处，结果是位移等于枢轴的世界位置。需要同时居中枢轴并保留旋转时使用“烘焙枢轴”。'
SOURCES['mesh.quick_pivot']='Srivignesh · NitroPoly 2.0（2019，无许可声明）。本工程按行为独立实现，未复制代码，不使用 PyMEL。'
FORMS['mesh.slit_edges']=[('points','笔画坐标','text','','x y z; x y z; ... 至少两个世界坐标点，位于模型表面附近'),('gap','缝隙宽度（0 只切边）','float',0.,0.,1000.),('snap','吸附','choice','near',[('边长 2% 内吸附到顶点','near'),('首尾放宽（首 15%、尾 10%，原版默认）','ends'),('全部吸附到最近顶点（原 Ctrl+Shift）','vertex'),('不吸附（原 Ctrl）','none')]),('mode','方式','choice','slit',[('切缝','slit'),('只插入边（按边流、软边，原 Shift）','loop')]),('extend_ends','笔画端点在模型外时切到边界','bool',True),('remove_smaller','切成两块时删除较小一侧','bool',False),('clean_ngons','切口旁的多边面重排为四边面','bool',False)]
HELP['mesh.slit_edges']='选择一个模型，输入一串世界坐标。工具沿各点连线在模型上寻找经过的边并插入切割边；缝隙宽度大于 0 时把新边拆开，两侧各移开一半宽度，形成面板缝。吸附方式对应原版修饰键：默认 2%，“首尾放宽”为原版无修饰键时的规则，“全部吸附到顶点”对应 Ctrl+Shift，“不吸附”对应 Ctrl；“只插入边”对应 Shift，按边流插入软边且不拆开。笔画端点在模型外时切到边界边。切成两块时可删除面数较少的一侧，并可把切口旁的多边面重排为四边面。视图中拖动绘制请使用“切缝绘制工具”。'
SOURCES['mesh.slit_edges']='DMC_DrawSlitEdgeCtx（作者署名缺失，日文注释，无许可声明）。本工程按行为独立实现，拆分为可验证的纯函数与视图工具。'
FORMS['mesh.slit_draw_tool']=[('gap','缝隙宽度（0 只切边）','float',0.,0.,1000.),('snap','吸附','choice','ends',[('边长 2% 内吸附到顶点','near'),('首尾放宽（首 15%、尾 10%，原版默认）','ends'),('全部吸附到最近顶点','vertex'),('不吸附','none')]),('remove_smaller','切成两块时删除较小一侧','bool',False),('clean_ngons','切口旁的多边面重排为四边面','bool',False)]
HELP['mesh.slit_draw_tool']='选择一个模型后启用。在视图中按住拖动画线，松开时沿笔画切边（调用“沿点切缝”），每一笔为一次撤销。笔画可以从模型外开始或结束，此时切到边界。松开时按住 Ctrl+Shift 吸附到顶点，按住 Ctrl 不吸附，按住 Shift 只按边流插入边而不拆开。按 Q 退出。'
SOURCES['mesh.slit_draw_tool']='DMC_DrawSlitEdgeCtx（作者署名缺失，日文注释，无许可声明）。本工程按行为独立实现，拆分为可验证的纯函数与视图工具。'
FORMS['uv.shell_move']=[('direction','方向','choice','up',[('上（+V）','up'),('下（-V）','down'),('左（-U）','left'),('右（+U）','right')]),('amount','距离','text','1','小数或分数，例如 0.25 或 1/3')]
HELP['uv.shell_move']='选择 UV、面或模型后执行，包含所选内容的每个 UV 壳整体向指定方向移动固定距离。距离可以写成小数，也可以写成分数（例如 1/3 表示贴图宽度的三分之一），适合在 UDIM 或图集槽位之间搬动 UV 壳。'
SOURCES['uv.shell_move']='Ari（cgjishu.net）· AriTools AriUVFit.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.export_reference_plane']=[('rect','追加参考范围','text','','每 4 个数一组：U最小 V最小 U最大 V最大，可写多组；可留空'),('name','平面名称','text','AriUVFitSavePlane','新模型的名称')]
HELP['uv.export_reference_plane']='把参考范围保存成一个模型：每个范围生成一个四边面，面的 UV 就是这个范围，顶点放在 (U, 0, -V)，在视图中与 UV 布局一致。参考范围取自所选 UV（或面）所在的每个 UV 壳的包围框（重复的范围只保留一个），也可以在追加参考范围中直接填写。之后选择这个模型的面，就可以作为“UV 壳适配到参考范围”的参考 UV，便于在场景中保存和共享图集槽位。'
SOURCES['uv.export_reference_plane']='Ari（cgjishu.net）· AriTools AriUVFit.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['uv.symmetry']=[('action','操作','choice','check',[('检查：选中不对称的 UV','check'),('把中心范围内的 UV 吸附到中心线','centre'),('按距离：移到对侧的镜像位置','distance'),('按拓扑：从对称的相邻 UV 向外修正','topology'),('按模型顶点：参照左右对应的顶点镜像 UV','from_vertices')]),('uv_axis','对称方向','choice','u',[('左右对称（中心线 U = 常数）','u'),('上下对称（中心线 V = 常数）','v')]),('centre','中心线位置','optional_number','','留空时取所选 UV 包围框的中点'),('keep','固定侧','choice','plus',[('正方向一侧不动','plus'),('负方向一侧不动','minus')]),('tolerance','对称判断容差','float',.0001,0.,1.),('move_tolerance','按距离修正的移动范围','float',.001,0.,10.),('centre_tolerance','中心吸附范围','float',.001,0.,10.),('steps','按拓扑修正的最大圈数','int',10,1,1000),('axis','模型对称轴','choice','X',[('X','X'),('Y','Y'),('Z','Z')]),('vertex_tolerance','顶点对应容差','float',.001,0.,1000.)]
HELP['uv.symmetry']='选择 UV、面或模型后执行，以一条 U 或 V 中心线检查 UV 是否左右（上下）对称：一侧的 UV 镜像后在容差内恰好对应另一侧的一个 UV 即为对称。检查只选中不对称的 UV。吸附把中心范围内的 UV 移到中心线上。按距离修正把移动范围内只有一个对应点的 UV 移到固定侧对应点的精确镜像位置。按拓扑修正从已经对称的相邻 UV 出发，逐圈把另一侧唯一的不对称 UV 移到镜像位置，适合偏差较大的情况。按模型顶点修正用模型在物体空间（以缩放轴心为中心）的左右对应顶点找对应关系，对侧顶点只有一个 UV 时把它移到镜像位置。修正后选中仍然不对称的 UV。'
SOURCES['uv.symmetry']='Ari（cgjishu.net）· AriTools AriSymmetryChecker.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['mesh.select_irregular_quads']=[('kind','检查内容','choice','wide',[('有广角或凹角的四边面','wide'),('不平面的四边面（沿对角线折起）','nonplanar'),('凹四边面','concave')]),('wide_angle','广角阈值（度）','float',160.,1.,179.),('planar_angle','不平面阈值（度）','float',50.,0.,89.)]
HELP['mesh.select_irregular_quads']='选择模型或面后执行，在物体空间中逐个检查四边面并选中结果。广角：某个角大于阈值，或者是凹角。不平面：把四边面沿任一条对角线分成两半，两半之间的夹角偏离平面超过阈值（且不是凹面）。凹四边面：沿对角线的两个顶点在同一侧。三角面和多边面不参与检查。'
SOURCES['mesh.select_irregular_quads']='Ari（cgjishu.net）· AriTools AriPolygonCounter.mel（MEL 头部只有作者署名，无许可声明）。本工程按读取到的行为独立实现，未复制代码。'
FORMS['rig.face_lips']=[('upper','上唇边线','components','','载入上唇的一段边线或一条曲线；上下唇都留空时使用所选的一圈嘴唇环形边或两条曲线'),('lower','下唇边线','components','','载入下唇的一段边线或一条曲线'),('jaw','下颌跟随节点','source','','例如 rig.face_jaw 生成的 Jaw_JNT；可留空'),('upper_jaw','上颌跟随节点','source','','例如 JawUp_JNT；可留空'),('joint_count','每条嘴唇关节数','int',13,3,100),('drive_range','嘴型驱动范围','float',10.,.001,1000.),('shape_height','嘴型高度单位（0 为嘴宽的一半）','float',0.,0.,1000000.),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Lip','')]
HELP['rig.face_lips']='角色朝向 +Z、Y 轴向上。选择一圈嘴唇环形边（在最左、最右点分为上下唇），或在表单中分别载入上下唇边线（也可以是曲线）。工具在每条嘴唇上取 7 个驱动点（嘴角两唇共用），生成两条驱动曲线和一条翻唇方向曲线，沿曲线生成关节（上唇含两个嘴角，下唇只含中间部分）。控制器：Main 移动整张嘴；左右嘴角控制器（带 zip 闭唇和 jawFollow 下颌跟随属性，靠近嘴角的两个点按位置衰减跟随）；每个中间点一个次级控制器；嘴型面板（Shape 中心、Up、Dn、Lf、Rt 五个控制器）按原插件的驱动关系驱动 24 个嘴型，权重显示在 <前缀>_Shapes 上。驱动值默认 ±10 对应权重 1，可在 Shape_CTRL 的 driveRange 属性中修改；嘴型的偏移值写在各驱动点的 blendWeighted 节点上。载入 rig.face_jaw 的 Jaw_JNT 与 JawUp_JNT 时，下唇跟随下颌，上唇跟随上颌，嘴角按 jawFollow 混合。'
SOURCES['rig.face_lips']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与预设权重表，不依赖原插件的固定节点名。对应 lip.py 112-247 行（嘴角、闭唇、下颌跟随）与 311-606 行（24 个嘴型及其驱动值）。'
FORMS['rig.face_eyelids']=[('upper','上眼睑边线','components','','载入上眼睑的一段边线或一条曲线；上下都留空时使用所选的一圈眼睑环形边'),('lower','下眼睑边线','components','',''),('eye','眼球','source','','眼球模型（取包围盒中心）或表示眼球中心的变换节点'),('eye_joint','眼球关节（跟随眼球转动）','source','','例如 rig.eye_aim 的 Eye_L_JNT；可留空'),('joint_count','每条眼睑关节数','int',7,1,100),('blink_height','闭眼线位置（上眼睑行程比例）','float',.7,0.,1.),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Eyelid','')]
HELP['rig.face_eyelids']='角色朝向 +Z。选择一只眼睛的一圈眼睑环形边（或分别载入上下眼睑边线），并载入眼球。每个上下对应点各生成一个绕眼球中心旋转的关节，眼睑点沿眼球表面移动。主控制器 <前缀>_L_CTRL（或 _R_）带 blink（0 到 1）与 blinkHeight（上眼睑在闭合行程中的比例）属性；上下眼睑各有 In、Md、Ot 三个只能上下移动的控制器，按位置插值影响各关节。上下眼睑重叠时各退回一半（碰撞）。载入眼球关节时，眼睑按 eyeFollow 属性（默认 0.3）跟随眼球上下转动。同时生成随关节移动的上下眼睑曲线（模板显示），可作为线变形器或参考。'
SOURCES['rig.face_eyelids']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与预设权重表，不依赖原插件的固定节点名。对应 eye.py 44-320 行（眼睑曲面、控制器、上下碰撞）与 489-505 行（眼睑跟随眼球）；原版的放样曲面改为绕眼球中心旋转。'
FORMS['rig.face_cheeks']=[('jaw','下颌跟随节点','source','','可留空'),('upper_jaw','上颌跟随节点','source','','可留空；两者都载入时跟随两者的平均'),('lip_rig','嘴唇绑定前缀','text','','rig.face_lips 的名称前缀（如 Lip）；填写后控制器跟随同侧嘴角并按嘴角位移鼓起'),('mirror','镜像到另一侧','bool',True),('follow','嘴角跟随默认值','float',.5,0.,1.),('volume','嘴角体积默认值','float',.2,0.,10.),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Cheek','')]
HELP['rig.face_cheeks']='选择脸颊上的顶点（每个顶点一个控制器，沿顶点法线朝外）或定位器（朝外方向取 X 方向），可以同时选择多个位置（例如鼓腮点和脸颊上、中、下点）。勾选镜像时自动在 X 对称位置补齐另一侧。每个位置生成控制器和关节：控制器的平移、旋转直接驱动关节，puff 属性（0 到 10）沿法线鼓起。填写嘴唇绑定前缀时，控制器另有 follow（跟随同侧嘴角位移的比例）与 volume（按嘴角位移距离向外鼓起）属性。载入下颌、上颌节点时整体跟随。'
SOURCES['rig.face_cheeks']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与预设权重表，不依赖原插件的固定节点名。对应 jaw.py 45-79 行（鼓腮）、bulge.py 38-128 行（嘴角跟随与体积）和 check.py 78-133 行（脸颊控制）。'
FORMS['rig.face_tongue']=[('count','关节数','int',6,2,100),('jaw','下颌跟随节点','source','','例如 Jaw_JNT；可留空'),('center','关节放在中线（X=0）','bool',True),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Tongue','')]
HELP['rig.face_tongue']='选择舌头中线上的一段边线、一到两条曲线（两条时取上下轮廓的中线），或按舌根到舌尖的顺序选择两个以上定位器。工具沿引导均匀生成关节链（X 轴指向下一节，Y 轴向上），每节一个 FK 控制器（逐级嵌套）。使用边线或曲线时，舌根取 Z 较小（靠后）的一端。载入下颌节点时舌根跟随下颌。'
SOURCES['rig.face_tongue']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与预设权重表，不依赖原插件的固定节点名。对应 jaw.py 82-125 行。'
FORMS['rig.face_teeth']=[('upper','上牙引导','components','','上牙上的点、边、面或一个定位器，取平均位置'),('lower','下牙引导','components','',''),('upper_jaw','上颌跟随节点','source','','例如 JawUp_JNT；可留空'),('jaw','下颌跟随节点','source','','例如 Jaw_JNT；可留空'),('size','控制器大小比例','float',1.,.01,100.),('prefix','名称前缀','text','Teeth','')]
HELP['rig.face_teeth']='在表单中载入上牙、下牙引导（可只载入其中一个），或按顺序选择上牙、下牙两个定位器。每处生成一个扁平方框控制器和一个关节（父子约束），控制器组分别跟随上颌和下颌节点。'
SOURCES['rig.face_teeth']='萌芽神级表情插件（MST_DATA/scripts/face，17 个 Python 2 / pymel 文件，无作者与许可声明）。本工程只取其中通用的部件独立实现，不复制代码与预设权重表，不依赖原插件的固定节点名。对应 jaw.py 8-27 行与 176-177 行。'
FORMS['mesh.hard_bevel_live']=[('action','操作','choice','create',[('建立实时倒角','create'),('烘焙（保留结果，删除源模型）','bake'),('移除实时倒角','remove')]),('offset','倒角距离','float',0.15,0.,1000.),('segments','段数','int',1,1,100),('mitering','斜接方式','choice','auto',[('自动','auto'),('均匀','uniform'),('面片','patch'),('径向','radial'),('无','none')]),('chamfer','倒角（关闭时为物理折痕）','bool',True)]
HELP['mesh.hard_bevel_live']='选择模型后“建立”：原模型变为线框显示的源模型，旁边生成 <名称>_hbLive 结果。结果由 polyBevel3 的“只倒角硬边”过滤（filterHardEdges）实时计算，之后在源模型上挤出、加线、切换软硬边，结果都会自动更新；源模型上的 hOffset、hDivisions、hMitering 属性驱动倒角。“烘焙”删除倒角历史和源模型，结果改用源模型的名称和父级；“移除”删除结果并恢复源模型显示。可选择源模型或结果执行烘焙和移除。'
SOURCES['mesh.hard_bevel_live']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。 原版依赖插件节点 CpHeIds，本工程改用 Maya 2025 polyBevel3 自带的硬边过滤，不加载插件。'
FORMS['mesh.bake_history_node']=[('node','历史节点','text','','填写节点名（多个用空格分隔），例如 polyCBoolOp1；留空时使用当前选择中的非 DAG 节点')]
HELP['mesh.bake_history_node']='把指定历史节点及其上游全部烘焙为模型下的一个中间形状，节点之后的历史（例如后加的平滑、倒角）保留并继续可调。常用于固定布尔结果而不丢失后续操作。节点没有直接连接到下游模型数据时拒绝执行，此时直接删除历史即可。'
SOURCES['mesh.bake_history_node']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.clear_custom_attrs']=[]
HELP['mesh.clear_custom_attrs']='删除所选物体（选择组件时为其所属物体）上的全部用户自定义属性，例如硬边倒角、镜像、细分工具添加的控制属性。连接到这些属性的驱动关系随之断开，节点本身的数值保持不变。锁定的属性跳过并在结果中列出。'
SOURCES['mesh.clear_custom_attrs']='Baidhir Hidair · CreasePlus（MEL 版 2017 与 Python 2.8 版；文件头写明“不得修改、不得分发”，附 EULA，无开放许可）。本工程按行为独立实现，未复制代码。'
FORMS['mesh.cutter_draw']=[('points','坐标','text','','x y z; x y z; ... 矩形与棱柱为两个点，多边形至少三个点'),('shape','形状','choice','rectangle',[('矩形（两个角点）','rectangle'),('正多边形棱柱（中心与边缘点）','prism'),('多边形（各点为轮廓）','polygon')]),('sides','棱柱边数','int',6,3,64),('rotation','棱柱旋转（度）','float',0.,-360.,360.),('depth','深度（占模型平均边长的比例）','float',0.3,0.001,10.),('grid_divisions','网格分段（0 为不吸附）','int',20,0,1000),('normal','绘制平面','choice','surface',[('结果模型表面（第一个点处的法线）','surface'),('垂直于 X 轴','x'),('垂直于 Y 轴','y'),('垂直于 Z 轴','z')]),('operation','切割方式','choice','subtract',[('减去','subtract'),('合并','union'),('后切（合并之后再减去）','cut')])]
HELP['mesh.cutter_draw']='选择切割栈（基础模型、结果或切割模型）后执行。坐标投影到绘制平面上，按网格吸附（间距 = 模型平均边长 / 网格分段），生成以平面为中心、向两侧各延伸一半深度的棱柱切割模型，并按所选方式接入切割栈。表面平面取结果模型上离第一个点最近处的法线；轴向平面以包围盒中心为网格原点。视图中拖动绘制请使用“切割模型绘制工具”。'
SOURCES['mesh.cutter_draw']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 goPressCutter 的多边柱切割体与 makeDrawBlock 的网格绘制块。'
FORMS['mesh.cutter_draw_tool']=[('shape','形状','choice','rectangle',[('矩形（拖出对角）','rectangle'),('正多边形棱柱（拖出半径，按住 Shift 旋转）','prism'),('多边形（按拖动路径）','polygon')]),('sides','棱柱边数','int',6,3,64),('depth','深度（占模型平均边长的比例）','float',0.3,0.001,10.),('grid_divisions','网格分段（0 为不吸附）','int',20,0,1000),('plane','绘制平面','choice','surface',[('按下处的模型表面','surface'),('朝向摄像机的包围盒面','camera')]),('operation','切割方式','choice','subtract',[('减去','subtract'),('合并','union'),('后切（合并之后再减去）','cut')])]
HELP['mesh.cutter_draw_tool']='选择切割栈后启用。在视图中按下确定绘制平面（模型表面或朝向摄像机的包围盒面），拖动确定矩形对角、棱柱半径或多边形路径，松开时调用“按坐标绘制切割模型”生成切割模型并吸附网格，每个切割模型为一次撤销。按 Q 退出。mayapy 中拒绝启动。'
SOURCES['mesh.cutter_draw_tool']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 goPressCutter/onDragCutter 与 goPressDraw/snapGridCamera 视图交互。'
FORMS['mesh.cutter_align']=[('mode','方式','choice','to_last_selected',[('对齐到最后选择的物体','to_last_selected'),('对齐到最新的切割模型','to_newest'),('吸附到基础模型包围盒网格点','to_base_grid'),('沿最大分布方向均匀排列','distribute')]),('axes','移动的轴向','choice','xyz',[('XYZ','xyz'),('X','x'),('Y','y'),('Z','z'),('XY','xy'),('XZ','xz'),('YZ','yz')]),('divisions','包围盒网格分段','int',2,1,100)]
HELP['mesh.cutter_align']='按枢轴对齐切割模型：移动到最后选择物体的位置；移动到切割栈中未选择的最新切割模型；吸附到基础模型局部包围盒表面的网格点（分段越多点越密）；或在两端物体之间均匀排列并插值旋转。轴向用于只移动部分世界轴。'
SOURCES['mesh.cutter_align']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 alignSelCutter、alignLastCutter、alignCutterToBase、evenObjLineUp。'
FORMS['mesh.cutter_gap']=[('action','操作','choice','add',[('添加面板缝','add'),('移除面板缝','remove')]),('gap','缝隙宽度','float',0.05,0.0001,1000.),('cap','保留端面（关闭时只用侧壁切缝）','bool',True)]
HELP['mesh.cutter_gap']='把切割模型变成指定厚度的薄壳，减去时在模型上切出面板缝而不是挖空。厚度由物体上的 hsPanelGap 属性控制（除以 scaleX），之后可在通道盒调整。关闭“保留端面”时先删除端面（多边面，或沿绘制方向的两个面），只切出侧壁的缝；移除时会补回端面。'
SOURCES['mesh.cutter_gap']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 makeGap/removeGap 与 speedCut+ 的 makeSelPanel/makeSelPanelNoCap/removePanel。'
FORMS['mesh.cutter_scrape']=[('depth','刮削深度','float',0.05,0.0001,1000.)]
HELP['mesh.cutter_scrape']='选择切割栈中的切割模型。工具用当前结果模型内缩指定深度后的实体去掉切割模型的内部，得到只覆盖表面一层的新减去切割模型 <名称>_scrape，原切割模型断开并隐藏。效果是把切割模型范围内的表面整体压低一层。结果为静态模型，修改深度请撤销后重做。'
SOURCES['mesh.cutter_scrape']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 scrapeCutter。'
FORMS['mesh.cutter_combine']=[]
HELP['mesh.cutter_combine']='选择同一切割栈中两个以上、切割方式相同的切割模型，并集为一个切割模型（沿用第一个的名称）并重新接入切割栈。方式不同时拒绝执行。'
SOURCES['mesh.cutter_combine']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 combineSelCutters。'
FORMS['mesh.cutter_retarget']=[]
HELP['mesh.cutter_retarget']='选择切割栈（基础模型、结果或切割模型）和一个不属于任何切割栈的新模型。全部切割模型改为作用在新模型上：新模型隐藏，原基础模型恢复显示，结果模型和切割模型组保持不变。'
SOURCES['mesh.cutter_retarget']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应 reTarget。'
FORMS['mesh.cutter_bevel_bake']=[('offset','倒角距离','float',0.05,0.0001,1000.),('segments','段数','int',3,1,100),('mitering','斜接方式','choice','uniform',[('自动','auto'),('均匀','uniform'),('面片','patch'),('径向','radial'),('无','none')]),('support','支撑边距离（0 为不加）','float',0.,0.,1000.),('small_ratio','小切割模型阈值（占基础包围盒体积的比例）','float',0.01,0.,0.99)]
HELP['mesh.cutter_bevel_bake']='选择切割栈执行。包围盒体积小于阈值的切割模型、面板缝切割模型以及与切割栈一起选择的切割模型放到倒角之后；其余切割模型先布尔，再整理拓扑（三角化后转四边面、删除共面边与二价顶点），可选插入支撑边，然后对全部硬边倒角，最后布尔剩余切割模型。输出世界层级的新模型 <名称>_bevelled，切割栈组隐藏，撤销可恢复。'
SOURCES['mesh.cutter_bevel_bake']='Joe Wu（im3djoe.com）· speedCut 1.62 / speedCut+ 1.0.2 汉化版（无许可声明）。本工程按行为独立实现，未复制代码。 对应倒角管理器（jwSpeedCutBevelMangerSetup、cutUpdate、bevelPreviewLockFace、addPreBevelEdge、boolPreNonBevel、publishFinal）。'
FORMS['mesh.corner_45']=[('direction','方向','choice','positive',[('正向','positive'),('反向','negative')])]
HELP['mesh.corner_45']='在一个模型上选择一条轴边和要倾斜的面（多组件选择）。面上不在轴边上的顶点按到轴边端点的距离抬起，使这些面与原平面成 45 度；反向时朝另一侧。'
SOURCES['mesh.corner_45']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 corner45。'
FORMS['mesh.edge_extend']=[('merge_distance','新顶点焊接距离','float',0.01,0.,1000.)]
HELP['mesh.edge_extend']='选择一个边界拐角顶点：用它的两条边界边补出一个平行四边形面，新顶点在焊接距离内会与已有顶点合并。选择一条边界边：桥接它两端相邻的两条边界边。'
SOURCES['mesh.edge_extend']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 edgeExtend。'
FORMS['mesh.special_connect']=[('mode','方式','choice','corner',[('拐角连接（转角处改为四边面）','corner'),('收尾连接（六边面分为三个四边面）','end'),('沿边环连接两条边','ring'),('顶点连到边上的投影点','vertex_to_edge'),('顶点连到目标顶点','to_vertex')]),('target','目标顶点','components','','“顶点连到目标顶点”时载入一个目标顶点')]
HELP['mesh.special_connect']='拐角连接：连接所选边或顶点，并把连线切过的拐角（三角面加五边面）重建为三个四边面。收尾连接：选择一条边，旁边的六边面在中心加点分为三个四边面，用于结束一条边环。沿边环连接：选择两条边，同一面上直接连接，否则沿两者之间的边环逐面连接。顶点到边：选择一个顶点和一条边，在顶点投影处切开边并连接。连到目标顶点：载入目标顶点后选择其他顶点，各自与目标连接。新边均为软边。'
SOURCES['mesh.special_connect']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 cornerConnect/connectCorner、endConnect、distConnect、vertexToEdge、connectToVertex。'
FORMS['mesh.cut_and_stitch']=[('source_edges','原始边链（较密）','components','','选择较密的一侧边链后点“载入选择”'),('threshold','投影距离阈值','float',0.1,0.0001,1000.),('weld','同一模型时焊接顶点','bool',True)]
HELP['mesh.cut_and_stitch']='先载入较密的一侧边链，再选择较疏一侧要缝合的边。原始边链的顶点投影到所选边上（距离在阈值内且落在两端之间），所选边在这些位置切开，新顶点移到对应顶点上；两侧属于同一模型时再焊接。'
SOURCES['mesh.cut_and_stitch']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 cutAndStitch。'
FORMS['mesh.view_planar']=[('direction','压平方向','choice','camera',[('摄像机视线方向','camera'),('X 轴','x'),('Y 轴','y'),('Z 轴','z')]),('camera','摄像机（留空为当前视图）','text','','摄像机名称；无界面时默认 persp')]
HELP['mesh.view_planar']='把所选顶点、边或面的顶点压到经过其中心、垂直于视线（或所选世界轴）的平面上。'
SOURCES['mesh.view_planar']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 viewPlanar。'
FORMS['mesh.topology_select']=[('mode','方式','choice','uv_border',[('UV 接缝与边界边','uv_border'),('两个面之间的矩形区域','face_rect'),('两个顶点之间的最短边路径','shortest_path')])]
HELP['mesh.topology_select']='UV 接缝：选择模型后选中全部 UV 接缝边和模型边界边。矩形区域：在四边面网格上选择两个对角的面，选中两者之间的矩形面区域。最短路径：选择两个顶点，选中连接它们的最短边路径。'
SOURCES['mesh.topology_select']='Srivignesh · NitroPoly 2.0（无许可声明）。本工程按行为独立实现，未复制代码。 对应 uvEdge、faceBorderSel、pointTopoint。'
