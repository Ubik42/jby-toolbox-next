"""Tool declarations only; implementations are imported when a tool runs.

Each row: tool id, Chinese label, category, entry (module:function under
ubik_maya_tools), and the source ids in reports/source-audit/tool-catalog.json.
"""
from .registry import ToolRegistry, ToolSpec

TOOLS = (
    # features.general
    ('controller.color', '控制器索引颜色', '控制器', 'features.general:set_controller_color', ('7729a8c0f17e', 'c40979e6dfe2', '36640bee7f95')),
    ('controller.select_children', '选择子控制器', '控制器', 'features.general:select_child_controllers', ('b42b68baedef',)),
    ('attribute.reset', '恢复属性默认值', '属性', 'features.general:reset_attributes', ('b782c1919eb8',)),
    ('controller.scale_shape', '缩放控制器形状', '控制器', 'features.general:scale_controller_shapes', ('bf9827947146',)),
    ('node.lock', '节点锁定与解锁', '场景', 'features.general:set_node_locked', ('c5a1cbb5e19a',)),
    ('joint.display', '关节显示模式', '骨骼', 'features.general:set_joint_display', ('8f6eb45d35aa',)),
    ('attribute.add_numeric', '添加数值属性', '属性', 'features.general:add_numeric_attributes', ('4e74640d19a3',)),
    ('attribute.connect', '连接数值属性', '属性', 'features.general:connect_attributes', ('09dc98e59918',)),
    # features.rig_helpers
    ('rig.ik_control', '创建 IK 控制器', '绑定', 'features.rig_helpers:create_ik_controls', ('489ec9201e93',)),
    ('rig.single_ik', '单段双控制器 IK', '绑定', 'features.rig_helpers:create_single_ik', ('166f0f92fb80',)),
    ('rig.distribute_rotation', '整合控制器旋转', '绑定', 'features.rig_helpers:distribute_rotation', ('0770a86c8486',)),
    ('rig.distribute_scale', '整合控制器缩放', '绑定', 'features.rig_helpers:distribute_scale', ('81bd7cc4cb43',)),
    ('joint.twist', '次级扭曲关节', '骨骼', 'features.rig_helpers:create_twist_joints', ('9aab3e8eaa16',)),
    # features.attribute_batch
    ('attribute.batch_scalar', '批量设置单值属性', '属性', 'features.attribute_batch:edit_scalar_attributes', ('f3d4b673c2c3',)),
    ('attribute.batch_vector', '批量设置二元与三元属性', '属性', 'features.attribute_batch:edit_vector_attribute', ('f3d4b673c2c3',)),
    ('attribute.clone_connect', '复制并连接控制器属性', '属性', 'features.attribute_batch:clone_connect_attributes', ('9e5d5e3516a9',)),
    # features.rename
    ('name.rename', '批量重命名', '名称', 'features.rename:rename_nodes', ('70aa1130e5e9', '47347b6fa191')),
    ('name.select', '按名称选择', '名称', 'features.rename:select_by_name', ('70aa1130e5e9',)),
    # features.controllers
    ('controller.replace_shape', '替换控制器形状', '控制器', 'features.controllers:replace_controller_shapes', ('3df506b0afb6',)),
    # features.fk
    ('rig.fk', '创建 FK 控制器', '绑定', 'features.fk:create_fk_controls', ('9d26ef39282c',)),
    # features.fk_skin
    ('rig.fk_skin', 'FK 单关节蒙皮绑定', '绑定', 'features.fk_skin:create_fk_skin_rig', ('ff5c04928bf5',)),
    # features.joints
    ('joint.insert', '骨骼均匀插段', '骨骼', 'features.joints:insert_joints', ('cf4b75d53fdc',)),
    ('joint.mirror', '镜像骨骼', '骨骼', 'features.joints:mirror_joints', ('9b0d2c638b43',)),
    ('joint.from_curve', '曲线生成骨骼', '骨骼', 'features.joints:joints_from_curve', ('426b7d6e22ea',)),
    ('curve.rebuild_joints', '重建骨骼曲线', '骨骼', 'features.joints:rebuild_joint_curve', ('426b7d6e22ea', '6eee680f3809')),
    # features.attachments
    ('attachment.rivet', 'Rivet 表面附着', '附着', 'features.attachments:create_rivet', ('b0cf50ccb9e2',)),
    ('attachment.tracking_joints', '表面跟踪骨骼', '附着', 'features.attachments:tracking_joints', ('6ad59aa3b024',)),
    ('attachment.follicle', '毛囊附着物体', '附着', 'features.attachments:attach_follicles', ('7c6134ff2415',)),
    # features.skinning
    ('skin.copy', '批量复制蒙皮权重', '蒙皮', 'features.skinning:copy_skin_weights', ('917316625e67', '974df7fe071b', '0a1a7d0bac1e', '47347b6fa191')),
    # features.bezier_weights
    ('skin.bezier', 'Bezier 权重解算', '蒙皮', 'features.bezier_weights:apply_bezier_weights', ('53a239f9588f',)),
    # features.deformers
    ('cluster.falloff', '簇距离衰减权重', '变形器', 'features.deformers:edit_cluster_falloff', ('2f0d19ae39b4',)),
    ('cluster.mirror', '镜像簇权重', '变形器', 'features.deformers:mirror_cluster_weights', ('2ba4eb41a84b',)),
    ('cluster.copy', '拷贝簇权重', '变形器', 'features.deformers:copy_cluster_weights', ('aad16d661ee9',)),
    # host.drawing
    ('joint.draw', '绘制关节链', '骨骼', 'host.drawing:DrawJointSession', ('0e364c97a9b3',)),
    # host.painting
    ('cluster.paint', '绘制簇权重', '变形器', 'host.painting:paint_cluster_weights', ('f7c7081b728c',)),
    ('wire.paint', '绘制线变形权重', '变形器', 'host.painting:paint_wire_weights', ('21ba5372b843', '90a1fc724f91')),
    # features.ikfk
    ('rig.ikfk', '创建 IK/FK 绑定', '绑定', 'features.ikfk:create_ikfk_rig', ('19444dde1c35',)),
    # host.ikfk_tools
    ('rig.ikfk_match', '配置 IK/FK 无缝匹配', '绑定', 'host.ikfk_tools:configure_matching', ('71ffda1573ce',)),
    # features.ikfk_match
    ('rig.ikfk_switch', '匹配并切换 IK/FK', '绑定', 'features.ikfk_match:switch_ikfk', ('71ffda1573ce',)),
    # features.segment_ik
    ('rig.segment_ik', '创建分段拉伸 IK', '绑定', 'features.segment_ik:create_segment_ik', ('126de9243de7',)),
    # features.spline_ik
    ('rig.spline_ik', '创建样条 IK/FK', '绑定', 'features.spline_ik:create_spline_ik', ('cef1ed70b33a',)),
    ('rig.simple_spline_ik', '创建简单样条 IK', '绑定', 'features.spline_ik:create_simple_spline_ik', ('61009c187292',)),
    # features.spring_curves
    ('curve.spring_vertical', '创建竖直弹簧曲线', '曲线', 'features.spring_curves:create_vertical_spring', ('cc4edc9a8ce9',)),
    ('curve.spring_path', '创建沿路径弹簧曲线', '曲线', 'features.spring_curves:create_path_spring', ('cc4edc9a8ce9',)),
    ('curve.spring_freeze', '固定当前弹簧曲线', '曲线', 'features.spring_curves:freeze_springs', ('cc4edc9a8ce9',)),
    # features.deformer_rigs
    ('cluster.create_bound', '创建表面跟随簇', '变形器', 'features.deformer_rigs:create_bound_clusters', ('df55d5b8f4fa',)),
    ('cluster.refresh_bound', '更新簇控制器影响范围', '变形器', 'features.deformer_rigs:refresh_bound_cluster_weights', ('df55d5b8f4fa',)),
    ('cluster.reset_bound', '恢复簇控制器绑定姿态', '变形器', 'features.deformer_rigs:reset_bound_cluster_pose', ('df55d5b8f4fa',)),
    ('curve.cv_controls', '创建曲线点控制器', '变形器', 'features.deformer_rigs:create_curve_cv_controls', ('90a1fc724f91',)),
    ('wire.create_rig', '创建线变形控制器绑定', '变形器', 'features.deformer_rigs:create_wire_rig', ('90a1fc724f91',)),
    # features.softmods
    ('softmod.movable', '创建独立中心软修改', '变形器', 'features.softmods:create_movable_softmod', ('359c0896d133',)),
    ('softmod.surface', '创建表面投影软修改', '变形器', 'features.softmods:create_surface_softmods', ('e388a9b8993e',)),
    # features.variable_kinematics
    ('rig.variable_fk', '创建可变 FK 绑定', '绑定', 'features.variable_kinematics:create_variable_fk', ('fc248ab6bd43',)),
    ('rig.variable_ik', '创建可变 IK 绑定', '绑定', 'features.variable_kinematics:create_variable_ik', ('fc248ab6bd43',)),
    # features.overlap
    ('animation.overlap', '生成延迟跟随动画', '动画', 'features.overlap:bake_overlap', ('28ce93d905a6',)),
    ('animation.overlap_cleanup', '清理延迟跟随调试节点', '动画', 'features.overlap:cleanup_overlap', ('28ce93d905a6',)),
    # features.target_symmetry
    ('target.symmetry_map', '建立目标对称关系', '混合变形', 'features.target_symmetry:create_symmetry_map', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.check_symmetry', '检查目标模型对称', '混合变形', 'features.target_symmetry:check_target_symmetry', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.mirror_selection', '镜像目标顶点选择', '混合变形', 'features.target_symmetry:select_mirrored_vertices', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.select_moved', '选择目标改动顶点', '混合变形', 'features.target_symmetry:select_moved_vertices', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.mirror', '镜像目标形态', '混合变形', 'features.target_symmetry:mirror_target', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.flip', '翻转目标形态', '混合变形', 'features.target_symmetry:flip_target', ('3d9013aeefa7', 'df7cc0569966')),
    ('target.reset', '恢复目标基础形态', '混合变形', 'features.target_symmetry:reset_target', ('3d9013aeefa7', 'df7cc0569966')),
    # features.target_operations
    ('target.copy', '复制目标形态', '混合变形', 'features.target_operations:copy_target_shape', ('df7cc0569966',)),
    ('target.add', '相加目标形态', '混合变形', 'features.target_operations:add_target_shape', ('df7cc0569966',)),
    ('target.subtract', '相减目标形态', '混合变形', 'features.target_operations:subtract_target_shape', ('df7cc0569966',)),
    ('target.revert', '按比例恢复目标形态', '混合变形', 'features.target_operations:revert_target', ('df7cc0569966',)),
    ('target.revert_base', '设置替代恢复模型', '混合变形', 'features.target_operations:configure_revert_base', ('df7cc0569966',)),
    ('target.select_side', '选择目标一侧顶点', '混合变形', 'features.target_operations:select_target_side', ('df7cc0569966',)),
    # features.blend_divider
    ('target.division_guides', '创建目标分割平面', '混合变形', 'features.blend_divider:create_division_guides', ('f2b3a349bc73',)),
    ('target.divide', '生成局部混合变形目标', '混合变形', 'features.blend_divider:build_divided_targets', ('f2b3a349bc73',)),
    # features.corrective_shapes
    ('corrective.sculpt', '复制蒙皮雕刻模型', '混合变形', 'features.corrective_shapes:create_sculpt_duplicate', ('d637f4463cae',)),
    ('corrective.restore_pose', '恢复雕刻姿势', '混合变形', 'features.corrective_shapes:restore_sculpt_pose', ('d637f4463cae',)),
    ('corrective.generate', '生成蒙皮修型目标', '混合变形', 'features.corrective_shapes:generate_corrective', ('d637f4463cae',)),
    ('corrective.key', '设置修型驱动关键帧', '混合变形', 'features.corrective_shapes:set_corrective_key', ('d637f4463cae',)),
    ('corrective.weight', '设置无驱动修型权重', '混合变形', 'features.corrective_shapes:set_corrective_weight', ('d637f4463cae',)),
    # features.controller_library
    ('controller.create_library', '创建多层形状控制器', '控制器', 'features.controller_library:create_controllers', ('36640bee7f95',)),
    ('controller.preset_shape', '替换控制器预设形状', '控制器', 'features.controller_library:replace_preset_shapes', ('36640bee7f95',)),
    ('controller.transform_shape', '旋转缩放控制器形状', '控制器', 'features.controller_library:transform_preset_shapes', ('36640bee7f95',)),
    ('controller.add_pivots', '添加可移动控制器轴心', '控制器', 'features.controller_library:add_controller_pivots', ('36640bee7f95',)),
    ('controller.pivot_visibility', '设置控制器轴心显示', '控制器', 'features.controller_library:set_pivot_visibility', ('36640bee7f95',)),
    ('controller.add_joint', '添加控制器骨骼', '控制器', 'features.controller_library:add_controller_joints', ('36640bee7f95',)),
    ('controller.driver_group', '添加控制器驱动组', '控制器', 'features.controller_library:add_controller_driver_groups', ('36640bee7f95',)),
    ('controller.rotate_order', '修改控制器层级旋转顺序', '控制器', 'features.controller_library:set_controller_rotate_order', ('36640bee7f95',)),
    ('controller.offset_group', '为物体创建偏移组', '控制器', 'features.controller_library:group_controller_objects', ('36640bee7f95',)),
    ('controller.combine_shapes', '合并控制器曲线形状', '控制器', 'features.controller_library:combine_controller_shapes', ('36640bee7f95',)),
    ('controller.basic', '创建基础控制层级', '控制器', 'features.controller_library:create_basic_controls', ('36640bee7f95',)),
    ('controller.reference', '创建控制器参考定位器', '控制器', 'features.controller_library:create_controller_reference', ('36640bee7f95',)),
    # features.jt_controllers
    ('jt.create', '创建 JT 对象控制器', '控制器', 'features.jt_controllers:create_jt_controls', ('9ccd0726928f',)),
    ('jt.joints', '创建本地通道驱动骨骼', '控制器', 'features.jt_controllers:create_joints_under_controls', ('9ccd0726928f',)),
    ('jt.curve_joints', '创建沿曲线跟随骨骼', '控制器', 'features.jt_controllers:create_curve_joint_controls', ('9ccd0726928f',)),
    ('jt.connect', '连接控制器本地通道', '控制器', 'features.jt_controllers:connect_controller_channels', ('9ccd0726928f',)),
    ('jt.split_connect', '创建正负方向通道连接', '控制器', 'features.jt_controllers:split_controller_connection', ('9ccd0726928f',)),
    ('jt.follow_skin', '创建补偿模型表面跟随', '控制器', 'features.jt_controllers:follow_skin_compensated', ('9ccd0726928f',)),
    ('jt.color', '设置曲线与曲面控制器颜色', '控制器', 'features.jt_controllers:set_jt_shape_color', ('9ccd0726928f',)),
    ('jt.edit_start', '开始逐个编辑控制器', '控制器', 'features.jt_controllers:start_controller_edit', ('9ccd0726928f',)),
    ('jt.edit_step', '切换控制器形状编辑', '控制器', 'features.jt_controllers:step_controller_edit', ('9ccd0726928f',)),
    ('jt.edit_finish', '结束控制器形状编辑', '控制器', 'features.jt_controllers:finish_controller_edit', ('9ccd0726928f',)),
    # features.jt_ribbon
    ('jt.ribbon', '创建 JT Ribbon 绑定', '绑定', 'features.jt_ribbon:create_jt_ribbon', ('9ccd0726928f',)),
    # features.jt_mirror
    ('jt.mirror', '镜像 JT 整套绑定与权重', '绑定', 'features.jt_mirror:mirror_jt_rig', ('9ccd0726928f',)),
    # features.kk_controllers
    ('kk.create', '创建 KK 形状与定位控制器', '控制器', 'features.kk_controllers:create_kk_controller', ('b305c24b58c2',)),
    ('kk.read_channels', '读取控制器各轴锁定状态', '控制器', 'features.kk_controllers:read_kk_channels', ('b305c24b58c2',)),
    ('kk.set_channels', '设置控制器各轴锁定与隐藏', '控制器', 'features.kk_controllers:set_kk_channels', ('b305c24b58c2',)),
    ('kk.color', '设置控制器根组颜色', '控制器', 'features.kk_controllers:color_kk_roots', ('b305c24b58c2',)),
    ('kk.freeze', '冻结控制器并保留通道设置', '控制器', 'features.kk_controllers:freeze_kk_controllers', ('b305c24b58c2',)),
    ('kk.mirror', '镜像曲线控制器与分组', '控制器', 'features.kk_controllers:mirror_kk_controllers', ('b305c24b58c2',)),
    ('kk.slider', '创建二维或一维限制滑块', '控制器', 'features.kk_controllers:create_kk_slider', ('b305c24b58c2',)),
    ('kk.combine', '按世界轮廓合并控制器形状', '控制器', 'features.kk_controllers:combine_kk_shapes', ('b305c24b58c2',)),
    # features.mz_controllers
    ('mz.create', '创建 mz 形状与子控制器', '控制器', 'features.mz_controllers:create_mz_controller', ('64e2a8805552',)),
    ('mz.groups', '创建 mz 多层上层组', '控制器', 'features.mz_controllers:make_mz_groups', ('64e2a8805552',)),
    ('mz.mirror', '原位镜像并冻结 mz 控制器', '控制器', 'features.mz_controllers:mirror_mz_controllers', ('64e2a8805552',)),
    ('mz.color', '设置 mz 控制器根节点颜色', '控制器', 'features.mz_controllers:color_mz_controllers', ('64e2a8805552',)),
    ('mz.combine', '将多个控制器形状合并到末项', '控制器', 'features.mz_controllers:combine_mz_shapes', ('64e2a8805552',)),
    ('mz.center_pivot', '将 mz 控制器轴心移到中心', '控制器', 'features.mz_controllers:center_mz_pivots', ('64e2a8805552',)),
    ('mz.freeze', '解锁并冻结 mz 控制器', '控制器', 'features.mz_controllers:freeze_mz_controllers', ('64e2a8805552',)),
    ('mz.unlock', '解锁 mz 平移旋转缩放通道', '控制器', 'features.mz_controllers:unlock_mz_channels', ('64e2a8805552',)),
    # features.skin_editing
    ('weight.inspect', '查看逐顶点完整权重', '蒙皮', 'features.skin_editing:inspect_weights', ('47347b6fa191',)),
    ('weight.set', '设置或增减单骨骼权重', '蒙皮', 'features.skin_editing:set_weight', ('47347b6fa191',)),
    ('weight.normalize', '归一化所选顶点权重', '蒙皮', 'features.skin_editing:normalize_weights', ('47347b6fa191',)),
    ('weight.prune', '裁剪所选顶点小权重', '蒙皮', 'features.skin_editing:prune_weights', ('47347b6fa191',)),
    ('weight.swap', '交换两个骨骼的顶点权重', '蒙皮', 'features.skin_editing:swap_weights', ('47347b6fa191',)),
    ('weight.copy_vertex', '复制一个顶点的权重', '蒙皮', 'features.skin_editing:copy_vertex_weights', ('47347b6fa191',)),
    ('weight.paste_vertex', '粘贴场景剪贴板权重', '蒙皮', 'features.skin_editing:paste_vertex_weights', ('47347b6fa191',)),
    ('weight.check_count', '检查顶点影响骨骼数', '蒙皮', 'features.skin_editing:check_influence_count', ('47347b6fa191',)),
    # features.weight_files
    ('weight.export', '保存完整顶点权重文件', '蒙皮', 'features.weight_files:export_weights', ('47347b6fa191',)),
    ('weight.import', '按顶点编号导入权重文件', '蒙皮', 'features.weight_files:import_weights', ('47347b6fa191',)),
    ('weight.file_info', '查看权重文件中的模型和数值', '蒙皮', 'features.weight_files:inspect_weight_file', ('47347b6fa191',)),
    ('weight.convert_file', '将旧顶点权重文件转换为 JSON', '蒙皮', 'features.weight_files:convert_weight_file', ('47347b6fa191',)),
    # features.weight_selection
    ('weight.hold_sources', '记录最近复制的来源顶点', '蒙皮', 'features.weight_selection:hold_weight_sources', ('47347b6fa191',)),
    ('weight.nearest', '复制最近来源顶点的权重', '蒙皮', 'features.weight_selection:copy_nearest_weights', ('47347b6fa191',)),
    ('weight.clear_sources', '清除最近复制的来源记录', '蒙皮', 'features.weight_selection:clear_weight_sources', ('47347b6fa191',)),
    ('weight.select_vertices', '扩展收缩与波纹顶点选择', '蒙皮', 'features.weight_selection:select_weight_vertices', ('47347b6fa191',)),
    ('weight.select_influences', '选择蒙皮影响骨骼', '蒙皮', 'features.weight_selection:select_skin_influences', ('47347b6fa191',)),
    # features.skin_mirror
    ('weight.mirror', '按绑定姿态镜像全部或局部蒙皮', '蒙皮', 'features.skin_mirror:mirror_skin_weights', ('47347b6fa191',)),
    # features.skin_smoothing
    ('weight.smooth', '用原生笔刷平滑顶点权重', '蒙皮', 'features.skin_smoothing:smooth_skin_weights', ('47347b6fa191',)),
    # features.skin_rebinding
    ('weight.hold_rebind', '记录自动重新绑定骨骼', '蒙皮', 'features.skin_rebinding:hold_rebind_joints', ('47347b6fa191',)),
    ('weight.rebind', '按骨骼自动重新绑定所选顶点', '蒙皮', 'features.skin_rebinding:rebind_selected_weights', ('47347b6fa191',)),
    ('weight.clear_rebind', '清除自动重新绑定骨骼记录', '蒙皮', 'features.skin_rebinding:clear_rebind_joints', ('47347b6fa191',)),
    # features.weight_color_proxy
    ('weight.color_create', '创建实时权重颜色代理', '蒙皮', 'features.weight_color_proxy:create_weight_color_proxy', ('47347b6fa191',)),
    ('weight.color_update', '更新颜色代理的显示骨骼', '蒙皮', 'features.weight_color_proxy:update_weight_color_proxy', ('47347b6fa191',)),
    ('weight.color_clear', '清除权重颜色代理', '蒙皮', 'features.weight_color_proxy:clear_weight_color_proxy', ('47347b6fa191',)),
    # features.skin_lod
    ('weight.lod_add', '添加 LoD 移除骨骼', '蒙皮', 'features.skin_lod:add_lod_bones', ('47347b6fa191',)),
    ('weight.lod_receiver', '修改 LoD 接收骨骼', '蒙皮', 'features.skin_lod:set_lod_receiver', ('47347b6fa191',)),
    ('weight.lod_remove', '移除 LoD 映射条目', '蒙皮', 'features.skin_lod:remove_lod_bones', ('47347b6fa191',)),
    ('weight.lod_clear', '清除 LoD 来源与映射', '蒙皮', 'features.skin_lod:clear_lod_bones', ('47347b6fa191',)),
    ('weight.lod_inspect', '检查 LoD 骨骼映射', '蒙皮', 'features.skin_lod:inspect_lod_bones', ('47347b6fa191',)),
    ('weight.lod_save', '保存 LoD 骨骼映射', '蒙皮', 'features.skin_lod:save_lod_bones', ('47347b6fa191',)),
    ('weight.lod_load', '载入 LoD 骨骼映射', '蒙皮', 'features.skin_lod:load_lod_bones', ('47347b6fa191',)),
    ('weight.lod_apply', '按映射转移 LoD 蒙皮权重', '蒙皮', 'features.skin_lod:apply_lod_weights', ('47347b6fa191',)),
    # features.skin_presets
    ('skin.bind_hierarchy', '按整条骨架绑定模型', '蒙皮', 'features.skin_presets:bind_skin_hierarchy', ('47347b6fa191',)),
    ('skin.bind_source', '按来源模型绑定与复制蒙皮', '蒙皮', 'features.skin_presets:bind_skin_from_source', ('47347b6fa191',)),
    # features.skin_seams
    ('skin.seam_source', '记录接缝来源模型', '蒙皮', 'features.skin_seams:set_seam_source', ('47347b6fa191',)),
    ('skin.seam_add', '添加接缝目标模型', '蒙皮', 'features.skin_seams:add_seam_targets', ('47347b6fa191',)),
    ('skin.seam_remove', '移除接缝目标条目', '蒙皮', 'features.skin_seams:remove_seam_targets', ('47347b6fa191',)),
    ('skin.seam_clear', '清除接缝模型记录', '蒙皮', 'features.skin_seams:clear_seam_targets', ('47347b6fa191',)),
    ('skin.seam_inspect', '检查接缝来源与目标', '蒙皮', 'features.skin_seams:inspect_seam_targets', ('47347b6fa191',)),
    ('skin.seam_make', '批量绑定接缝模型', '蒙皮', 'features.skin_seams:make_seam_skin', ('47347b6fa191',)),
    # features.animation_capture
    ('animation.deformer_sequence', '变形模型转逐帧形状动画', '动画', 'features.animation_capture:deformer_sequence', ('47347b6fa191', '5022e79cff65')),
    ('animation.bake', '烘焙所选对象动画', '动画', 'features.animation_capture:bake_animation', ('47347b6fa191', '429adebfd36c')),
    # features.pose_clipboard
    ('pose.copy', '复制对象姿态', '动画', 'features.pose_clipboard:copy_pose', ('47347b6fa191', '429adebfd36c')),
    ('pose.paste', '粘贴对象姿态', '动画', 'features.pose_clipboard:paste_pose', ('47347b6fa191', '429adebfd36c')),
    ('pose.inspect', '检查姿态记录', '动画', 'features.pose_clipboard:inspect_pose', ('47347b6fa191',)),
    ('pose.clear', '清除姿态记录', '动画', 'features.pose_clipboard:clear_pose', ('47347b6fa191',)),
    ('pose.save', '保存姿态文件', '动画', 'features.pose_clipboard:save_pose', ('47347b6fa191',)),
    ('pose.load', '载入姿态文件', '动画', 'features.pose_clipboard:load_pose', ('47347b6fa191',)),
    # features.scene_preparation
    ('joint.scale_positions', '缩放骨骼本地位置', '场景', 'features.scene_preparation:scale_joint_positions', ('47347b6fa191',)),
    ('joint.inspect_custom', '检查骨骼自定义属性', '场景', 'features.scene_preparation:inspect_joint_attributes', ('47347b6fa191',)),
    ('joint.clear_custom', '清理骨骼自定义属性', '场景', 'features.scene_preparation:clear_joint_attributes', ('47347b6fa191',)),
    ('scene.inspect_unknown', '检查场景未知节点', '场景', 'features.scene_preparation:inspect_unknown_nodes', ('47347b6fa191',)),
    ('scene.remove_unknown', '删除场景未知节点', '场景', 'features.scene_preparation:remove_unknown_nodes', ('47347b6fa191',)),
    ('mesh.inspect_preparation', '检查模型整理条件', '场景', 'features.scene_preparation:inspect_mesh_preparation', ('47347b6fa191',)),
    ('mesh.prepare', '整理模型法线与历史', '场景', 'features.scene_preparation:prepare_meshes', ('47347b6fa191',)),
    ('scene.clean_unused_materials', '清理未使用材质网络', '场景', 'features.scene_preparation:clean_unused_materials', ('47347b6fa191',)),
    # features.workbench_shelf
    ('workbench.shelf', '安装查看或移除工具架快捷入口', '场景', 'features.workbench_shelf:manage_workbench_shelf', ('47347b6fa191', '429adebfd36c')),
    # features.skin_inspection
    ('weight.clean_unused', '清理模型零权重影响对象', '蒙皮', 'features.skin_inspection:clean_unused_influences', ('47347b6fa191',)),
    ('mesh.vertex_display', '设置模型顶点显示大小', '场景', 'features.skin_inspection:set_vertex_display', ('47347b6fa191',)),
    # features.spring_environment
    ('spring.wind', '创建弹簧风力对象', '动画', 'features.spring_environment:create_spring_wind', ('429adebfd36c', '47347b6fa191')),
    ('spring.capsules', '创建弹簧胶囊碰撞对象', '动画', 'features.spring_environment:create_spring_capsules', ('429adebfd36c', '47347b6fa191')),
    ('spring.plane', '创建弹簧碰撞平面', '动画', 'features.spring_environment:create_spring_plane', ('429adebfd36c', '47347b6fa191')),
    ('spring.environment', '检查弹簧风力与碰撞对象', '动画', 'features.spring_environment:inspect_spring_environment', ('429adebfd36c', '47347b6fa191')),
    ('spring.environment_remove', '移除弹簧风力与碰撞对象', '动画', 'features.spring_environment:remove_spring_environment', ('429adebfd36c', '47347b6fa191')),
    # features.spring_controllers
    ('spring.controller_bind', '创建控制器弹簧代理绑定', '动画', 'features.spring_controllers:bind_spring_controllers', ('429adebfd36c', '47347b6fa191')),
    ('spring.controller_inspect', '检查控制器弹簧代理绑定', '动画', 'features.spring_controllers:inspect_spring_controller_bindings', ('429adebfd36c', '47347b6fa191')),
    ('spring.controller_clear', '烘焙或恢复控制器并解除弹簧绑定', '动画', 'features.spring_controllers:clear_spring_controller_bindings', ('429adebfd36c', '47347b6fa191')),
    # features.spring_solver
    ('spring.bake', '计算并烘焙骨链弹簧动画', '动画', 'features.spring_solver:bake_spring_chain', ('429adebfd36c', '47347b6fa191')),
    # features.spring_poses
    ('spring.pose_reset', '清零骨骼姿态或拉直骨链', '动画', 'features.spring_poses:reset_spring_pose', ('429adebfd36c', '47347b6fa191')),
    ('spring.bind_pose', '恢复骨骼绑定姿态', '动画', 'features.spring_poses:restore_spring_bind_pose', ('429adebfd36c', '47347b6fa191')),
    # host.script_editor
    ('workbench.script_editor', '打开或停靠Maya脚本编辑器', '场景', 'host.script_editor:open_script_editor', ('429adebfd36c', '47347b6fa191')),
    # features.keyframe_offsets
    ('animation.offset_keys', '偏移动画时间或关键帧数值', '动画', 'features.keyframe_offsets:offset_keyframes', ('14e584c4840a',)),
    ('animation.infinity', '设置动画曲线前后延伸', '动画', 'features.keyframe_offsets:set_curve_infinity', ('14e584c4840a',)),
    ('animation.select_time_curves', '选择场景全部时间动画曲线', '动画', 'features.keyframe_offsets:select_time_curves', ('14e584c4840a',)),
    # host.graph_editor
    ('workbench.graph_editor', '打开曲线编辑器与延伸显示', '动画', 'host.graph_editor:show_graph_editor', ('14e584c4840a',)),
    # features.anchor_transform
    ('animation.anchor_transform', '固定脚步或对象的世界位置', '动画', 'features.anchor_transform:anchor_transforms', ('fb49bea0a26f',)),
    # features.space_switch
    ('animation.space_prepare', '准备控制器父级切换层级', '动画', 'features.space_switch:prepare_space_controls', ('4360df10e52e',)),
    ('animation.space_attach', '附着或切换控制器父级', '动画', 'features.space_switch:switch_parent_space', ('4360df10e52e',)),
    ('animation.space_detach', '解除控制器父级附着', '动画', 'features.space_switch:detach_parent_space', ('4360df10e52e',)),
    ('animation.space_inspect', '检查控制器父级与切换关键帧', '动画', 'features.space_switch:inspect_parent_space', ('4360df10e52e',)),
    ('animation.space_keys_select', '选择父级约束与补偿关键帧', '动画', 'features.space_switch:select_space_keys', ('4360df10e52e',)),
    ('animation.space_key_jump', '跳转父级切换关键帧', '动画', 'features.space_switch:navigate_space_key', ('4360df10e52e',)),
    ('animation.space_intervals', '查看父级切换时间区间', '动画', 'features.space_switch:inspect_space_intervals', ('4360df10e52e',)),
    ('animation.space_repair', '修复父级切换帧跳变', '动画', 'features.space_switch:repair_space_snap', ('4360df10e52e',)),
    ('animation.space_destroy', '恢复或烘焙后移除父级切换', '动画', 'features.space_switch:destroy_parent_space', ('4360df10e52e',)),
    ('animation.space_adopt_legacy', '接管旧版父级切换层级', '动画', 'features.space_switch:adopt_legacy_space_controls', ('4360df10e52e',)),
    # features.reparent_proxy
    ('animation.reparent_create', '创建可编辑动画代理', '动画', 'features.reparent_proxy:create_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_inspect', '检查控制器动画代理', '动画', 'features.reparent_proxy:inspect_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_bake_delete', '烘焙并移除动画代理', '动画', 'features.reparent_proxy:bake_delete_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_relative', '创建相对目标动画代理', '动画', 'features.reparent_proxy:create_relative_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_manual_prepare', '准备手动枢轴代理', '动画', 'features.reparent_proxy:prepare_manual_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_manual_complete', '完成手动枢轴代理', '动画', 'features.reparent_proxy:complete_manual_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_manual_cancel', '取消手动枢轴代理', '动画', 'features.reparent_proxy:cancel_manual_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.reparent_freeze_main', '固定主控并烘焙跟随控制器', '动画', 'features.reparent_proxy:freeze_main_control', ('8bee2fc3bc40',)),
    ('animation.reparent_ik', '创建三控制器 IK 动画代理', '动画', 'features.reparent_proxy:create_ik_reparent_proxy', ('8bee2fc3bc40',)),
    ('animation.curve_filter', '过滤动画曲线', '动画', 'features.curve_filter:filter_curves', ('f59bc558d337',)),
    # features.scene_repairs
    ('scene.unlock_initial_shading', '解锁默认着色组', '场景', 'features.scene_repairs:unlock_initial_shading_group', ('159a7a60a8f9',)),
    ('mesh.select_inward_faces', '选择法线朝里的面', '场景', 'features.scene_repairs:select_inward_faces', ('bd738e86aab6',)),
    ('workbench.recover_windows', '找回屏幕外的窗口', '场景', 'features.scene_repairs:recover_offscreen_windows', ('0c9ef92780c3',)),
    ('scene.alembic_paths', '查看或替换 Alembic 缓存路径', '场景', 'features.scene_repairs:edit_alembic_paths', ('90f455d5f1bf',)),
    # features.scene_names / misc_utilities / scene_security / texture_rename（022 杂项工具）
    ('name.fix_duplicates', '修复重名节点', '名称', 'features.scene_names:fix_duplicate_names', ('4893cc7c8ba2',)),
    ('name.remove_namespaces', '移除场景命名空间', '名称', 'features.scene_names:remove_namespaces', ('8f263c00a2ac',)),
    ('curve.lock_objects', '将物体锁定在曲线上', '曲线', 'features.misc_utilities:lock_to_curve', ('c69d929eaf8a',)),
    ('mesh.rock', '生成石头模型', '模型', 'features.misc_utilities:create_rocks', ('c7e6ae57d9c6',)),
    ('file.export_sequence', '逐帧输出模型序列', '文件', 'features.misc_utilities:export_sequence', ('fb7f0f304360',)),
    ('attribute.move_user', '上移或下移自定义属性', '属性', 'features.misc_utilities:move_user_attributes', ('3e924dca6772',)),
    ('transform.randomize', '随机摆放物体', '变换', 'features.misc_utilities:randomize_transforms', ('968c98395a69',)),
    ('select.random', '随机选择', '选择', 'features.misc_utilities:random_select', ('333d11363e84',)),
    ('attribute.channel_flags', '设置变换通道可见与锁定', '属性', 'features.misc_utilities:set_channel_flags', ('314d7b7b7139',)),
    ('attribute.toggle_visibility', '切换显示并锁定', '属性', 'features.misc_utilities:toggle_visibility', ('ce04f31bc47c',)),
    ('mesh.fix_far_smooth', '修复远离原点模型的平滑', '模型', 'features.misc_utilities:fix_far_smooth', ('10f686198a81',)),
    ('mesh.select_duplicate_faces', '选择重合的面', '模型', 'features.misc_utilities:select_duplicate_faces', ('df0fd38479f5',)),
    ('file.open_project_folder', '打开工程目录', '文件', 'features.misc_utilities:open_project_folder', ('50d0fb308b88',)),
    ('security.scan_scene_scripts', '检查并清除场景恶意脚本节点', '安全', 'features.scene_security:scan_scene_scripts', ('21689bfbd872',)),
    ('security.scan_user_scripts', '检查用户脚本目录感染文件', '安全', 'features.scene_security:scan_user_scripts', ('21689bfbd872',)),
    ('security.scan_ma_files', '批量扫描并修复 .ma 文件', '安全', 'features.scene_security:scan_ma_files', ('21689bfbd872',)),
    ('file.rename_textures', '按材质属性复制并重命名贴图', '文件', 'features.texture_rename:rename_textures', ('ce24eaf48260',)),
    # features.procedural_animation / mirror_animation / mesh_animation_bake / ghosting / viewport_info（批次 020 动画工具）
    ('animation.time_warp', '时间包裹动画', '动画', 'features.procedural_animation:time_warp', ('4c7c22d79c60',)),
    ('animation.noise_expression', '创建随机噪波表达式动画', '动画', 'features.procedural_animation:noise_expression', ('7e2e85a16821',)),
    ('animation.delay_expression', '创建位移或缩放延迟表达式', '动画', 'features.procedural_animation:delay_expression', ('cffc628a75ff', '029a393016bf')),
    ('animation.tween_key', '按比例生成中间帧', '动画', 'features.procedural_animation:tween_key', ('010038714180',)),
    ('camera.shake', '创建摄像机抖动绑定', '动画', 'features.procedural_animation:camera_shake', ('f24768b1cc19',)),
    ('animation.mirror_pair', '配对左右镜像物体', '动画', 'features.mirror_animation:pair_mirror_objects', ('50b3b24e43d2',)),
    ('animation.mirror_select', '选择镜像配对物体', '动画', 'features.mirror_animation:select_mirror_objects', ('50b3b24e43d2',)),
    ('animation.mirror_copy', '镜像拷贝姿态或动画曲线', '动画', 'features.mirror_animation:mirror_copy', ('50b3b24e43d2',)),
    ('animation.mirror_shape', '镜像配对控制器形状', '动画', 'features.mirror_animation:mirror_controller_shape', ('50b3b24e43d2',)),
    ('animation.inbetween_shape_bake', '烘焙为中间帧混合变形动画', '动画', 'features.mesh_animation_bake:bake_inbetween_shape', ('5022e79cff65',)),
    ('animation.vertex_bake', '烘焙模型顶点关键帧', '动画', 'features.mesh_animation_bake:bake_vertex_keys', ('7f35172f6d41',)),
    ('animation.ghost_create', '生成动画残影', '动画', 'features.ghosting:create_ghosts', ('780d5481508e',)),
    ('animation.ghost_clear', '删除动画残影', '动画', 'features.ghosting:clear_ghosts', ('780d5481508e',)),
    ('animation.ghost_display', '设置动画残影显示', '动画', 'features.ghosting:ghost_display', ('780d5481508e',)),
    ('animation.ghost_tracker', '创建残影跟踪球', '动画', 'features.ghosting:add_ghost_tracker', ('780d5481508e',)),
    ('scene.hud_info', '设置视图 HUD 信息', '场景', 'features.viewport_info:hud_info', ('89c652a1ec6b',)),
    ('pose.to_shelf', '把姿态或选择保存为工具架按钮', '动画', 'features.viewport_info:pose_to_shelf', ('5edc74ecc2ca',)),
    # features.vehicle_rigs / track_rigs / surface_chain_rigs
    ('vehicle.wheel_roll', '车轮自动滚动', '绑定', 'features.vehicle_rigs:create_wheel_roll', ('b30eb019506c',)),
    ('vehicle.path_drive', '载具路径动画', '绑定', 'features.vehicle_rigs:create_path_drive', ('b30eb019506c',)),
    ('vehicle.front_steer', '前轮转向', '绑定', 'features.vehicle_rigs:create_front_steer', ('b30eb019506c',)),
    ('vehicle.ground_contact', '车轮地面附着', '绑定', 'features.vehicle_rigs:create_ground_contact', ('b30eb019506c',)),
    ('vehicle.body_follow', '车身跟随车轮', '绑定', 'features.vehicle_rigs:create_body_follow', ('b30eb019506c',)),
    ('vehicle.track_curve', '链节生成闭合曲线', '绑定', 'features.track_rigs:create_track_curve', ('05f9ec9cfd4e',)),
    ('vehicle.track', '链条履带绑定', '绑定', 'features.track_rigs:create_track', ('05f9ec9cfd4e',)),
    ('vehicle.gear_roll', '齿轮滚动', '绑定', 'features.track_rigs:create_gear_roll', ('05f9ec9cfd4e',)),
    ('vehicle.track_joints', '链节绑定骨骼', '绑定', 'features.track_rigs:create_track_joints', ('05f9ec9cfd4e',)),
    ('rig.ribbonize', '一键曲面拉伸绑定', '绑定', 'features.surface_chain_rigs:ribbonize', ('ca29f265f828',)),
    ('rig.skirt', '曲面裙摆链绑定', '绑定', 'features.surface_chain_rigs:create_skirt_rig', ('4cedb4101547',)),
    # features.uv_tools / mesh_tools / rename_tools（建模、组件选择、UV 与命名扩展）
    ('uv.transfer', '传递 UV', '建模', 'features.uv_tools:transfer_uvs', ('855ad1db67d3', '620bbc8e012c', 'cf9b0ad9819e')),
    ('uv.select_problem_faces', '选择 UV 问题面', '建模', 'features.uv_tools:select_uv_problem_faces', ('737e02da53c2',)),
    ('uv.checker_material', '棋盘格材质', '建模', 'features.uv_tools:checker_material', ('f21fb877078c',)),
    ('mesh.select_components', '选择模型问题组件', '建模', 'features.mesh_tools:select_mesh_components', ('9fda350e9d32', '9609b05704e9', '3cfb88fd3c94')),
    ('mesh.select_every_nth_edge', '间隔选择边', '建模', 'features.mesh_tools:select_every_nth_edge', ('b6c6c38bef93', '0ee91be70fe9')),
    ('mesh.unsmooth', '反向平滑模型', '建模', 'features.mesh_tools:unsmooth_mesh', ('58a0e72ec07b',)),
    ('mesh.arc_edge_loop', '边排列为圆弧', '建模', 'features.mesh_tools:arc_edge_loop', ('8dd03fcf3020',)),
    ('mesh.curve_to_tube', '曲线生成管道', '建模', 'features.mesh_tools:curve_to_tube', ('50810041d9d0',)),
    ('mesh.texture_thumbnail_update', '贴图自动刷新开关', '建模', 'features.mesh_tools:texture_thumbnail_update', ('785c6f803ecd',)),
    ('name.compose', '组合命名', '名称', 'features.rename_tools:compose_names', ('d9105e1fb3ed', 'dc98c4e4be85')),
    ('name.from_reference', '参照第一个节点命名', '名称', 'features.rename_tools:rename_from_reference', ('d9105e1fb3ed',)),
    ('name.attribute_rename', '重命名自定义属性', '名称', 'features.rename_tools:rename_attribute', ('d9105e1fb3ed',)),
    # features.render_tools / texture_paths / light_array / scene_diagnosis（批次 025 渲染工具）
    ('render.solo_lights', '只用所选灯光测试渲染', '渲染', 'features.render_tools:solo_lights', ('a6d6c41bd7c1',)),
    ('render.texture_switch', '开关材质贴图连接', '渲染', 'features.render_tools:switch_texture_connections', ('a6d6c41bd7c1',)),
    ('material.replace_type', '按模板批量替换材质类型', '渲染', 'features.render_tools:replace_material_type', ('087f4de744af',)),
    ('light.array', '创建灯光阵列', '渲染', 'features.light_array:create_light_array', ('a89a66ca656a',)),
    ('texture.bake_normal', '烘焙高模法线到低模', '渲染', 'features.texture_paths:bake_normal_map', ('98b7b56049b6',)),
    ('texture.connect_normal', '连接法线贴图', '渲染', 'features.texture_paths:connect_normal_map', ('98b7b56049b6',)),
    ('texture.remove_normal', '移除法线贴图', '渲染', 'features.texture_paths:remove_normal_map', ('98b7b56049b6',)),
    ('render.aov_list', '查看 Arnold AOV', '渲染', 'features.render_tools:list_aovs', ('4b706c0a06ef',)),
    ('render.aov_edit', '创建或编辑 Arnold AOV', '渲染', 'features.render_tools:edit_aovs', ('4b706c0a06ef', 'e26f9b4a41e7')),
    ('render.set_mask', '按集合创建遮罩 AOV', '渲染', 'features.render_tools:set_mask_aovs', ('89a5a1c51cc9',)),
    ('render.id_mask', 'Arnold 物体 ID 遮罩', '渲染', 'features.render_tools:id_masks', ('44d318dd4742', '6e2c7ce56a51')),
    ('render.shader_mask', 'Arnold 材质遮罩', '渲染', 'features.render_tools:shader_masks', ('6e2c7ce56a51',)),
    ('render.shape_attributes', '批量设置渲染形状属性', '渲染', 'features.render_tools:render_shape_attributes', ('fb7408d0f4ab',)),
    ('render.standin_edit', '修改 Arnold 代理', '渲染', 'features.render_tools:edit_standins', ('d912cca9f828', '67ce51ce74c2', 'fe83d3c0fda4')),
    ('render.proxy_flags', '代理渲染开关与显示', '渲染', 'features.render_tools:proxy_render_flags', ('67ce51ce74c2', 'fe83d3c0fda4')),
    ('scene.proxy_stats', '统计场景代理与面数', '场景', 'features.render_tools:proxy_statistics', ('67ce51ce74c2', 'fe83d3c0fda4')),
    ('texture.analyse', '分析场景贴图路径', '渲染', 'features.texture_paths:analyse_textures', ('13ac9d904ceb',)),
    ('texture.relocate', '复制移动或重设贴图路径', '渲染', 'features.texture_paths:relocate_textures', ('13ac9d904ceb',)),
    ('texture.substitute_root', '替换贴图根目录', '渲染', 'features.texture_paths:substitute_texture_root', ('13ac9d904ceb',)),
    ('texture.filter_type', '批量设置贴图过滤方式', '渲染', 'features.texture_paths:set_texture_filter', ('13ac9d904ceb',)),
    ('scene.diagnose', '诊断场景常见问题', '场景', 'features.scene_diagnosis:diagnose_scene', ('54fc14c3681b',)),
    ('scene.merge_namespaces', '导入引用并合并命名空间', '场景', 'features.scene_diagnosis:merge_namespaces', ('54fc14c3681b',)),
    # 018 绑定辅助：模型清理、名称整理、表情控制框、次级控制、骨骼动力学、ADV 控制器辅助
    ('mesh.geo_group', '创建 geo 模型总组', '场景', 'features.rig_cleanup:create_geo_group', ('ce19683f7322',)),
    ('mesh.rebuild_clean', '重建干净模型形状', '场景', 'features.rig_cleanup:rebuild_meshes', ('ce19683f7322',)),
    ('scene.rig_cleanup', '清理绑定前场景残留', '场景', 'features.rig_cleanup:clean_scene_leftovers', ('ce19683f7322', '54a853b1e6d2')),
    ('scene.delete_audio', '删除场景音频节点', '场景', 'features.rig_cleanup:delete_audio', ('67d7b878bebe',)),
    ('name.unique', '修正重名节点', '名称', 'features.rig_cleanup:make_unique_names', ('ce19683f7322', '54a853b1e6d2', '467a522fbd77')),
    ('name.shapes', '按变换名称重命名形状', '名称', 'features.rig_cleanup:rename_shapes', ('ce19683f7322', '54a853b1e6d2', '36a822b78b22')),
    ('name.strip_namespace', '删除节点命名空间前缀', '名称', 'features.rig_cleanup:strip_namespaces', ('ce19683f7322', '54a853b1e6d2')),
    ('mesh.center_vertices', '选择或修正中心顶点', '场景', 'features.rig_cleanup:edit_center_vertices', ('54a853b1e6d2',)),
    ('mesh.delete_half', '删除模型一侧', '场景', 'features.rig_cleanup:delete_mesh_half', ('54a853b1e6d2',)),
    ('mesh.mirror_combine', '镜像合并模型', '场景', 'features.rig_cleanup:mirror_combine_meshes', ('54a853b1e6d2',)),
    ('mesh.mirror_shape', '镜像模型左右形态', '场景', 'features.rig_cleanup:mirror_mesh_shape', ('54a853b1e6d2',)),
    ('controller.face_frame', '创建表情控制框', '控制器', 'features.face_frame:create_face_frame', ('3af0c21efea0',)),
    ('controller.face_slider', '添加表情控制钮', '控制器', 'features.face_frame:add_face_slider', ('3af0c21efea0',)),
    ('controller.face_frame_display', '切换表情控制框显示', '控制器', 'features.face_frame:set_face_frame_display', ('3af0c21efea0',)),
    ('rig.secondary_controls', '创建表面次级控制器', '绑定', 'features.secondary_controls:create_secondary_controls', ('84f46dfb8a10',)),
    ('joint.curve_shapes', '给骨骼添加曲线形状', '骨骼', 'features.hair_dynamics:add_joint_curve_shapes', ('21b94f3f396a',)),
    ('rig.hair_chain', '生成骨骼链动力学', '绑定', 'features.hair_dynamics:create_hair_chain', ('21b94f3f396a',)),
    ('rig.hair_collider', '生成动力学碰撞球', '绑定', 'features.hair_dynamics:create_hair_collider', ('21b94f3f396a',)),
    ('rig.hair_air', '创建噪波风场', '绑定', 'features.hair_dynamics:create_air_field', ('21b94f3f396a',)),
    ('rig.hair_connect', '连接动力场或碰撞球', '绑定', 'features.hair_dynamics:connect_hair_dynamics', ('21b94f3f396a',)),
    ('rig.hair_bake', '烘焙骨骼链动力学', '绑定', 'features.hair_dynamics:bake_hair_chains', ('21b94f3f396a',)),
    ('rig.hair_remove', '删除骨骼链动力学', '绑定', 'features.hair_dynamics:remove_hair_chains', ('21b94f3f396a',)),
    ('controller.curve_proxy', '切换曲面控制器为曲线控制器', '控制器', 'features.adv_controls:toggle_curve_proxy', ('297725cd9397',)),
    ('rig.ik_control_orient', '编辑 IK 控制器轴向', '绑定', 'features.adv_controls:orient_ik_control', ('488cecdc7c5c',)),
)


def builtin_registry():
    registry = ToolRegistry()
    for tool_id, label, category, entry, sources in TOOLS:
        registry.register(ToolSpec(tool_id, label, category, 'ubik_maya_tools.' + entry,
                                   tuple(sources), status='ready'))
    return registry
