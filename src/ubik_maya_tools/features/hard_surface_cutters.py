"""Live boolean cutter stack: base mesh, cutters, arrays, mirror, display and bake (batch 032).

Sources (read only, independently reimplemented; no license in the files):
- speedCut 1.62, Joe Wu / im3djoe.com (MSTools/建模/speedCut-1.62.py, 5054 lines, PyMEL UI).
- speedCut+ 1.0.2 CN, same author, earlier version (MSTools/建模/speedCut+1.0.2-CN.py, 3013 lines).
- CreasePlus cpTglBox / cpTglBoolv (CreasePlus.mel 684-713) for cutter display.

speedCut setCutterBaseMesh (speedCut-1.62.py 4960-5052) hides the base mesh and chains three
polyCBoolOp nodes (subtract -> union -> after-cut subtract) whose extra inputs are the cutters'
outMesh and worldMatrix (fixBoolNodeConnection 1922-1982). Tiny placeholder cubes keep each node
at two inputs, because polyCBoolOp outputs nothing with one input. Here a boolean node exists only
while it has cutters; with no cutters a transformGeometry node passes the base through in world
space, so no placeholder geometry is needed. Chained nodes take inputMat[0] from an identity
fourByFourMatrix node (a set value would be lost when Maya undoes the multi element).
"""
from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, by_uuid, require_editable, shapes, transforms, uuid_of, world_bbox

OPERATIONS = (('subtract', 2), ('union', 1), ('cut', 2))
OP_ATTR = {'subtract': 'hsStackSubtract', 'union': 'hsStackUnion', 'cut': 'hsStackCut'}
OP_COLOR = {'subtract': 13, 'union': 6, 'cut': 17}
AXIS_INDEX = {'x': 0, 'y': 1, 'z': 2}


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _link(base, name):
    cmds = commands()
    if not cmds.attributeQuery(name, node=base, exists=True):
        return None
    found = cmds.listConnections(f'{base}.{name}', source=True, destination=False) or []
    return cmds.ls(found[0], long=True)[0] if found else None


def _set_link(base, name, node):
    cmds = commands()
    if not cmds.attributeQuery(name, node=base, exists=True):
        cmds.addAttr(base, longName=name, attributeType='message')
    cmds.connectAttr(node + '.message', f'{base}.{name}', force=True)


def _is_base(node):
    return commands().attributeQuery('hsStackResult', node=node, exists=True) and bool(_link(node, 'hsStackResult'))


def stack_base(node):
    """Return the stack base for a base, result or connected cutter transform, else None."""
    cmds = commands()
    if _is_base(node):
        return node
    for plug in cmds.listConnections(node + '.message', plugs=True, destination=True, source=False) or []:
        owner, attr = plug.split('.', 1)
        if attr == 'hsStackResult':
            return cmds.ls(owner, long=True)[0]
    for op_node in _cutter_ops(node):
        for plug in cmds.listConnections(op_node + '.message', plugs=True, destination=True, source=False) or []:
            owner, attr = plug.split('.', 1)
            if attr in OP_ATTR.values():
                return cmds.ls(owner, long=True)[0]
    return None


def _shape(node):
    return shapes(node, 'mesh')[0]


def _instance_plug(node):
    """worldMatrix plug of this transform's instance of its mesh shape."""
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(node)
    path = selection.getDagPath(0)
    path.extendToShape()
    return f'{_shape(node)}.worldMatrix[{path.instanceNumber()}]'


def _cutter_ops(node):
    cmds = commands()
    shape_list = shapes(node, 'mesh')
    if not shape_list:
        return []
    found = cmds.listConnections(shape_list[0] + '.outMesh', source=False, destination=True, type='polyCBoolOp') or []
    return list(dict.fromkeys(found))


def _owner(matrix_plug):
    """Transform of the instance whose worldMatrix[k] feeds a boolean input."""
    from maya.api import OpenMaya as om
    cmds = commands()
    sources = cmds.listConnections(matrix_plug, source=True, destination=False, plugs=True) or []
    if not sources:
        return None
    shape, attr = sources[0].split('.', 1)
    number = int(attr[attr.index('[') + 1:-1]) if '[' in attr else 0
    selection = om.MSelectionList()
    selection.add(shape)
    for path in om.MDagPath.getAllPathsTo(selection.getDependNode(0)):
        if path.instanceNumber() == number:
            path.pop()
            return path.fullPathName()
    return None


