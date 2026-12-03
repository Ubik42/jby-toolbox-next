"""nHair dynamic rope from a curve (batch 024).

Source (read only, independently reimplemented): MayaDynamicRope_Tool 1.0
(MSTools/建模/自动绑绳子工具.py, 352 lines, decompiled Python 2 text, author QQ 2384230095,
no license). The original keeps the created nodes in module globals; this version records them
as message attributes on the rope group, so reset, finish and remove work after reopening a scene.
"""
from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, by_uuid, require_editable, shapes, transforms, uuid_of

LINKS = ('ropeSource', 'ropeCurve', 'ropeCircle', 'ropeSurface', 'ropePoly', 'ropeStart', 'ropeEnd',
         'ropeHair', 'ropeNucleus', 'ropeTessellate')


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _dag_ids():
    cmds = commands()
    nodes = (cmds.ls(dag=True, long=True) or []) + (cmds.ls(type=['nucleus', 'hairSystem', 'nRigid', 'dynamicConstraint'], long=True) or [])
    return set(cmds.ls(nodes, uuid=True) or [])


def _new(before, kind=None):
    cmds = commands()
    nodes = [by_uuid(i) for i in _dag_ids() - before]
    nodes = [n for n in nodes if n]
    return [n for n in nodes if kind is None or cmds.nodeType(n) == kind]


def _link(group, attr, node):
    cmds = commands()
    if not cmds.attributeQuery(attr, node=group, exists=True):
        cmds.addAttr(group, longName=attr, attributeType='message')
    cmds.connectAttr(node + '.message', group + '.' + attr, force=True)


def _linked(group, attr):
    cmds = commands()
    if not cmds.attributeQuery(attr, node=group, exists=True):
        return None
    found = cmds.listConnections(group + '.' + attr, source=True, destination=False) or []
    return cmds.ls(found[0], long=True)[0] if found else None


def _rope_groups(nodes):
    cmds = commands()
    groups = []
    for node in transforms(nodes, message='请选择绳子组或其中的控制物体。'):
        current = node
        while current:
            if cmds.attributeQuery('ropeCurve', node=current, exists=True):
                groups.append(current)
                break
            parent = cmds.listRelatives(current, parent=True, fullPath=True)
            current = parent[0] if parent else None
    groups = list(dict.fromkeys(groups))
    if not groups:
        raise ValueError('所选内容不属于动力学绳子。')
    return groups


def _sphere(radius, position, name):
    cmds = commands()
    sphere = cmds.polySphere(radius=radius, subdivisionsX=20, subdivisionsY=20, constructionHistory=False, name=name)[0]
    cmds.xform(sphere, worldSpace=True, translation=position)
    for axis in 'xyz':
        cmds.setAttr(f'{sphere}.r{axis}', lock=True)
    return cmds.ls(sphere, long=True)[0]


