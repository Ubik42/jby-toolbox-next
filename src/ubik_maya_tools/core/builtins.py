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
    ):
        registry.register(ToolSpec(tool_id, label, category,
                          f'ubik_maya_tools.features.{module}:{function}',
                          (source_id,), status='ready'))
    return registry