def _inputs(op_node):
    """{index: cutter transform} for indices >= 1 of a boolean node."""
    cmds = commands()
    result = {}
    for index in cmds.getAttr(op_node + '.inputPoly', multiIndices=True) or []:
        if index == 0:
            continue
        owner = _owner(f'{op_node}.inputMat[{index}]')
        if owner:
            result[index] = owner
    return result


def stack_cutters(base):
    """[(cutter, operation, boolean node, index)] of a stack."""
    result = []
    for name, _ in OPERATIONS:
        op_node = _link(base, OP_ATTR[name])
        if op_node:
            result.extend((cutter, name, op_node, index) for index, cutter in _inputs(op_node).items())
    return result


def _disconnect(cutter):
    cmds = commands()
    shape = _shape(cutter)
    for op_node in _cutter_ops(cutter):
        for index, owner in _inputs(op_node).items():
            if owner == cutter:
                for attr in ('inputPoly', 'inputMat'):
                    plug = f'{op_node}.{attr}[{index}]'
                    for source in cmds.listConnections(plug, source=True, destination=False, plugs=True) or []:
                        cmds.disconnectAttr(source, plug)
                    cmds.removeMultiInstance(plug, b=True)
    return shape


def _rewire(base):
    """Chain the boolean nodes that still have cutters; delete empty ones (see module doc)."""
    cmds = commands()
    shape = _shape(base)
    chain = []
    for name, code in OPERATIONS:
        op_node = _link(base, OP_ATTR[name])
        if op_node and not _inputs(op_node):
            cmds.delete(op_node)
            op_node = None
        if op_node:
            chain.append(op_node)
    result_shape = _shape(_link(base, 'hsStackResult'))
    previous = None
    for op_node in chain:
        if previous is None:
            cmds.connectAttr(shape + '.outMesh', op_node + '.inputPoly[0]', force=True)
            cmds.connectAttr(shape + '.worldMatrix[0]', op_node + '.inputMat[0]', force=True)
        else:
            cmds.connectAttr(previous + '.output', op_node + '.inputPoly[0]', force=True)
            cmds.connectAttr(_link(base, 'hsStackIdentity') + '.output', op_node + '.inputMat[0]', force=True)
        previous = op_node
    source = previous + '.output' if previous else _link(base, 'hsStackPass') + '.outputGeometry'
    cmds.connectAttr(source, result_shape + '.inMesh', force=True)


def _connect(base, cutter, operation):
    cmds = commands()
    op_node = _link(base, OP_ATTR[operation])
    if not op_node:
        op_node = cmds.createNode('polyCBoolOp', name=_short(base) + '_' + operation + 'Bool')
        cmds.setAttr(op_node + '.operation', dict(OPERATIONS)[operation])
        cmds.setAttr(op_node + '.classification', 1)
        _set_link(base, OP_ATTR[operation], op_node)
        op_node = cmds.ls(op_node, long=True)[0]
    used = cmds.getAttr(op_node + '.inputPoly', multiIndices=True) or [0]
    index = max(max(used), 0) + 1
    cmds.connectAttr(_shape(cutter) + '.outMesh', f'{op_node}.inputPoly[{index}]', force=True)
    cmds.connectAttr(_instance_plug(cutter), f'{op_node}.inputMat[{index}]', force=True)


def _cutter_look(cutter, operation):
    cmds = commands()
    if not cmds.attributeQuery('hsCutterOp', node=cutter, exists=True):
        cmds.addAttr(cutter, longName='hsCutterOp', dataType='string')
    cmds.setAttr(cutter + '.hsCutterOp', operation or '', type='string')
    shape = _shape(cutter)
    cutter_on = operation is not None
    for attr, value in (('overrideEnabled', cutter_on), ('overrideShading', not cutter_on),
                        ('castsShadows', not cutter_on), ('receiveShadows', not cutter_on),
                        ('primaryVisibility', not cutter_on)):
        cmds.setAttr(f'{shape}.{attr}', value)
    if cutter_on:
        cmds.setAttr(shape + '.overrideColor', OP_COLOR[operation])


