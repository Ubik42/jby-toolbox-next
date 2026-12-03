"""Facial control board: outer frame, limited slider controls with text labels, template display toggle.

Source: animate8/绑定/表情控制框工具.mel (老船 · animate8.com). Independent re-implementation.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .joints import name_value

COUNTER = 'FrameHnum'
LABEL = 'faceSliderLabel'
KINDS = ('square', 'horizontal', 'vertical', 'eye')
COLOR = 22


@dataclass
class FaceFrameResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


def _long(node):
    return commands().ls(node, long=True)[0]


def _rect(x0, x1, y0, y1):
    return [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), (x0, y0, 0)]


def _rotate(points, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(x * c - y * s, x * s + y * c, z) for x, y, z in points]


def _outline_node(name, outlines, parent=None):
    """Degree-1 outlines replace the source's triple-knot cubic squares (93-103、128-144 行)."""
    cmds = commands()
    node = cmds.createNode('transform', name=name, parent=parent) if parent else cmds.createNode('transform', name=name)
    node = _long(node)
    for index, points in enumerate(outlines):
        temp = cmds.curve(degree=1, point=points)
        shape = cmds.listRelatives(temp, shapes=True, fullPath=True)[0]
        cmds.parent(shape, node, shape=True, relative=True)
        cmds.delete(temp)
    for index, shape in enumerate(cmds.listRelatives(node, shapes=True, fullPath=True)):
        cmds.rename(shape, node.rsplit('|', 1)[-1] + 'Shape' + (str(index) if index else ''))
    return node


def _frame(node):
    cmds = commands()
    if not cmds.attributeQuery(COUNTER, node=node, exists=True):
        raise ValueError('请选择由本工具创建的表情控制框（带有 FrameHnum 属性）。')
    reason = node_edit_reason(node)
    if reason:
        raise ValueError(reason)
    return node


def create_face_frame(name='name', size=6., nodes=None):
    """82-108 行：创建 <名字>_faceFrame 外框（外框与 0.975 倍内框两条形状）和计数属性。"""
    cmds = commands()
    name_value(name)
    if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size) or size <= 0:
        raise ValueError('外框尺寸应为正数。')
    frame_name = name + '_faceFrame'
    if cmds.objExists(frame_name):
        raise ValueError('当前名字已被使用，请使用其他名字。')
    with atomic_undo_group('创建表情控制框'):
        inner = size * .975
        frame = _outline_node(frame_name, [_rect(-size, size, -size, size), _rect(-inner, inner, -inner, inner)])
        cmds.addAttr(frame, longName=COUNTER, attributeType='long')
        cmds.select(frame, replace=True)
    return FaceFrameResult(changed=[frame], message=f'工具已创建表情控制框 {frame}。', details={'frame': frame})


def _control(name, radius, parent, shape_edit=None):
    cmds = commands()
    node = cmds.circle(name=name, normal=(0, 0, 1), radius=radius, constructionHistory=False)[0]
    node = _long(node)
    if shape_edit:
        shape_edit(node + '.cv[*]', node)
    node = _long(cmds.parent(node, parent, relative=True)[0])
    return node


def _lock(node, keep):
    cmds = commands()
    for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz', 'v'):
        if attr not in keep:
            cmds.setAttr(node + '.' + attr, lock=True, keyable=False, channelBox=False)


