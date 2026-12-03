"""Secondary (on-surface) controls: follicle-carried joints whose motion is cancelled by bindPreMatrix.

Source: MSTools/绑定/次级绑定小工具.mel (劲爆羊 SECtrl v1.1, 2015). Independent re-implementation.
"""
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .attachments import surface_shape

COLORS = {'red': 13, 'yellow': 17, 'blue': 6}
AXES = {'none': None, 'X': 0, 'Y': 1, 'Z': 2}


@dataclass
class SecondaryResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


def _long(node):
    return commands().ls(node, long=True)[0]


def _leaf(node):
    return node.rsplit('|', 1)[-1].rpartition(':')[2]


def create_secondary_controls(mesh='', mirror='none', color='red', size=.5, nodes=None):
    """167-396 行：复制模型并用 blendShape 跟随原模型，每个定位器生成毛囊、次级骨骼与球形控制器。"""
    cmds = commands()
    if mirror not in AXES or color not in COLORS:
        raise ValueError('镜像轴应为无、X、Y 或 Z，颜色应为红、黄或蓝。')
    if isinstance(size, bool) or not isinstance(size, (int, float)) or size <= 0:
        raise ValueError('控制器大小应为正数。')
    picked = resolve_nodes(nodes)
    locators = [n for n in picked if cmds.listRelatives(n, shapes=True, type='locator')]
    others = [n for n in picked if n not in locators]
    if not mesh:
        if len(others) != 1:
            raise ValueError('请载入目标模型，或同时选择一个模型和若干定位器。')
        mesh = others[0]
    shape = surface_shape(mesh, ('mesh',))
    transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    if not locators:
        raise ValueError('请选择至少一个定位器。')
    if not cmds.polyUVSet(shape, query=True, allUVSets=True):
        raise ValueError('模型需要有效 UV，毛囊按 UV 吸附表面。')
    for node in [transform] + locators:
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
    base = _leaf(transform)
    positions = [(_leaf(n), cmds.xform(n, query=True, worldSpace=True, translation=True), n) for n in locators]
    axis = AXES[mirror]
    if axis is not None:
        # 193-240 行：轴向坐标不为零的定位器生成镜像位置。
        for name, point, _ in list(positions):
            if abs(point[axis]) > 1e-6:
                mirrored = list(point)
                mirrored[axis] *= -1
                positions.append((name + '_mirror', mirrored, None))
    result = SecondaryResult()
    with atomic_undo_group('创建次级控制器'):
        system = _long(cmds.createNode('transform', name=base + '_SEC_system'))
        probe = cmds.createNode('closestPointOnMesh')
        cmds.connectAttr(shape + '.worldMesh[0]', probe + '.inMesh')
        copy = _long(cmds.duplicate(transform, name=base + '_copy', returnRootsOnly=True)[0])
        for child in cmds.listRelatives(copy, children=True, fullPath=True) or []:
            if cmds.nodeType(child) != 'mesh' or cmds.getAttr(child + '.intermediateObject'):
                cmds.delete(child)
        copy_uuid = cmds.ls(copy, uuid=True)[0]
        zero = _long(cmds.createNode('joint', name=base + '_zero_JNT'))
        cmds.blendShape(transform, copy, name=base + '_SEC_blend', weight=(0, 1))
        skin = cmds.skinCluster(zero, copy, toSelectedBones=True, maximumInfluences=1, normalizeWeights=1)[0]
        for index, (name, point, locator) in enumerate(positions, 1):
            cmds.setAttr(probe + '.inPosition', *point)
            u, v = cmds.getAttr(probe + '.parameterU'), cmds.getAttr(probe + '.parameterV')
            follicle_shape = cmds.createNode('follicle')
            follicle = _long(cmds.listRelatives(follicle_shape, parent=True)[0])
            follicle = _long(cmds.rename(follicle, f'{base}_sec_fol_{index}'))
            follicle_shape = cmds.listRelatives(follicle, shapes=True, fullPath=True)[0]
            for attr, value in (('simulationMethod', 0), ('degree', 1), ('sampleDensity', 0), ('template', 1),
                                ('parameterU', u), ('parameterV', v)):
                cmds.setAttr(follicle_shape + '.' + attr, value)
            cmds.connectAttr(shape + '.outMesh', follicle_shape + '.inputMesh')
            cmds.connectAttr(shape + '.worldMatrix[0]', follicle_shape + '.inputWorldMatrix')
            cmds.connectAttr(follicle_shape + '.outTranslate', follicle + '.translate')
            cmds.connectAttr(follicle_shape + '.outRotate', follicle + '.rotate')
            follicle = _long(cmds.parent(follicle, system)[0])
            # 289-309 行：次级骨骼放在毛囊下，parentInverseMatrix 接 bindPreMatrix 抵消毛囊位移。
            joint_group = _long(cmds.createNode('transform', name=f'{base}_sec_JNT_{index}_grp', parent=follicle))
            joint = _long(cmds.createNode('joint', name=f'{base}_sec_JNT_{index}', parent=joint_group))
            cmds.skinCluster(skin, edit=True, addInfluence=joint, weight=0, dropoffRate=10, polySmoothness=5, nurbsSamples=10)
            for plug in cmds.listConnections(joint + '.worldMatrix[0]', source=False, destination=True, plugs=True) or []:
                if plug.startswith(skin + '.matrix['):
                    cmds.connectAttr(joint + '.parentInverseMatrix[0]', skin + '.bindPreMatrix' + plug[len(skin + '.matrix'):], force=True)
            # 313-378 行：球面控制器（不参与渲染）放在毛囊下的组中，驱动次级骨骼。
            control = _long(cmds.sphere(name=f'{base}_{name}_sec_CTRL', radius=size, constructionHistory=False)[0])
            surface = cmds.listRelatives(control, shapes=True, fullPath=True)[0]
            for attr in ('castsShadows', 'receiveShadows', 'motionBlur', 'primaryVisibility', 'smoothShading',
                         'visibleInReflections', 'visibleInRefractions', 'doubleSided'):
                cmds.setAttr(surface + '.' + attr, 0)
            spokes = []
            for a in range(3):
                for s in (1, -1):
                    tip = [0, 0, 0]
                    tip[a] = s * size * 1.8
                    spokes += [tuple(tip), (0, 0, 0)]
            star = cmds.curve(degree=1, point=spokes)
            cmds.parent(cmds.listRelatives(star, shapes=True, fullPath=True)[0], control, shape=True, relative=True)
            cmds.delete(star)
            for item in cmds.listRelatives(control, shapes=True, fullPath=True):
                cmds.setAttr(item + '.overrideEnabled', True)
                cmds.setAttr(item + '.overrideColor', COLORS[color])
            control_group = _long(cmds.createNode('transform', name=f'{base}_{name}_sec_CTRL_GRP', parent=follicle))
            control = _long(cmds.parent(control, control_group, relative=True)[0])
            for attr in ('translate', 'rotate', 'scale'):
                cmds.connectAttr(control + '.' + attr, joint + '.' + attr)
            if locator:
                cmds.setAttr(locator + '.visibility', 0)
                cmds.parent(locator, system)
            result.changed.append(control)
        cmds.setAttr(transform + '.visibility', 0)
        cmds.setAttr(zero + '.visibility', 0)
        cmds.parent(zero, system)
        cmds.delete(probe)
        cmds.select(result.changed, replace=True)
    result.details = {'system': system, 'copy': cmds.ls(copy_uuid, long=True)[0], 'skin': skin}
    result.message = f'工具已创建 {len(result.changed)} 个次级控制器。原模型已隐藏，新模型为 {result.details["copy"]}。次级骨骼初始权重为 0，需要绘制权重。'
    return result