def setup_cutter_stack(nodes=None):
    """Make the selected mesh the base of a live cutter stack (speedCut setCutterBaseMesh)."""
    cmds = commands()
    items = transforms(nodes, 'mesh', '请选择一个模型作为切割基础模型。')
    if len(items) != 1:
        raise ValueError('请只选择一个基础模型。')
    base = items[0]
    if stack_base(base):
        raise ValueError('该模型已属于一个切割栈。')
    require_editable([base])
    if not cmds.getAttr(base + '.visibility', settable=True):
        raise ValueError('基础模型的显示属性已锁定或有连接。')
    name = _short(base)
    result = ModelingResult()
    with atomic_undo_group('建立切割栈', restore_selection=False):
        base_id = uuid_of(base)
        group = cmds.group(empty=True, world=True, name=name + '_hsStack')
        result_node = cmds.createNode('transform', name=name + '_result', parent=group)
        result_shape = cmds.createNode('mesh', name=name + '_resultShape', parent=result_node)
        cutters = cmds.createNode('transform', name=name + '_cutters', parent=group)
        passthrough = cmds.createNode('transformGeometry', name=name + '_hsPass')
        identity = cmds.createNode('fourByFourMatrix', name=name + '_hsIdentity')
        base = by_uuid(base_id)
        shape = _shape(base)
        cmds.connectAttr(shape + '.outMesh', passthrough + '.inputGeometry')
        cmds.connectAttr(shape + '.worldMatrix[0]', passthrough + '.transform')
        engines = cmds.listConnections(shape, type='shadingEngine') or ['initialShadingGroup']
        cmds.sets(result_shape, edit=True, forceElement=engines[0])
        _set_link(base, 'hsStackResult', result_node)
        _set_link(base, 'hsStackCutters', cutters)
        _set_link(base, 'hsStackPass', passthrough)
        _set_link(base, 'hsStackIdentity', identity)
        _rewire(base)
        cmds.setAttr(base + '.visibility', 0)
        result_node = cmds.ls(result_node, long=True)[0]
        cmds.select(result_node)
        result.changed = [base, result_node]
        result.details.append({'base': base, 'result': result_node, 'cutters': cmds.ls(cutters, long=True)[0]})
    result.message = f'已建立切割栈：{_short(result_node)}。'
    return result