def create_rope(radius=1.0, u_number=20, v_number=200, substeps=3, collisions=4, friction=0.5, stretch=10.0,
                nodes=None):
    """Make the last selected curve a dynamic rope; earlier selected meshes become colliders.

    Original CreateDynamicRope (lines 8-110): duplicate and hide the curve, rebuild it to 200
    spans, makeCurvesDynamic, set nucleus subSteps and maxCollisionIterations, constrain the
    first and last CV to two spheres (createNConstraint transform), extrude a circle of the
    rope radius along the dynamic curve, tessellate with nurbsToPoly (uNumber, vNumber), set
    hair self collision, drag 0.5 and pointLock 0, make the other selected objects passive
    colliders with thickness = radius, and group the new nodes as <curve>Dynamic_G.
    """
    from maya import mel
    cmds = commands()
    if radius <= 0 or u_number < 3 or v_number < 1 or substeps < 1 or collisions < 1:
        raise ValueError('半径应大于 0，U 段数至少为 3，其余数值至少为 1。')
    items = transforms(nodes, message='请先选择碰撞模型（可选），最后选择绳子曲线。')
    source = items[-1]
    if not shapes(source, 'nurbsCurve') and not shapes(source, 'bezierCurve'):
        raise ValueError('最后选择的物体应为曲线。')
    colliders = [n for n in items[:-1] if shapes(n, 'mesh')]
    require_editable([source] + colliders)
    name = _short(source)
    result = ModelingResult()
    with atomic_undo_group('创建动力学绳子', restore_selection=False):
        start_ids = _dag_ids()
        source_id = uuid_of(source)
        work = cmds.duplicate(source, returnRootsOnly=True, name=name + '_dynInput')[0]
        work = cmds.ls(work, long=True)[0]
        if shapes(work, 'bezierCurve'):
            cmds.select(work)
            cmds.bezierCurveToNurbs()
        cmds.rebuildCurve(work, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                          keepRange=0, keepControlPoints=False, keepEndPoints=True, keepTangents=False,
                          spans=200, degree=3, tolerance=0.01)
        cmds.setAttr(source + '.visibility', 0)
        before = _dag_ids()
        cmds.select(work, replace=True)
        mel.eval('makeCurvesDynamic 2 { "1", "1", "0", "1", "0"};')
        nucleus = _new(before, 'nucleus')[0]
        hair = _new(before, 'hairSystem')[0]
        follicle = _new(before, 'follicle')[0]
        hair_id, nucleus_id = uuid_of(hair), uuid_of(nucleus)
        cmds.setAttr(nucleus + '.subSteps', substeps)
        cmds.setAttr(nucleus + '.maxCollisionIterations', collisions)
        out_shape = cmds.listConnections(follicle + '.outCurve', shapes=True, source=False, destination=True)[0]
        curve = cmds.listRelatives(out_shape, parent=True, fullPath=True)[0]
        curve_id = uuid_of(curve)
        cv_count = cmds.getAttr(out_shape + '.spans') + cmds.getAttr(out_shape + '.degree')
        ends = []
        for index, suffix in ((0, '_start'), (cv_count - 1, '_end')):
            position = cmds.pointPosition(f'{out_shape}.cv[{index}]', world=True)
            sphere = _sphere(radius * 1.5, position, name + suffix)
            ends.append(uuid_of(sphere))
            cmds.select(f'{by_uuid(curve_id)}.cv[{index}]', sphere, replace=True)
            mel.eval('createNConstraint transform 0;')
            cmds.addAttr(sphere, longName='ropeRest', attributeType='double3')
            for axis in 'XYZ':
                cmds.addAttr(sphere, longName='ropeRest' + axis, attributeType='double', parent='ropeRest')
            cmds.setAttr(sphere + '.ropeRest', *position, type='double3')
        curve = by_uuid(curve_id)
        circle = cmds.circle(center=(0, 0, 0), normal=(0, 1, 0), radius=radius, degree=3, sections=8,
                             constructionHistory=True, name=name + '_circle')[0]
        surface = cmds.extrude(circle, curve, constructionHistory=True, range=False, polygon=0, extrudeType=2,
                               useComponentPivot=1, fixedPath=True, useProfileNormal=True, rotation=0, scale=1,
                               reverseSurfaceIfPathReversed=True, name=name + '_nub')[0]
        cmds.setAttr(circle + '.visibility', 0)
        cmds.setAttr(surface + '.visibility', 0)
        poly = cmds.nurbsToPoly(surface, matchNormalDir=True, constructionHistory=True, format=2, polygonType=1,
                                uType=1, uNumber=u_number, vType=1, vNumber=v_number, name=name + '_poly')[0]
        tess = cmds.ls(cmds.listHistory(poly, pruneDagObjects=True) or [], type='nurbsTessellate')[0]
        for attr, value in (('clumpWidthScale[1].clumpWidthScale_Position', 1),
                            ('clumpWidthScale[1].clumpWidthScale_FloatValue', 1),
                            ('hairWidthScale[1].hairWidthScale_Position', 1),
                            ('hairWidthScale[1].hairWidthScale_FloatValue', 1),
                            ('selfCollide', 1), ('selfCollideWidthScale', radius * 200), ('solverDisplay', 0),
                            ('drag', .5), ('tangentialDrag', .5), ('friction', friction), ('stretchResistance', stretch)):
            cmds.setAttr(hair + '.' + attr, value)
        cmds.setAttr(follicle + '.pointLock', 0)
        if colliders:
            before = _dag_ids()
            cmds.select(colliders, replace=True)
            mel.eval('makeCollideNCloth')
            for rigid in _new(before, 'nRigid'):
                cmds.setAttr(rigid + '.thickness', radius)
        roots = [r for r in cmds.ls(assemblies=True, long=True) if uuid_of(r) not in start_ids]
        keep_visible = {by_uuid(i) for i in ends} | {cmds.ls(poly, long=True)[0]}
        for root in roots:
            if root not in keep_visible:
                cmds.setAttr(root + '.visibility', 0)
        poly_id, circle_id, surface_id, tess_id = uuid_of(poly), uuid_of(circle), uuid_of(surface), uuid_of(tess)
        group = cmds.group(roots, world=True, name=name + 'Dynamic_G')
        group = cmds.ls(group, long=True)[0]
        for attr, node_id in (('ropeCurve', curve_id), ('ropeCircle', circle_id), ('ropeSurface', surface_id),
                              ('ropePoly', poly_id), ('ropeStart', ends[0]), ('ropeEnd', ends[1])):
            _link(group, attr, by_uuid(node_id))
        _link(group, 'ropeSource', by_uuid(source_id))
        _link(group, 'ropeHair', by_uuid(hair_id))
        _link(group, 'ropeNucleus', by_uuid(nucleus_id))
        _link(group, 'ropeTessellate', by_uuid(tess_id))
        result.changed.append(group)
        result.details.extend([by_uuid(poly_id), by_uuid(ends[0]), by_uuid(ends[1])])
        cmds.select(result.details[1:])
    result.message = f'已创建动力学绳子 {_short(group)}。移动两端小球后播放动画进行解算。'
    return result


