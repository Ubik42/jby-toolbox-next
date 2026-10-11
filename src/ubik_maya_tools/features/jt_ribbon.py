"""Native JT ribbon: surface -> skin -> follicles -> bind skeleton."""
from dataclasses import dataclass, field
from ..host.scene import commands, resolve_nodes, atomic_undo_group, OperationResult
from .controller_library import _long, _uid, _byid, _editable, _matrix_driver
from .attachments import surface_shape
from .spring_curves import _curve_shape
from .joints import name_value, positive, count_value
from .deformer_rigs import _meta, _link
from .jt_controllers import _locator, create_jt_controls, _cycle


@dataclass
class RibbonResult(OperationResult):
    surface: str = ''
    root: str = ''
    skin: str = ''
    base_curve: str = ''
    joints: list[str] = field(default_factory=list)
    drivers: list[str] = field(default_factory=list)
    controls: list[str] = field(default_factory=list)
    follicles: list[str] = field(default_factory=list)
    metadata: list[str] = field(default_factory=list)


def _follicle(shape, parent, name, u):
    cmds = commands()
    transform = cmds.createNode('transform', name=':'+name, parent=parent)
    cmds.setAttr(transform+'.inheritsTransform', False)
    follicle = cmds.createNode('follicle', name=':'+name+'Shape', parent=transform)
    cmds.connectAttr(shape+'.local', follicle+'.inputSurface')
    cmds.connectAttr(shape+'.worldMatrix[0]', follicle+'.inputWorldMatrix')
    cmds.connectAttr(follicle+'.outTranslate', transform+'.translate')
    cmds.connectAttr(follicle+'.outRotate', transform+'.rotate')
    cmds.setAttr(follicle+'.parameterU', u)
    cmds.setAttr(follicle+'.parameterV', .5)
    return _long(transform)