def add_cutters(operation='subtract', box_size=0.3, nodes=None):
    """Connect cutters to the stack, change their operation, or detach them.

    Select the base or its result first, then cutter meshes. Without cutters a box cutter of
    box_size x the largest base dimension is created at the base centre (speedCut goPressCutter,
    4392-4508). Connected cutters change operation (cutterType 1888-1920); 'detach' disconnects
    them and restores normal display.
    """
    cmds = commands()
    if operation not in ('subtract', 'union', 'cut', 'detach'):
        raise ValueError('请选择切割方式。')
    if box_size <= 0:
        raise ValueError('切割盒尺寸比例应大于 0。')
    items = transforms(nodes, 'mesh', '请先选择切割栈的基础模型或结果，再选择切割模型。')
    base = next((n for n in items if stack_base(n) and n in (stack_base(n), _link(stack_base(n), 'hsStackResult'))),
                None)
    base = stack_base(base) if base else None
    if not base:
        cutter_bases = {stack_base(n) for n in items} - {None}
        if len(cutter_bases) != 1:
            raise ValueError('请先选择切割栈的基础模型或结果（可用“建立切割栈”创建）。')
        base = cutter_bases.pop()
    result_node = _link(base, 'hsStackResult')
    cutters = [n for n in items if n not in (base, result_node)]
    require_editable(cutters)
    if operation == 'detach' and not cutters:
        raise ValueError('请选择要断开的切割模型。')
    result = ModelingResult()
    with atomic_undo_group('添加切割模型', restore_selection=False):
        base_id = uuid_of(base)
        if not cutters:
            box = world_bbox(result_node)
            size = max(box[3] - box[0], box[4] - box[1], box[5] - box[2]) * box_size
            cube = cmds.polyCube(width=size, height=size, depth=size, name='hsCutter1', constructionHistory=False)[0]
            cmds.xform(cube, worldSpace=True, translation=[(box[i] + box[i + 3]) * .5 for i in range(3)])
            cutters = [cmds.ls(cube, long=True)[0]]
        cutter_ids = [uuid_of(c) for c in cutters]
        for cutter_id in cutter_ids:
            _disconnect(by_uuid(cutter_id))
        base = by_uuid(base_id)
        group = _link(base, 'hsStackCutters')
        for cutter_id in cutter_ids:
            cutter = by_uuid(cutter_id)
            if operation == 'detach':
                _cutter_look(cutter, None)
            else:
                parent = cmds.listRelatives(cutter, parent=True, fullPath=True) or []
                if group and parent[:1] != [group]:
                    cmds.parent(cutter, group)
                cutter = by_uuid(cutter_id)
                _connect(base, cutter, operation)
                _cutter_look(cutter, operation)
            result.changed.append(by_uuid(cutter_id))
        _rewire(by_uuid(base_id))
        cmds.select(result.changed)
    result.details.append({'base': by_uuid(base_id), 'operation': operation})
    result.message = f'已处理 {len(result.changed)} 个切割模型（{operation}）。'
    return result


def _display_targets(nodes):
    """Cutters of stacks or of live polyCBoolOp results related to the selection."""
    cmds = commands()
    items = transforms(nodes, 'mesh', '请选择切割栈、布尔结果或切割模型。')
    cutters, selected = [], []
    for node in items:
        base = stack_base(node)
        if base:
            cutters.extend(c for c, _, _, _ in stack_cutters(base))
            if node not in (base, _link(base, 'hsStackResult')):
                selected.append(node)
            continue
        for op_node in cmds.ls(cmds.listHistory(node) or [], type='polyCBoolOp'):
            found = _inputs(op_node).values()
            cutters.extend(found)
        if _cutter_ops(node):
            cutters.append(node)
            selected.append(node)
    return list(dict.fromkeys(cutters)), selected


def cutter_display(mode='toggle', nodes=None):
    """Show, hide, isolate or box-display cutters.

    speedCut hideAllCutter / showAllCutter / hideUnSelectedCutters (3717-3790); CreasePlus
    cpTglBoolv (hide/show) and cpTglBox (overrideLevelOfDetail bounding box), MEL 684-713.
    """
    cmds = commands()
    if mode not in ('toggle', 'show', 'hide', 'only_selected', 'box', 'full'):
        raise ValueError('请选择显示方式。')
    cutters, selected = _display_targets(nodes)
    if not cutters:
        raise ValueError('没有找到切割模型。')
    require_editable(cutters)
    result = ModelingResult()
    with atomic_undo_group('切割模型显示'):
        visible = any(cmds.getAttr(c + '.visibility') for c in cutters)
        for cutter in cutters:
            if mode in ('box', 'full'):
                shape = _shape(cutter)
                cmds.setAttr(shape + '.overrideEnabled', 1)
                cmds.setAttr(shape + '.overrideLevelOfDetail', 1 if mode == 'box' else 0)
            else:
                show = {'toggle': not visible, 'show': True, 'hide': False,
                        'only_selected': cutter in selected}[mode]
                cmds.setAttr(cutter + '.visibility', show)
            result.changed.append(cutter)
    result.message = f'已设置 {len(result.changed)} 个切割模型的显示。'
    return result


def _rotated(node, index, degrees, centre):
    """World matrix of node rotated about a world axis through centre."""
    import math
    from maya.api import OpenMaya as om
    matrix = om.MMatrix(commands().xform(node, query=True, worldSpace=True, matrix=True))
    angles = [0.0, 0.0, 0.0]
    angles[index] = math.radians(degrees)
    rotation = om.MEulerRotation(*angles).asMatrix()
    to_origin, back = om.MTransformationMatrix(), om.MTransformationMatrix()
    to_origin.setTranslation(om.MVector(*centre) * -1, om.MSpace.kTransform)
    back.setTranslation(om.MVector(*centre), om.MSpace.kTransform)
    return list(matrix * to_origin.asMatrix() * rotation * back.asMatrix())


