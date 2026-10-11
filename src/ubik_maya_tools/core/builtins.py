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
                          (source_id,), status='ready'))
    for tool_id, label, category, module, function, source_id in (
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
                          (source_id,'974df7fe071b','0a1a7d0bac1e') if tool_id=='skin.copy' else (source_id,), status='ready'))
    registry.register(ToolSpec('joint.draw','绘制关节链','骨骼',
                      'ubik_maya_tools.host.drawing:DrawJointSession',('0e364c97a9b3',),status='ready'))
    for tool_id,label,function,source_id in (
        ('cluster.paint','绘制簇权重','paint_cluster_weights','f7c7081b728c'),
        ('wire.paint','绘制线变形权重','paint_wire_weights','21ba5372b843'),
    ):
        registry.register(ToolSpec(tool_id,label,'变形器','ubik_maya_tools.host.painting:'+function,(source_id,),status='ready'))
    return registry