def _label(text, name, parent, center):
    """171-214 行：文字曲线合成一个节点，缩放 0.2，以包围盒中心对齐到控制框下方。"""
    cmds = commands()
    root = cmds.textCurves(constructionHistory=False, font='Times New Roman|h-13|w400|c0', text=text)[0]
    cmds.makeIdentity(root, apply=True, translate=True, rotate=True, scale=True)
    node = _long(cmds.createNode('transform', name=name, parent=parent))
    for shape in cmds.listRelatives(root, allDescendents=True, type='nurbsCurve', fullPath=True) or []:
        cmds.parent(shape, node, shape=True, relative=True)
    cmds.delete(root)
    cvs = [s + '.cv[*]' for s in cmds.listRelatives(node, shapes=True, fullPath=True)]
    box = cmds.exactWorldBoundingBox(node)
    middle = [(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, 0]
    cmds.scale(.2, .2, .2, cvs, pivot=middle, relative=True)
    cmds.move(center[0] - middle[0], center[1] - middle[1], 0, cvs, relative=True)
    cmds.addAttr(node, longName=LABEL, attributeType='bool', defaultValue=True)
    for shape in cmds.listRelatives(node, shapes=True, fullPath=True):
        cmds.rename(shape, name + 'Shape#')
    return node


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(label + '应为有限数值。')
    return float(value)


def add_face_slider(kind='square', control='faceCon', diagonal=False, v_min=-1., v_max=1., h_min=-1., h_max=1.,
                    label=True, frame='', nodes=None):
    """110-607 行：在控制框中加入方形、横向、竖向或眼睛控制钮，并限制移动范围。"""
    cmds = commands()
    if kind not in KINDS:
        raise ValueError('控制钮类型应为方形、横向、竖向或眼睛。')
    name_value(control)
    v_min, v_max, h_min, h_max = (_number(v, '限制值') for v in (v_min, v_max, h_min, h_max))
    if v_min > v_max or h_min > h_max:
        raise ValueError('限制的最小值不能大于最大值。')
    frames = resolve_nodes([frame] if frame else nodes)
    if len(frames) != 1:
        raise ValueError('请选择一个表情控制框。')
    board = _frame(frames[0])
    leaf = board.rsplit('|', 1)[-1]
    prefix = leaf[:-len('faceFrame')] if leaf.endswith('faceFrame') else leaf + '_'
    names = [prefix + control] + ([prefix + control + 'Up', prefix + control + 'Down'] if kind == 'eye' else [])
    if any(cmds.objExists(n) for n in names):
        raise ValueError('控制钮名称已被使用：' + prefix + control)
    count = cmds.getAttr(board + '.' + COUNTER)
    result = FaceFrameResult()
    with atomic_undo_group('添加表情控制钮'):
        cmds.setAttr(board + '.' + COUNTER, count + 1)
        if kind in ('square', 'eye'):
            outlines = [_rect(-1.2, 1.2, -1.2, 1.2), _rect(-1.32, 1.32, -1.32, 1.32)]
            if kind == 'square' and diagonal:
                outlines = [_rotate(o, -45) for o in outlines]
        elif kind == 'horizontal':
            outlines = [_rect(-1, 1, .425, .575), _rect(-1.1, 1.1, .35, .65)]
        else:
            outlines = [_rect(.425, .575, -1, 1), _rect(.35, .65, -1.1, 1.1)]
        sub = _outline_node(prefix + 'faceFrameH' + str(count), outlines)
        controls = []
        if kind == 'square':
            node = _control(names[0], .15, sub)
            _lock(node, ('tx', 'ty'))
            cmds.transformLimits(node, translationX=(h_min, h_max), enableTranslationX=(1, 1),
                                 translationY=(v_min, v_max), enableTranslationY=(1, 1))
            controls.append(node)
            label_at = (0, -1.5)
        elif kind == 'horizontal':
            def shape(cvs, node):
                cmds.scale(.6, .6, .6, [node + f'.cv[{i}]' for i in (1, 3, 5, 7)], pivot=(0, 0, 0), relative=True)
                cmds.scale(1, 1.3, 1, cvs, pivot=(0, 0, 0), relative=True)
                cmds.move(0, .5, 0, cvs, relative=True)
            node = _control(names[0], .24, sub, shape)
            _lock(node, ('tx',))
            cmds.transformLimits(node, translationX=(h_min, h_max), enableTranslationX=(1, 1),
                                 translationY=(0, 0), enableTranslationY=(1, 1))
            controls.append(node)
            label_at = (0, -.05)
        elif kind == 'vertical':
            def shape(cvs, node):
                cmds.scale(.6, .6, .6, [node + f'.cv[{i}]' for i in (1, 3, 5, 7)], pivot=(0, 0, 0), relative=True)
                cmds.scale(1.3, 1, 1, cvs, pivot=(0, 0, 0), relative=True)
                cmds.move(.5, 0, 0, cvs, relative=True)
            node = _control(names[0], .25, sub, shape)
            _lock(node, ('ty',))
            cmds.transformLimits(node, translationX=(0, 0), enableTranslationX=(1, 1),
                                 translationY=(v_min, v_max), enableTranslationY=(1, 1))
            controls.append(node)
            label_at = (.5, -1.5)
        else:
            def main(cvs, node):
                cmds.scale(1, .75, 1, cvs, pivot=(0, 0, 0), relative=True)

            def upper(cvs, node):
                cmds.move(0, .5, 0, cvs, relative=True)
                cmds.move(0, .225, 0, node + '.cv[5]', relative=True)
                cmds.move(0, .225, 0, node + '.cv[4:6]', relative=True)

            def lower(cvs, node):
                cmds.move(0, -.5, 0, cvs, relative=True)
                cmds.move(0, -.225, 0, node + '.cv[1]', relative=True)
                cmds.move(0, -.225, 0, node + '.cv[0:2]', relative=True)
            for name, edit in zip(names, (main, upper, lower)):
                node = _control(name, .35, sub, edit)
                _lock(node, ('tx', 'ty'))
                cmds.transformLimits(node, translationX=(-1, 1), enableTranslationX=(1, 1),
                                     translationY=(-.5, .5), enableTranslationY=(1, 1))
                controls.append(node)
            label_at = (0, -1.5)
        uuids = [cmds.ls(n, uuid=True)[0] for n in controls]
        for node in controls:
            cmds.transformLimits(node, translationZ=(0, 0), enableTranslationZ=(1, 1))
        if label:
            _label(control, prefix + control + '_label', sub, label_at)
        sub = _long(cmds.parent(sub, board, relative=True)[0])
        if kind == 'square' and diagonal:
            cmds.setAttr(sub + '.rz', 45)
        result.changed = [sub] + [cmds.ls(u, long=True)[0] for u in uuids]
        cmds.select(result.changed[1], replace=True)
    result.details = {'frame': result.changed[0], 'controls': result.changed[1:]}
    result.message = f'工具已在 {leaf} 中添加 {len(controls)} 个控制钮。'
    return result


def set_face_frame_display(mode='finish', nodes=None):
    """609-668 行：完成时外框着色、子框与文字设为模板；编辑时恢复子框与文字的显示覆盖。"""
    cmds = commands()
    if mode not in ('finish', 'edit'):
        raise ValueError('方式应为完成控制或编辑控制钮。')
    boards = [_frame(n) for n in resolve_nodes(nodes)]
    result = FaceFrameResult()
    with atomic_undo_group('切换表情控制框显示'):
        for board in boards:
            if mode == 'finish':
                for shape in cmds.listRelatives(board, shapes=True, fullPath=True) or []:
                    cmds.setAttr(shape + '.overrideEnabled', True)
                    cmds.setAttr(shape + '.overrideColor', COLOR)
            for sub in cmds.listRelatives(board, children=True, type='transform', fullPath=True) or []:
                for shape in cmds.listRelatives(sub, shapes=True, fullPath=True) or []:
                    cmds.setAttr(shape + '.overrideEnabled', mode == 'finish')
                    cmds.setAttr(shape + '.overrideDisplayType', 1 if mode == 'finish' else 0)
                for child in cmds.listRelatives(sub, children=True, type='transform', fullPath=True) or []:
                    if cmds.attributeQuery(LABEL, node=child, exists=True):
                        cmds.setAttr(child + '.overrideEnabled', mode == 'finish')
                        cmds.setAttr(child + '.overrideDisplayType', 1 if mode == 'finish' else 0)
                    elif mode == 'finish':
                        cmds.setAttr(child + '.overrideEnabled', True)
                        cmds.setAttr(child + '.overrideColor', COLOR)
            result.changed.append(board)
    result.message = f'工具已把 {len(boards)} 个控制框设为{"完成" if mode == "finish" else "编辑"}状态。'
    return result