def cutter_array(mode='linear', count=3, axis='x', spacing=1.5, instance=True, nodes=None):
    """Linear or radial copies of cutters, connected with the same operation.

    instLinearAdd (505-593): instances offset by bbox length x spacing along an axis;
    instRadAdd (688-800): count instances rotated 360/count about an axis. The radial centre is
    the base centre for stack cutters and the world origin otherwise. Arrays are static copies
    (the original keeps expressions and an ArrayGrp; instBake 831-898 bakes them).
    """
    cmds = commands()
    if mode not in ('linear', 'radial') or axis not in AXIS_INDEX:
        raise ValueError('请选择阵列方式和轴向。')
    if not 2 <= count <= 500:
        raise ValueError('数量应在 2 到 500 之间。')
    items = transforms(nodes, 'mesh', '请选择切割模型。')
    require_editable(items)
    index = AXIS_INDEX[axis]
    result = ModelingResult()
    with atomic_undo_group('切割模型阵列'):
        for source in items:
            base = stack_base(source)
            if base and source in (base, _link(base, 'hsStackResult')):
                result.skipped[source] = '基础模型和结果不能阵列。'
                continue
            operation = next((op for c, op, _, _ in stack_cutters(base) if c == source), None) if base else None
            box = world_bbox(source)
            length = (box[index + 3] - box[index]) * spacing
            if base:
                base_box = world_bbox(_link(base, 'hsStackResult'))
                centre = [(base_box[i] + base_box[i + 3]) * .5 for i in range(3)]
            else:
                centre = [0.0, 0.0, 0.0]
            source_id = uuid_of(source)
            for step in range(1, count):
                source = by_uuid(source_id)
                copy = cmds.instance(source)[0] if instance else cmds.duplicate(source, returnRootsOnly=True)[0]
                copy = cmds.ls(copy, long=True)[0]
                if mode == 'linear':
                    move = [0.0, 0.0, 0.0]
                    move[index] = length * step
                    cmds.move(*move, copy, relative=True, worldSpace=True)
                else:
                    cmds.xform(copy, worldSpace=True, matrix=_rotated(copy, index, 360.0 / count * step, centre))
                if operation:
                    _connect(base, copy, operation)
                result.changed.append(copy)
            if base:
                _rewire(base)
    if not result.changed:
        raise ValueError('没有可阵列的模型：' + '；'.join(result.skipped.values()))
    result.message = f'已创建 {len(result.changed)} 个阵列副本。'
    return result


def mirror_cutters(axis='x', nodes=None):
    """Mirror stack cutters across the base centre and connect the copies (cutterMirrorOver 3828-3857)."""
    from .mesh_modeling import _reflect
    cmds = commands()
    if axis not in AXIS_INDEX:
        raise ValueError('请选择镜像轴向。')
    items = transforms(nodes, 'mesh', '请选择切割栈中的切割模型。')
    pairs = []
    for node in items:
        base = stack_base(node)
        operation = next((op for c, op, _, _ in stack_cutters(base) if c == node), None) if base else None
        if operation:
            pairs.append((node, base, operation))
    if not pairs:
        raise ValueError('请选择切割栈中的切割模型。')
    result = ModelingResult()
    with atomic_undo_group('镜像切割模型'):
        for cutter, base, operation in pairs:
            box = world_bbox(_link(base, 'hsStackResult'))
            centre = [(box[i] + box[i + 3]) * .5 for i in range(3)]
            copy = cmds.ls(cmds.duplicate(cutter, returnRootsOnly=True)[0], long=True)[0]
            cmds.xform(copy, worldSpace=True, matrix=_reflect(cutter, axis, centre))
            cmds.makeIdentity(copy, apply=True, translate=True, rotate=True, scale=True, preserveNormals=True)
            cmds.xform(copy, centerPivots=True)
            _connect(base, copy, operation)
            _cutter_look(copy, operation)
            _rewire(base)
            result.changed.append(copy)
    result.message = f'已镜像 {len(result.changed)} 个切割模型。'
    return result