def create_jt_ribbon(source='', mode='auto', bind_count=6, driver_count=3,
                     width=.5, length=6., direction='Y', keep_curve=True,
                     create_controls=True, control_style='circle',
                     control_method='parent', scale_constraint=False,
                     parent_joint='', prefix='ribbon', nodes=None):
    cmds = commands()
    count_value(bind_count); count_value(driver_count)
    if bind_count < 2 or driver_count < 2:
        raise ValueError('绑定骨骼和驱动骨骼的数量都应至少为 2。')
    positive(width, '带子宽度'); positive(length, '带子长度'); name_value(prefix)
    if mode not in ('auto', 'curve', 'surface', 'empty') or direction not in 'XYZ' or len(direction) != 1:
        raise ValueError('输入方式或方向无效。')
    if control_style not in ('circle', 'surface_sphere') or control_method not in ('parent', 'point', 'parent_constraint', 'orient', 'connect'):
        raise ValueError('控制器形状或驱动方式无效。')
    parent = resolve_nodes([parent_joint])[0] if parent_joint else ''
    if parent:
        if cmds.nodeType(parent) != 'joint':
            raise ValueError('父骨架字段应指向一个关节。')
        _editable(parent)
    inputs = [] if mode == 'empty' else ([source] if source else (nodes if nodes is not None else cmds.ls(sl=True, long=True, objectsOnly=True)))
    if mode == 'auto' and not inputs:
        mode = 'empty'
    shape = ''; source_transform = ''
    if mode != 'empty':
        inputs = resolve_nodes(inputs)
        if len(inputs) != 1:
            raise ValueError('用户应提供一条曲线或一个 NURBS 曲面。')
        if mode == 'auto':
            shapes = [inputs[0]] if cmds.nodeType(inputs[0]) in ('nurbsCurve', 'nurbsSurface') else cmds.listRelatives(inputs[0], shapes=True, noIntermediate=True, fullPath=True) or []
            if len(shapes) != 1 or cmds.nodeType(shapes[0]) not in ('nurbsCurve', 'nurbsSurface'):
                raise ValueError('来源应具有一个可见的 NURBS 曲线或曲面形状。')
            mode = 'curve' if cmds.nodeType(shapes[0]) == 'nurbsCurve' else 'surface'
        shape = _curve_shape(inputs[0]) if mode == 'curve' else surface_shape(inputs[0], allowed=('nurbsSurface',))
        source_transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        if mode == 'surface' or not keep_curve:
            _editable(source_transform); _editable(shape)
        if mode == 'surface' and any(cmds.nodeType(n) == 'skinCluster' for n in cmds.listHistory(shape) or []):
            raise ValueError('来源曲面已有蒙皮。用户应提供尚未蒙皮的曲面。')
        if parent and (parent == source_transform or parent.startswith(source_transform+'|')):
            raise ValueError('父骨架位于来源对象内部，用户应选择外部骨架。')
    source_uid = _uid(source_transform) if source_transform else ''
    parent_uid = _uid(parent) if parent else ''
    axis = tuple(1 if i == 'XYZ'.index(direction) else 0 for i in range(3))
    out = RibbonResult()
    with atomic_undo_group('创建 JT Ribbon 绑定'):
        root = cmds.createNode('transform', name=':'+prefix+'_rig')
        root_uid = _uid(root)
        follicles_group = cmds.createNode('transform', name=':'+prefix+'_follicles', parent=root)
        drivers_group = cmds.createNode('transform', name=':'+prefix+'_drivers', parent=root)
        if mode == 'curve':
            base = cmds.duplicateCurve(shape, constructionHistory=False, local=False, name=':'+prefix+'_base')[0]
            cmds.xform(base, ws=True, matrix=cmds.xform(source_transform, q=True, ws=True, matrix=True))
            cmds.rebuildCurve(base, constructionHistory=False, spans=bind_count, degree=3, keepRange=0)
            a = cmds.duplicate(base, returnRootsOnly=True)[0]
            b = cmds.duplicate(base, returnRootsOnly=True)[0]
            cmds.move(*(v*width/2 for v in axis), a, relative=True, worldSpace=True)
            cmds.move(*(-v*width/2 for v in axis), b, relative=True, worldSpace=True)
            surface = cmds.loft(b, a, constructionHistory=False, reverseSurfaceNormals=True, name=':'+prefix+'_surface')[0]
            cmds.rebuildSurface(surface, constructionHistory=False, spansU=bind_count, spansV=1, degreeU=3, degreeV=3, keepRange=0)
            cmds.delete(a, b)
        elif mode == 'surface':
            surface = source_transform
            domain = cmds.getAttr(shape+'.minMaxRangeV')[0]
            base = cmds.duplicateCurve(surface+'.v['+str((domain[0]+domain[1])/2)+']', constructionHistory=False, local=False, name=':'+prefix+'_base')[0]
        else:
            surface = cmds.nurbsPlane(name=':'+prefix+'_surface', axis=axis, width=length, lengthRatio=width/length, patchesU=bind_count, patchesV=1, degree=3, constructionHistory=False)[0]
            base = cmds.duplicateCurve(surface+'.v[0.5]', constructionHistory=False, local=False, name=':'+prefix+'_base')[0]
        surface = _long(cmds.parent(surface, root, absolute=True)[0]); surface_uid = _uid(surface)
        shape = surface_shape(surface, allowed=('nurbsSurface',))
        # A direction parallel to the curve can collapse the loft to a line.
        from maya.api import OpenMaya as om
        selection = om.MSelectionList(); selection.add(shape)
        fn = om.MFnNurbsSurface(selection.getDagPath(0))
        if fn.area() <= 1e-8:
            raise ValueError('曲面面积为零。用户应选择与曲线方向不同的扩展轴。')
        base_uid = _uid(base)
        if keep_curve:
            cmds.parent(base, root, absolute=True)
        else:
            cmds.delete(base)
            base_uid = ''
            if mode == 'curve':
                cmds.delete(_byid(source_uid)); source_uid = ''
        bind_ids = []; follicle_ids = []; driver_ids = []; loc_ids = []
        global_scale = cmds.createNode('decomposeMatrix', name=':'+prefix+'_globalScale')
        cmds.connectAttr(root+'.worldMatrix[0]', global_scale+'.inputMatrix')
        for i in range(bind_count):
            fol = _follicle(shape, follicles_group, prefix+f'_follicle_{i+1:02d}', i/(bind_count-1))
            cmds.connectAttr(global_scale+'.outputScale', fol+'.scale')
            follicle_ids.append(_uid(fol))
            group = cmds.createNode('transform', name=':'+prefix+f'_bind_{i+1:02d}_offset', parent=fol)
            loc = _locator(prefix+f'_bind_{i+1:02d}_locator', width/2)
            loc = cmds.parent(loc, group, relative=True)[0]
            cmds.setAttr(cmds.listRelatives(loc, shapes=True, fullPath=True)[0]+'.visibility', False)
            joint = cmds.createNode('joint', name=':'+prefix+f'_bind_{i+1:02d}', parent=loc)
            cmds.setAttr(joint+'.radius', width/2); bind_ids.append(_uid(joint))
        for i in range(driver_count):
            temp = _follicle(shape, follicles_group, prefix+'_temporary', i/(driver_count-1))
            matrix = cmds.xform(temp, q=True, ws=True, matrix=True)
            cmds.delete(temp)
            group = cmds.createNode('transform', name=':'+prefix+f'_driver_{i+1:02d}_offset', parent=drivers_group)
            cmds.xform(group, ws=True, matrix=matrix)
            loc = _locator(prefix+f'_driver_{i+1:02d}_locator', width)
            loc = cmds.parent(loc, group, relative=True)[0]; loc_ids.append(_uid(loc))
            joint = cmds.createNode('joint', name=':'+prefix+f'_driver_{i+1:02d}', parent=loc)
            cmds.setAttr(joint+'.radius', width); driver_ids.append(_uid(joint))
        skin = cmds.skinCluster([_byid(u) for u in driver_ids], surface, toSelectedBones=True,
                                normalizeWeights=1, maximumInfluences=3, name=':'+prefix+'_skin')[0]
        # Skin operates in the rig's initial world frame. Global rig motion
        # belongs to the geometry parent and must not deform the CVs again.
        root_matrix = cmds.xform(root, q=True, ws=True, matrix=True)
        for i, uid in enumerate(driver_ids):
            matrix = cmds.createNode('multMatrix', name=':'+prefix+f'_driver_{i+1:02d}_rigMatrix')
            cmds.connectAttr(_byid(uid)+'.worldMatrix[0]', matrix+'.matrixIn[0]')
            cmds.connectAttr(root+'.worldInverseMatrix[0]', matrix+'.matrixIn[1]')
            cmds.setAttr(matrix+'.matrixIn[2]', *root_matrix, type='matrix')
            cmds.connectAttr(matrix+'.matrixSum', skin+f'.matrix[{i}]', force=True)
        control_ids = []
        if create_controls:
            controls_group = cmds.createNode('transform', name=':'+prefix+'_controls', parent=root)
            controls = create_jt_controls(style=control_style, radius=width, method=control_method,
                                         scale_constraint=scale_constraint, nodes=[_byid(u) for u in loc_ids])
            control_ids = [_uid(n) for n in controls.controls]
            for group in controls.groups:
                cmds.parent(group, controls_group, absolute=True)
            out.metadata.extend(controls.metadata)
        if parent_uid:
            # A common parent moves the surface and drivers together. Bind bones
            # remain direct skeleton children and follow world-space follicles.
            cmds.parent(_byid(root_uid), _byid(parent_uid), absolute=True)
            for bind_uid, follicle_uid in zip(bind_ids, follicle_ids):
                joint = _byid(bind_uid)
                old_group = cmds.listRelatives(cmds.listRelatives(joint, parent=True, fullPath=True)[0], parent=True, fullPath=True)[0]
                joint = _long(cmds.parent(joint, _byid(parent_uid), relative=True)[0])
                cmds.setAttr(joint+'.jointOrient', 0, 0, 0)
                cmds.setAttr(joint+'.segmentScaleCompensate', False)
                _matrix_driver(_byid(follicle_uid), joint, _byid(parent_uid))
                cmds.delete(old_group)
        meta = _meta(prefix, 'jt-ribbon-v1'); out.metadata.append(meta)
        for role, obj in [('root', _byid(root_uid)), ('surface', _byid(surface_uid)), ('skin', skin)]:
            _link(meta, role, obj)
        for role, identities in [('bindJoints', bind_ids), ('driverJoints', driver_ids), ('follicles', follicle_ids), ('controls', control_ids)]:
            for i, uid in enumerate(identities):
                _link(meta, role, _byid(uid), i)
        if source_uid and cmds.ls(source_uid): _link(meta, 'source', _byid(source_uid))
        if base_uid: _link(meta, 'baseCurve', _byid(base_uid))
        if parent_uid: _link(meta, 'parentJoint', _byid(parent_uid))
        _cycle([_byid(uid)+'.translateX' for uid in bind_ids+driver_ids])
        out.root = _byid(root_uid); out.surface = _byid(surface_uid); out.skin = skin
        out.base_curve = _byid(base_uid) if base_uid else ''
        out.joints = [_byid(u) for u in bind_ids]; out.drivers = [_byid(u) for u in driver_ids]
        out.controls = [_byid(u) for u in control_ids]; out.follicles = [_byid(u) for u in follicle_ids]
        out.changed = [out.root, out.surface, out.skin]+out.joints+out.drivers+out.controls
    return out