def reset_rope(nodes=None):
    """Go to the start frame and return the end spheres to their rest positions (RestoreInitial, lines 113-119)."""
    cmds = commands()
    groups = _rope_groups(nodes)
    result = ModelingResult()
    with atomic_undo_group('恢复绳子初始状态'):
        cmds.play(state=False)
        cmds.currentTime(cmds.playbackOptions(query=True, minTime=True))
        for group in groups:
            for attr in ('ropeStart', 'ropeEnd'):
                sphere = _linked(group, attr)
                if sphere:
                    cmds.xform(sphere, worldSpace=True, translation=cmds.getAttr(sphere + '.ropeRest')[0])
            result.changed.append(group)
    result.message = f'已恢复 {len(result.changed)} 根绳子的初始状态。'
    return result


def finish_rope(nodes=None):
    """Keep the current rope shape and delete the dynamics (BingoRope, lines 190-216).

    The dynamic curve, profile circle, extruded surface and polygon rope are kept and renamed
    <curve>_Curve/_circle/_nub/_Poly under <curve>_Rope; all other dynamic nodes and the
    original curve are deleted.
    """
    cmds = commands()
    groups = _rope_groups(nodes)
    require_editable(groups)
    result = ModelingResult()
    with atomic_undo_group('完成动力学绳子'):
        cmds.play(state=False)
        for group in groups:
            parts = {a: _linked(group, a) for a in LINKS}
            name = _short(parts['ropeSource'] or group).replace('Dynamic_G', '')
            keep = [parts[a] for a in ('ropeCurve', 'ropeCircle', 'ropeSurface', 'ropePoly')]
            if not all(keep):
                result.skipped[group] = '绳子缺少曲线或模型节点。'
                continue
            ids = [uuid_of(n) for n in keep]
            cmds.delete(keep[0], constructionHistory=True)
            rope = cmds.group(empty=True, world=True, name=name + '_Rope')
            rope_id = uuid_of(rope)
            for node_id, suffix in zip(ids, ('_Curve', '_circle', '_nub', '_Poly')):
                node = cmds.parent(by_uuid(node_id), by_uuid(rope_id))[0]
                cmds.rename(node, name + suffix)
            cmds.setAttr(by_uuid(ids[3]) + '.visibility', 1)
            doomed = [group] + [parts[a] for a in ('ropeHair', 'ropeNucleus', 'ropeSource') if parts[a]]
            cmds.delete([n for n in doomed if cmds.objExists(n)])
            result.changed.append(by_uuid(rope_id))
    result.message = f'已完成 {len(result.changed)} 根绳子。'
    return result


def remove_rope(nodes=None):
    """Delete the rope setup and show the original curve again (DeleteDynamic, lines 122-127)."""
    cmds = commands()
    groups = _rope_groups(nodes)
    require_editable(groups)
    result = ModelingResult()
    with atomic_undo_group('删除动力学绳子'):
        cmds.play(state=False)
        for group in groups:
            source = _linked(group, 'ropeSource')
            extra = [n for n in (_linked(group, 'ropeHair'), _linked(group, 'ropeNucleus')) if n]
            cmds.delete([group] + [n for n in extra if cmds.objExists(n)])
            if source and cmds.objExists(source):
                cmds.setAttr(source + '.visibility', 1)
                result.changed.append(source)
    result.message = f'已删除 {len(groups)} 根绳子的动力学设置。'
    return result