def bake_cutters(mode='all', nodes=None):
    """Bake the stack result into the base mesh, or output a finished copy.

    bakeCutter (2944-3102): 'all' makes the boolean result the new base and moves the cutters
    to a hidden bake group; 'except_selected' ('unselect') keeps the selected cutters live on
    the new base. 'finalize' is freeResultMesh (3239-3254): a standalone copy of the result,
    stack hidden. restoreCutter (3137-3219) is replaced by Maya undo.
    """
    cmds = commands()
    if mode not in ('all', 'except_selected', 'finalize'):
        raise ValueError('请选择烘焙方式。')
    items = transforms(nodes, 'mesh', '请选择切割栈的基础模型、结果或切割模型。')
    bases = list(dict.fromkeys(b for b in (stack_base(n) for n in items) if b))
    if len(bases) != 1:
        raise ValueError('请选择一个切割栈。')
    base = bases[0]
    keep = [n for n in items if n not in (base, _link(base, 'hsStackResult'))] if mode == 'except_selected' else []
    if mode == 'except_selected' and not keep:
        raise ValueError('请选择要保留的切割模型。')
    require_editable([base])
    name = _short(base)
    result = ModelingResult()
    with atomic_undo_group('烘焙切割栈', restore_selection=False):
        base_id = uuid_of(base)
        result_node = _link(base, 'hsStackResult')
        if mode == 'finalize':
            done = cmds.duplicate(result_node, returnRootsOnly=True, name=name + '_done')[0]
            done = cmds.parent(done, world=True)[0]
            cmds.setAttr(cmds.listRelatives(result_node, parent=True, fullPath=True)[0] + '.visibility', 0)
            result.changed.append(cmds.ls(done, long=True)[0])
            cmds.select(result.changed)
            result.message = f'已输出最终模型：{_short(result.changed[0])}。'
            return result
        kept = [(uuid_of(c), op) for c, op, _, _ in stack_cutters(base) if c in keep]
        for cutter_id, _ in kept:
            _disconnect(by_uuid(cutter_id))
        _rewire(by_uuid(base_id))
        base = by_uuid(base_id)
        snapshot = cmds.duplicate(_link(base, 'hsStackResult'), returnRootsOnly=True)[0]
        local = cmds.createNode('transformGeometry')
        cmds.setAttr(local + '.transform', cmds.getAttr(base + '.worldInverseMatrix[0]'), type='matrix')
        cmds.connectAttr(_shape(snapshot) + '.outMesh', local + '.inputGeometry')
        cmds.connectAttr(local + '.outputGeometry', _shape(base) + '.inMesh', force=True)
        cmds.delete(base, constructionHistory=True)
        cmds.delete(snapshot)
        base = by_uuid(base_id)
        baked = [c for c, _, _, _ in stack_cutters(base)]
        if baked:
            stack_group = cmds.listRelatives(_link(base, 'hsStackResult'), parent=True, fullPath=True)[0]
            bake_group = cmds.ls(stack_group + '|' + name + '_baked', long=True)
            if not bake_group:
                bake_group = [cmds.createNode('transform', name=name + '_baked', parent=stack_group)]
                cmds.setAttr(bake_group[0] + '.visibility', 0)
            baked_ids = [uuid_of(c) for c in baked]
            for cutter_id in baked_ids:
                _disconnect(by_uuid(cutter_id))
                cmds.parent(by_uuid(cutter_id), bake_group[0])
            result.details.append({'baked': [by_uuid(i) for i in baked_ids]})
        base = by_uuid(base_id)
        for cutter_id, operation in kept:
            _connect(base, by_uuid(cutter_id), operation)
        _rewire(base)
        result.changed.append(by_uuid(base_id))
        cmds.select(_link(base, 'hsStackResult'))
    result.message = '已烘焙切割栈，结果写入基础模型。'
    return result
