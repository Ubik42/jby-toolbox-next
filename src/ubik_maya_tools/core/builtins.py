"""Declarations only; tool implementations are imported when invoked."""
from .registry import ToolRegistry, ToolSpec


def builtin_registry():
    registry = ToolRegistry()
    declarations = (
        ('controller.color', '控制器索引颜色', '控制器', 'set_controller_color', '7729a8c0f17e'),
        ('controller.select_children', '选择子控制器', '控制器', 'select_child_controllers', 'b42b68baedef'),
        ('attribute.reset', '恢复属性默认值', '属性', 'reset_attributes', 'b782c1919eb8'),
        ('controller.scale_shape', '缩放控制器形状', '控制器', 'scale_controller_shapes', 'bf9827947146'),
        ('node.lock', '节点锁定与解锁', '场景', 'set_node_locked', 'c5a1cbb5e19a'),
        ('joint.display', '关节显示模式', '骨骼', 'set_joint_display', '8f6eb45d35aa'),
        ('attribute.add_numeric', '添加数值属性', '属性', 'add_numeric_attributes', '4e74640d19a3'),
        ('attribute.connect', '连接数值属性', '属性', 'connect_attributes', '09dc98e59918'),
    )
    for tool_id, label, category, function, source_id in declarations:
        registry.register(ToolSpec(tool_id, label, category,
                          'ubik_maya_tools.features.general:' + function,
                          (source_id,'c40979e6dfe2','36640bee7f95') if tool_id=='controller.color' else (source_id,), status='ready'))
    for tool_id, label, category, module, function, source_id in (
        ('rig.ik_control','创建 IK 控制器','绑定','rig_helpers','create_ik_controls','489ec9201e93'),
        ('rig.single_ik','单段双控制器 IK','绑定','rig_helpers','create_single_ik','166f0f92fb80'),
        ('rig.distribute_rotation','整合控制器旋转','绑定','rig_helpers','distribute_rotation','0770a86c8486'),
        ('rig.distribute_scale','整合控制器缩放','绑定','rig_helpers','distribute_scale','81bd7cc4cb43'),
        ('joint.twist','次级扭曲关节','骨骼','rig_helpers','create_twist_joints','9aab3e8eaa16'),
        ('attribute.batch_scalar','批量设置单值属性','属性','attribute_batch','edit_scalar_attributes','f3d4b673c2c3'),
        ('attribute.batch_vector','批量设置二元与三元属性','属性','attribute_batch','edit_vector_attribute','f3d4b673c2c3'),
        ('attribute.clone_connect','复制并连接控制器属性','属性','attribute_batch','clone_connect_attributes','9e5d5e3516a9'),
        ('name.rename', '批量重命名', '名称', 'rename', 'rename_nodes', '70aa1130e5e9'),
        ('name.select', '按名称选择', '名称', 'rename', 'select_by_name', '70aa1130e5e9'),
        ('controller.replace_shape', '替换控制器形状', '控制器', 'controllers', 'replace_controller_shapes', '3df506b0afb6'),
        ('rig.fk', '创建 FK 控制器', '绑定', 'fk', 'create_fk_controls', '9d26ef39282c'),
        ('rig.fk_skin', 'FK 单关节蒙皮绑定', '绑定', 'fk_skin', 'create_fk_skin_rig', 'ff5c04928bf5'),
        ('joint.insert', '骨骼均匀插段', '骨骼', 'joints', 'insert_joints', 'cf4b75d53fdc'),
        ('joint.mirror', '镜像骨骼', '骨骼', 'joints', 'mirror_joints', '9b0d2c638b43'),
        ('joint.from_curve', '曲线生成骨骼', '骨骼', 'joints', 'joints_from_curve', '426b7d6e22ea'),
        ('curve.rebuild_joints', '重建骨骼曲线', '骨骼', 'joints', 'rebuild_joint_curve', '426b7d6e22ea'),
        ('attachment.rivet', 'Rivet 表面附着', '附着', 'attachments', 'create_rivet', 'b0cf50ccb9e2'),
        ('attachment.tracking_joints', '表面跟踪骨骼', '附着', 'attachments', 'tracking_joints', '6ad59aa3b024'),
        ('attachment.follicle', '毛囊附着物体', '附着', 'attachments', 'attach_follicles', '7c6134ff2415'),
        ('skin.copy', '批量复制蒙皮权重', '蒙皮', 'skinning', 'copy_skin_weights', '917316625e67'),
        ('skin.bezier', 'Bezier 权重解算', '蒙皮', 'bezier_weights', 'apply_bezier_weights', '53a239f9588f'),
        ('cluster.falloff', '簇距离衰减权重', '变形器', 'deformers', 'edit_cluster_falloff', '2f0d19ae39b4'),
        ('cluster.mirror', '镜像簇权重', '变形器', 'deformers', 'mirror_cluster_weights', '2ba4eb41a84b'),
        ('cluster.copy', '拷贝簇权重', '变形器', 'deformers', 'copy_cluster_weights', 'aad16d661ee9'),
    ):
        registry.register(ToolSpec(tool_id, label, category,
                          f'ubik_maya_tools.features.{module}:{function}',
                          (source_id, '6eee680f3809') if tool_id=='curve.rebuild_joints' else
                          (source_id,'974df7fe071b','0a1a7d0bac1e','47347b6fa191') if tool_id=='skin.copy' else (source_id,'47347b6fa191') if tool_id=='name.rename' else (source_id,), status='ready'))
    registry.register(ToolSpec('joint.draw','绘制关节链','骨骼',
                      'ubik_maya_tools.host.drawing:DrawJointSession',('0e364c97a9b3',),status='ready'))
    for tool_id,label,function,source_id in (
        ('cluster.paint','绘制簇权重','paint_cluster_weights','f7c7081b728c'),
        ('wire.paint','绘制线变形权重','paint_wire_weights','21ba5372b843'),
    ):
        registry.register(ToolSpec(tool_id,label,'变形器','ubik_maya_tools.host.painting:'+function,
                          (source_id,'90a1fc724f91') if tool_id=='wire.paint' else (source_id,),status='ready'))
    for tool_id,label,entry,source in (
        ('rig.ikfk','创建 IK/FK 绑定','features.ikfk:create_ikfk_rig','19444dde1c35'),
        ('rig.ikfk_match','配置 IK/FK 无缝匹配','host.ikfk_tools:configure_matching','71ffda1573ce'),
        ('rig.ikfk_switch','匹配并切换 IK/FK','features.ikfk_match:switch_ikfk','71ffda1573ce'),
    ):
        registry.register(ToolSpec(tool_id,label,'绑定','ubik_maya_tools.'+entry,(source,),status='ready'))
    for tool_id,label,entry,source in (
        ('rig.segment_ik','创建分段拉伸 IK','segment_ik:create_segment_ik','126de9243de7'),
        ('rig.spline_ik','创建样条 IK/FK','spline_ik:create_spline_ik','cef1ed70b33a'),
        ('rig.simple_spline_ik','创建简单样条 IK','spline_ik:create_simple_spline_ik','61009c187292'),
    ):
        registry.register(ToolSpec(tool_id,label,'绑定','ubik_maya_tools.features.'+entry,(source,),status='ready'))
    for tool_id,label,function in (
        ('curve.spring_vertical','创建竖直弹簧曲线','create_vertical_spring'),
        ('curve.spring_path','创建沿路径弹簧曲线','create_path_spring'),
        ('curve.spring_freeze','固定当前弹簧曲线','freeze_springs'),
    ):
        registry.register(ToolSpec(tool_id,label,'曲线','ubik_maya_tools.features.spring_curves:'+function,('cc4edc9a8ce9',),status='ready'))
    for tool_id,label,function,source in (
        ('cluster.create_bound','创建表面跟随簇','create_bound_clusters','df55d5b8f4fa'),
        ('cluster.refresh_bound','更新簇控制器影响范围','refresh_bound_cluster_weights','df55d5b8f4fa'),
        ('cluster.reset_bound','恢复簇控制器绑定姿态','reset_bound_cluster_pose','df55d5b8f4fa'),
        ('curve.cv_controls','创建曲线点控制器','create_curve_cv_controls','90a1fc724f91'),
        ('wire.create_rig','创建线变形控制器绑定','create_wire_rig','90a1fc724f91'),
    ):
        registry.register(ToolSpec(tool_id,label,'变形器','ubik_maya_tools.features.deformer_rigs:'+function,(source,),status='ready'))
    for tool_id,label,function,source in (
        ('softmod.movable','创建独立中心软修改','create_movable_softmod','359c0896d133'),
        ('softmod.surface','创建表面投影软修改','create_surface_softmods','e388a9b8993e'),
    ):
        registry.register(ToolSpec(tool_id,label,'变形器','ubik_maya_tools.features.softmods:'+function,(source,),status='ready'))
    for tool_id,label,function in (
        ('rig.variable_fk','创建可变 FK 绑定','create_variable_fk'),
        ('rig.variable_ik','创建可变 IK 绑定','create_variable_ik'),
    ):
        registry.register(ToolSpec(tool_id,label,'绑定','ubik_maya_tools.features.variable_kinematics:'+function,('fc248ab6bd43',),status='ready'))
    for tool_id,label,function in (
        ('animation.overlap','生成延迟跟随动画','bake_overlap'),
        ('animation.overlap_cleanup','清理延迟跟随调试节点','cleanup_overlap'),
    ):
        registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.overlap:'+function,('28ce93d905a6',),status='ready'))
    for tool_id,label,function in (
        ('target.symmetry_map','建立目标对称关系','create_symmetry_map'),
        ('target.check_symmetry','检查目标模型对称','check_target_symmetry'),
        ('target.mirror_selection','镜像目标顶点选择','select_mirrored_vertices'),
        ('target.select_moved','选择目标改动顶点','select_moved_vertices'),
        ('target.mirror','镜像目标形态','mirror_target'),
        ('target.flip','翻转目标形态','flip_target'),
        ('target.reset','恢复目标基础形态','reset_target'),
    ):
        registry.register(ToolSpec(tool_id,label,'混合变形','ubik_maya_tools.features.target_symmetry:'+function,('3d9013aeefa7','df7cc0569966'),status='ready'))
    for tool_id,label,function in (
        ('target.copy','复制目标形态','copy_target_shape'),
        ('target.add','相加目标形态','add_target_shape'),
        ('target.subtract','相减目标形态','subtract_target_shape'),
        ('target.revert','按比例恢复目标形态','revert_target'),
        ('target.revert_base','设置替代恢复模型','configure_revert_base'),
        ('target.select_side','选择目标一侧顶点','select_target_side'),
    ):
        registry.register(ToolSpec(tool_id,label,'混合变形','ubik_maya_tools.features.target_operations:'+function,('df7cc0569966',),status='ready'))
    for tool_id,label,function in (
        ('target.division_guides','创建目标分割平面','create_division_guides'),
        ('target.divide','生成局部混合变形目标','build_divided_targets'),
    ):
        registry.register(ToolSpec(tool_id,label,'混合变形','ubik_maya_tools.features.blend_divider:'+function,('f2b3a349bc73',),status='ready'))
    for tool_id,label,function in (
        ('corrective.sculpt','复制蒙皮雕刻模型','create_sculpt_duplicate'),
        ('corrective.restore_pose','恢复雕刻姿势','restore_sculpt_pose'),
        ('corrective.generate','生成蒙皮修型目标','generate_corrective'),
        ('corrective.key','设置修型驱动关键帧','set_corrective_key'),
        ('corrective.weight','设置无驱动修型权重','set_corrective_weight'),
    ):
        registry.register(ToolSpec(tool_id,label,'混合变形','ubik_maya_tools.features.corrective_shapes:'+function,('d637f4463cae',),status='ready'))
    for tool_id,label,function in (
        ('controller.create_library','创建多层形状控制器','create_controllers'),
        ('controller.preset_shape','替换控制器预设形状','replace_preset_shapes'),
        ('controller.transform_shape','旋转缩放控制器形状','transform_preset_shapes'),
        ('controller.add_pivots','添加可移动控制器轴心','add_controller_pivots'),
        ('controller.pivot_visibility','设置控制器轴心显示','set_pivot_visibility'),
        ('controller.add_joint','添加控制器骨骼','add_controller_joints'),
        ('controller.driver_group','添加控制器驱动组','add_controller_driver_groups'),
        ('controller.rotate_order','修改控制器层级旋转顺序','set_controller_rotate_order'),
        ('controller.offset_group','为物体创建偏移组','group_controller_objects'),
        ('controller.combine_shapes','合并控制器曲线形状','combine_controller_shapes'),
        ('controller.basic','创建基础控制层级','create_basic_controls'),
        ('controller.reference','创建控制器参考定位器','create_controller_reference'),
    ):
        registry.register(ToolSpec(tool_id,label,'控制器','ubik_maya_tools.features.controller_library:'+function,('36640bee7f95',),status='ready'))
    for tool_id,label,function in (
        ('jt.create','创建 JT 对象控制器','create_jt_controls'),
        ('jt.joints','创建本地通道驱动骨骼','create_joints_under_controls'),
        ('jt.curve_joints','创建沿曲线跟随骨骼','create_curve_joint_controls'),
        ('jt.connect','连接控制器本地通道','connect_controller_channels'),
        ('jt.split_connect','创建正负方向通道连接','split_controller_connection'),
        ('jt.follow_skin','创建补偿模型表面跟随','follow_skin_compensated'),
        ('jt.color','设置曲线与曲面控制器颜色','set_jt_shape_color'),
        ('jt.edit_start','开始逐个编辑控制器','start_controller_edit'),
        ('jt.edit_step','切换控制器形状编辑','step_controller_edit'),
        ('jt.edit_finish','结束控制器形状编辑','finish_controller_edit'),
    ):
        registry.register(ToolSpec(tool_id,label,'控制器','ubik_maya_tools.features.jt_controllers:'+function,('9ccd0726928f',),status='ready'))
    registry.register(ToolSpec('jt.ribbon','创建 JT Ribbon 绑定','绑定','ubik_maya_tools.features.jt_ribbon:create_jt_ribbon',('9ccd0726928f',),status='ready'))
    registry.register(ToolSpec('jt.mirror','镜像 JT 整套绑定与权重','绑定','ubik_maya_tools.features.jt_mirror:mirror_jt_rig',('9ccd0726928f',),status='ready'))
    for tool_id, label, function in (
        ('kk.create', '创建 KK 形状与定位控制器', 'create_kk_controller'),
        ('kk.read_channels', '读取控制器各轴锁定状态', 'read_kk_channels'),
        ('kk.set_channels', '设置控制器各轴锁定与隐藏', 'set_kk_channels'),
        ('kk.color', '设置控制器根组颜色', 'color_kk_roots'),
        ('kk.freeze', '冻结控制器并保留通道设置', 'freeze_kk_controllers'),
        ('kk.mirror', '镜像曲线控制器与分组', 'mirror_kk_controllers'),
        ('kk.slider', '创建二维或一维限制滑块', 'create_kk_slider'),
        ('kk.combine', '按世界轮廓合并控制器形状', 'combine_kk_shapes'),
    ):
        registry.register(ToolSpec(tool_id, label, '控制器', 'ubik_maya_tools.features.kk_controllers:' + function, ('b305c24b58c2',), status='ready'))
    for tool_id, label, function in (
        ('mz.create', '创建 mz 形状与子控制器', 'create_mz_controller'),
        ('mz.groups', '创建 mz 多层上层组', 'make_mz_groups'),
        ('mz.mirror', '原位镜像并冻结 mz 控制器', 'mirror_mz_controllers'),
        ('mz.color', '设置 mz 控制器根节点颜色', 'color_mz_controllers'),
        ('mz.combine', '将多个控制器形状合并到末项', 'combine_mz_shapes'),
        ('mz.center_pivot', '将 mz 控制器轴心移到中心', 'center_mz_pivots'),
        ('mz.freeze', '解锁并冻结 mz 控制器', 'freeze_mz_controllers'),
        ('mz.unlock', '解锁 mz 平移旋转缩放通道', 'unlock_mz_channels'),
    ):
        registry.register(ToolSpec(tool_id, label, '控制器', 'ubik_maya_tools.features.mz_controllers:' + function, ('64e2a8805552',), status='ready'))
    for tool_id,label,function in (
        ('weight.inspect','查看逐顶点完整权重','inspect_weights'),
        ('weight.set','设置或增减单骨骼权重','set_weight'),
        ('weight.normalize','归一化所选顶点权重','normalize_weights'),
        ('weight.prune','裁剪所选顶点小权重','prune_weights'),
        ('weight.swap','交换两个骨骼的顶点权重','swap_weights'),
        ('weight.copy_vertex','复制一个顶点的权重','copy_vertex_weights'),
        ('weight.paste_vertex','粘贴场景剪贴板权重','paste_vertex_weights'),
        ('weight.check_count','检查顶点影响骨骼数','check_influence_count'),
    ):
        registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.skin_editing:'+function,('47347b6fa191',),status='ready'))
    for tool_id,label,module,function in (
        ('weight.export','保存完整顶点权重文件','weight_files','export_weights'),
        ('weight.import','按顶点编号导入权重文件','weight_files','import_weights'),
        ('weight.file_info','查看权重文件中的模型和数值','weight_files','inspect_weight_file'),
        ('weight.convert_file','将旧顶点权重文件转换为 JSON','weight_files','convert_weight_file'),
        ('weight.hold_sources','记录最近复制的来源顶点','weight_selection','hold_weight_sources'),
        ('weight.nearest','复制最近来源顶点的权重','weight_selection','copy_nearest_weights'),
        ('weight.clear_sources','清除最近复制的来源记录','weight_selection','clear_weight_sources'),
        ('weight.select_vertices','扩展收缩与波纹顶点选择','weight_selection','select_weight_vertices'),
        ('weight.select_influences','选择蒙皮影响骨骼','weight_selection','select_skin_influences'),
    ):
        registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.'+module+':'+function,('47347b6fa191','429adebfd36c') if tool_id in {'animation.bake','pose.copy','pose.paste'} else ('47347b6fa191',),status='ready'))
    registry.register(ToolSpec('weight.mirror','按绑定姿态镜像全部或局部蒙皮','蒙皮','ubik_maya_tools.features.skin_mirror:mirror_skin_weights',('47347b6fa191',),status='ready'))
    registry.register(ToolSpec('weight.smooth','用原生笔刷平滑顶点权重','蒙皮','ubik_maya_tools.features.skin_smoothing:smooth_skin_weights',('47347b6fa191',),status='ready'))
    for tool_id,label,function in (
        ('weight.hold_rebind','记录自动重新绑定骨骼','hold_rebind_joints'),
        ('weight.rebind','按骨骼自动重新绑定所选顶点','rebind_selected_weights'),
        ('weight.clear_rebind','清除自动重新绑定骨骼记录','clear_rebind_joints'),
    ):registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.skin_rebinding:'+function,('47347b6fa191',),status='ready'))
    for tool_id,label,function in (
        ('weight.color_create','创建实时权重颜色代理','create_weight_color_proxy'),
        ('weight.color_update','更新颜色代理的显示骨骼','update_weight_color_proxy'),
        ('weight.color_clear','清除权重颜色代理','clear_weight_color_proxy'),
    ):registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.weight_color_proxy:'+function,('47347b6fa191',),status='ready'))
    for tool_id,label,function in (
        ('weight.lod_add','添加 LoD 移除骨骼','add_lod_bones'),
        ('weight.lod_receiver','修改 LoD 接收骨骼','set_lod_receiver'),
        ('weight.lod_remove','移除 LoD 映射条目','remove_lod_bones'),
        ('weight.lod_clear','清除 LoD 来源与映射','clear_lod_bones'),
        ('weight.lod_inspect','检查 LoD 骨骼映射','inspect_lod_bones'),
        ('weight.lod_save','保存 LoD 骨骼映射','save_lod_bones'),
        ('weight.lod_load','载入 LoD 骨骼映射','load_lod_bones'),
        ('weight.lod_apply','按映射转移 LoD 蒙皮权重','apply_lod_weights'),
    ):registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.skin_lod:'+function,('47347b6fa191',),status='ready'))
    for tool_id,label,module,function in (
        ('skin.bind_hierarchy','按整条骨架绑定模型','skin_presets','bind_skin_hierarchy'),
        ('skin.bind_source','按来源模型绑定与复制蒙皮','skin_presets','bind_skin_from_source'),
        ('skin.seam_source','记录接缝来源模型','skin_seams','set_seam_source'),
        ('skin.seam_add','添加接缝目标模型','skin_seams','add_seam_targets'),
        ('skin.seam_remove','移除接缝目标条目','skin_seams','remove_seam_targets'),
        ('skin.seam_clear','清除接缝模型记录','skin_seams','clear_seam_targets'),
        ('skin.seam_inspect','检查接缝来源与目标','skin_seams','inspect_seam_targets'),
        ('skin.seam_make','批量绑定接缝模型','skin_seams','make_seam_skin'),
    ):registry.register(ToolSpec(tool_id,label,'蒙皮','ubik_maya_tools.features.'+module+':'+function,('47347b6fa191','429adebfd36c') if tool_id in {'animation.bake','pose.copy','pose.paste'} else ('47347b6fa191',),status='ready'))
    for tool_id,label,module,function in (
        ('animation.deformer_sequence','变形模型转逐帧形状动画','animation_capture','deformer_sequence'),
        ('animation.bake','烘焙所选对象动画','animation_capture','bake_animation'),
        ('pose.copy','复制对象姿态','pose_clipboard','copy_pose'),
        ('pose.paste','粘贴对象姿态','pose_clipboard','paste_pose'),
        ('pose.inspect','检查姿态记录','pose_clipboard','inspect_pose'),
        ('pose.clear','清除姿态记录','pose_clipboard','clear_pose'),
        ('pose.save','保存姿态文件','pose_clipboard','save_pose'),
        ('pose.load','载入姿态文件','pose_clipboard','load_pose'),
    ):registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.'+module+':'+function,('47347b6fa191','429adebfd36c') if tool_id in {'animation.bake','pose.copy','pose.paste'} else ('47347b6fa191',),status='ready'))
    for tool_id,label,function in (
        ('joint.scale_positions','缩放骨骼本地位置','scale_joint_positions'),
        ('joint.inspect_custom','检查骨骼自定义属性','inspect_joint_attributes'),
        ('joint.clear_custom','清理骨骼自定义属性','clear_joint_attributes'),
        ('scene.inspect_unknown','检查场景未知节点','inspect_unknown_nodes'),
        ('scene.remove_unknown','删除场景未知节点','remove_unknown_nodes'),
        ('mesh.inspect_preparation','检查模型整理条件','inspect_mesh_preparation'),
        ('mesh.prepare','整理模型法线与历史','prepare_meshes'),
        ('scene.clean_unused_materials','清理未使用材质网络','clean_unused_materials'),
    ):registry.register(ToolSpec(tool_id,label,'场景','ubik_maya_tools.features.scene_preparation:'+function,('47347b6fa191',),status='ready'))
    registry.register(ToolSpec('workbench.shelf','安装查看或移除工具架快捷入口','场景','ubik_maya_tools.features.workbench_shelf:manage_workbench_shelf',('47347b6fa191','429adebfd36c'),status='ready'))
    registry.register(ToolSpec('weight.clean_unused','清理模型零权重影响对象','蒙皮','ubik_maya_tools.features.skin_inspection:clean_unused_influences',('47347b6fa191',),status='ready'))
    registry.register(ToolSpec('mesh.vertex_display','设置模型顶点显示大小','场景','ubik_maya_tools.features.skin_inspection:set_vertex_display',('47347b6fa191',),status='ready'))
    for tool_id,label,function in (
        ('spring.wind','创建弹簧风力对象','create_spring_wind'),
        ('spring.capsules','创建弹簧胶囊碰撞对象','create_spring_capsules'),
        ('spring.plane','创建弹簧碰撞平面','create_spring_plane'),
        ('spring.environment','检查弹簧风力与碰撞对象','inspect_spring_environment'),
        ('spring.environment_remove','移除弹簧风力与碰撞对象','remove_spring_environment'),
    ):registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.spring_environment:'+function,('429adebfd36c','47347b6fa191'),status='ready'))
    for tool_id,label,function in (('spring.controller_bind','创建控制器弹簧代理绑定','bind_spring_controllers'),('spring.controller_inspect','检查控制器弹簧代理绑定','inspect_spring_controller_bindings'),('spring.controller_clear','烘焙或恢复控制器并解除弹簧绑定','clear_spring_controller_bindings')):
        registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.spring_controllers:'+function,('429adebfd36c','47347b6fa191'),status='ready'))
    registry.register(ToolSpec('spring.bake','计算并烘焙骨链弹簧动画','动画','ubik_maya_tools.features.spring_solver:bake_spring_chain',('429adebfd36c','47347b6fa191'),status='ready'))
    registry.register(ToolSpec('spring.pose_reset','清零骨骼姿态或拉直骨链','动画','ubik_maya_tools.features.spring_poses:reset_spring_pose',('429adebfd36c','47347b6fa191'),status='ready'))
    registry.register(ToolSpec('spring.bind_pose','恢复骨骼绑定姿态','动画','ubik_maya_tools.features.spring_poses:restore_spring_bind_pose',('429adebfd36c','47347b6fa191'),status='ready'))
    registry.register(ToolSpec('workbench.script_editor','打开或停靠Maya脚本编辑器','场景','ubik_maya_tools.host.script_editor:open_script_editor',('429adebfd36c','47347b6fa191'),status='ready'))
    for tool_id,label,module,function in (
        ('animation.offset_keys','偏移动画时间或关键帧数值','features.keyframe_offsets','offset_keyframes'),
        ('animation.infinity','设置动画曲线前后延伸','features.keyframe_offsets','set_curve_infinity'),
        ('animation.select_time_curves','选择场景全部时间动画曲线','features.keyframe_offsets','select_time_curves'),
        ('workbench.graph_editor','打开曲线编辑器与延伸显示','host.graph_editor','show_graph_editor'),
    ):registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.'+module+':'+function,('14e584c4840a',),status='ready'))
    registry.register(ToolSpec('animation.anchor_transform','固定脚步或对象的世界位置','动画','ubik_maya_tools.features.anchor_transform:anchor_transforms',('fb49bea0a26f',),status='ready'))
    for tool_id,label,function in (
        ('animation.space_prepare','准备控制器父级切换层级','prepare_space_controls'),
        ('animation.space_attach','附着或切换控制器父级','switch_parent_space'),
        ('animation.space_detach','解除控制器父级附着','detach_parent_space'),
        ('animation.space_inspect','检查控制器父级与切换关键帧','inspect_parent_space'),
        ('animation.space_keys_select','选择父级约束与补偿关键帧','select_space_keys'),
        ('animation.space_key_jump','跳转父级切换关键帧','navigate_space_key'),
        ('animation.space_intervals','查看父级切换时间区间','inspect_space_intervals'),
        ('animation.space_repair','修复父级切换帧跳变','repair_space_snap'),
        ('animation.space_destroy','恢复或烘焙后移除父级切换','destroy_parent_space'),
        ('animation.space_adopt_legacy','接管旧版父级切换层级','adopt_legacy_space_controls'),
    ):registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.space_switch:'+function,('4360df10e52e',),status='ready'))
    for tool_id,label,function in (
        ('animation.reparent_create','创建可编辑动画代理','create_reparent_proxy'),
        ('animation.reparent_inspect','检查控制器动画代理','inspect_reparent_proxy'),
        ('animation.reparent_bake_delete','烘焙并移除动画代理','bake_delete_reparent_proxy'),
        ('animation.reparent_relative','创建相对目标动画代理','create_relative_reparent_proxy'),
        ('animation.reparent_manual_prepare','准备手动枢轴代理','prepare_manual_reparent_proxy'),
        ('animation.reparent_manual_complete','完成手动枢轴代理','complete_manual_reparent_proxy'),
        ('animation.reparent_manual_cancel','取消手动枢轴代理','cancel_manual_reparent_proxy'),
    ):registry.register(ToolSpec(tool_id,label,'动画','ubik_maya_tools.features.reparent_proxy:'+function,('8bee2fc3bc40',),status='ready'))
    return registry
