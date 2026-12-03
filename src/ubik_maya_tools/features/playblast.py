"""Unified playblast entry and camera shot mask.

Sources (read only, nothing executed):
- 劲爆羊旧版拍屏工具_v1.6.mel (CrazySheep Pre-viz Tool v1.60, 劲爆羊): HUD blocks with company /
  project / author / shot / FPS / frame range / date (L514-626), resolution presets (L1087-1138),
  clean viewport flags (L1140-1186), image or movie playblast (L716-787).
- 拍屏HUD_ShotMask.py (Chris Zurbrigg shot_mask.py v1.02, (C) 2014, all rights reserved):
  polygon borders at the near clip plane, six text slots and a frame counter (L84-426).
- 拍屏HUD_ShotMask2 -> MST_DATA/scripts/zshotmask_ui.py + MST_DATA/plug-ins/zshotmask.py
  (Chris Zurbrigg, (C) 2018, all rights reserved): the same six slots drawn by an MPxLocator.
Neither ShotMask source carries an open license. The mask below is an independent
implementation from the camera frustum; no code was copied and the plug-in is not loaded.
"""
import datetime
import getpass
import math
import os
from dataclasses import dataclass, field

from ..host.scene import atomic_undo_group, commands, node_edit_reason

SLOTS = ('top_left', 'top_center', 'top_right', 'bottom_left', 'bottom_center', 'bottom_right')
FORMATS = {'image': 'image', 'avi': 'avi', 'qt': 'qt'}
MASK_ATTR = 'ubikShotMaskCamera'


@dataclass
class PlayblastResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    message: str = ''
    output: str = ''
    arguments: dict = field(default_factory=dict)


def _camera(camera, nodes=None):
    """Return (transform, shape) for a camera name, the selection or the active panel camera."""
    cmds = commands()
    if camera:
        candidates = [camera]
    else:
        selected = list(nodes or cmds.ls(selection=True, long=True) or [])
        candidates = [n for n in selected if cmds.objExists(n) and (cmds.nodeType(n) == 'camera' or
                      cmds.listRelatives(n, shapes=True, type='camera'))]
        if nodes and not candidates:
            raise ValueError('所给节点中没有摄像机。')
    if not candidates and not cmds.about(batch=True):
        panel = cmds.playblast(activeEditor=True)
        if panel and cmds.modelEditor(panel, exists=True):
            candidates = [cmds.modelEditor(panel, query=True, camera=True)]
    if not candidates:
        candidates = ['persp']
    for item in candidates:
        found = cmds.ls(item, long=True) or []
        if len(found) != 1:
            continue
        node = found[0]
        shape = node if cmds.nodeType(node) == 'camera' else next(
            iter(cmds.listRelatives(node, shapes=True, type='camera', fullPath=True) or []), None)
        if shape:
            return cmds.listRelatives(shape, parent=True, fullPath=True)[0], shape
    raise ValueError('找不到摄像机：' + (camera or '当前选择'))


def _tokens(text, camera):
    cmds = commands()
    scene = os.path.splitext(os.path.basename(cmds.file(query=True, sceneName=True) or ''))[0] or 'untitled'
    shape = _camera(camera)[1]
    values = {'scene': scene, 'camera': camera.split('|')[-1], 'date': datetime.date.today().isoformat(),
              'user': getpass.getuser(), 'focal': '%.1fmm' % cmds.getAttr(shape + '.focalLength')}
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError) as error:
        raise ValueError('文字模板无效：%s（可用 {scene} {camera} {date} {user} {focal}）' % text) from error


# ---------------------------------------------------------------- shot mask

def _frustum(shape, distance):
    """Width and height of the resolution gate at a camera-space distance."""
    cmds = commands()
    aspect = cmds.getAttr('defaultResolution.deviceAspectRatio')
    if cmds.getAttr(shape + '.orthographic'):
        width = cmds.getAttr(shape + '.orthographicWidth')
        return width, width / aspect
    film_w = cmds.getAttr(shape + '.horizontalFilmAperture') * 25.4
    film_h = cmds.getAttr(shape + '.verticalFilmAperture') * 25.4
    focal = cmds.getAttr(shape + '.focalLength')
    fit = ('fill', 'horizontal', 'vertical', 'overscan')[cmds.getAttr(shape + '.filmFit')]
    if fit == 'fill':
        fit = 'vertical' if film_w / film_h > aspect else 'horizontal'
    elif fit == 'overscan':
        fit = 'horizontal' if film_w / film_h > aspect else 'vertical'
    if fit == 'vertical':
        height = distance * film_h / focal
        return height * aspect, height
    width = distance * film_w / focal
    return width, width / aspect


def _text_mesh(text, font, parent):
    """textCurves -> planarSrf polygons -> one mesh (ShotMask L195-213 builds the same kind of label)."""
    cmds = commands()
    group = cmds.textCurves(constructionHistory=False, text=text, font=font)[0]
    pieces = []
    for char in cmds.listRelatives(group, children=True, fullPath=True) or []:
        try:
            pieces += cmds.planarSrf(char, tolerance=0.01, constructionHistory=False, object=True, polygon=True)
        except RuntimeError:
            continue
    if not pieces:
        cmds.delete(group)
        raise ValueError('字体 %s 无法生成文字：%s' % (font, text))
    mesh = cmds.polyUnite(pieces, constructionHistory=False)[0] if len(pieces) > 1 else pieces[0]
    if len(pieces) == 1:
        mesh = cmds.parent(mesh, world=True)[0] if cmds.listRelatives(mesh, parent=True) else mesh
    if cmds.objExists(group):
        cmds.delete(group)
    mesh = cmds.parent(mesh, parent)[0]
    return cmds.ls(mesh, long=True)[0]


def _shader(name, color, transparency):
    cmds = commands()
    shader = cmds.shadingNode('surfaceShader', asShader=True, name=':' + name)
    group = cmds.sets(empty=True, renderable=True, noSurfaceShader=True, name=':' + name + 'SG')
    cmds.connectAttr(shader + '.outColor', group + '.surfaceShader')
    cmds.setAttr(shader + '.outColor', *color, type='double3')
    cmds.setAttr(shader + '.outTransparency', transparency, transparency, transparency, type='double3')
    return shader, group


def _reference_display(node):
    cmds = commands()
    for shape in cmds.listRelatives(node, allDescendents=True, type='mesh', fullPath=True) or []:
        cmds.setAttr(shape + '.overrideEnabled', True)
        cmds.setAttr(shape + '.overrideDisplayType', 2)
        for attr in ('castsShadows', 'receiveShadows'):
            cmds.setAttr(shape + '.' + attr, False)


def _existing_masks(camera_transform):
    cmds = commands()
    return [n for n in cmds.listConnections(camera_transform + '.message', destination=True, source=False,
                                            plugs=True) or [] if n.endswith('.' + MASK_ATTR)]


def _remove_masks(camera_transform):
    cmds = commands()
    removed = []
    for plug in _existing_masks(camera_transform):
        root = cmds.ls(plug.split('.')[0], long=True)[0]
        reason = node_edit_reason(root)
        if reason:
            raise ValueError('无法替换已有遮幅 %s：%s' % (root, reason))
        extra = cmds.listConnections(root + '.ubikShotMaskNodes', source=True, destination=False) or []
        cmds.delete([root] + [n for n in extra if cmds.objExists(n)])
        removed.append(root)
    return removed


def _place(node, x_mode, y, x_left, x_right, z):
    """Move a mesh so its bounding box sits at the slot; x_mode left/center/right."""
    cmds = commands()
    box = cmds.exactWorldBoundingBox(node)
    width = box[3] - box[0]
    x = {'left': x_left, 'center': -width / 2, 'right': x_right - width}[x_mode]
    cmds.move(x - box[0], y - box[1], z - (box[2] + box[5]) / 2, node, relative=True)


def create_shot_mask(camera='', top_left='{scene}', top_center='', top_right='{camera}',
                     bottom_left='{user}', bottom_center='{date}', bottom_right='', counter=True,
                     counter_slot='bottom_right', counter_padding=4, border_thickness=.05, top_border=True,
                     bottom_border=True, border_opacity=1., font='Microsoft YaHei', text_scale=1., nodes=None):
    """Build a polygon shot mask for one camera; an earlier mask on the same camera is replaced."""
    cmds = commands()
    transform, shape = _camera(camera, nodes)
    if not 0 < border_thickness < .5:
        raise ValueError('遮幅厚度应在 0 到 0.5 之间（占画面高度的比例）。')
    if not 1 <= int(counter_padding) <= 6:
        raise ValueError('帧号位数应为 1 到 6。')
    if counter and counter_slot not in SLOTS:
        raise ValueError('帧号位置无效。')
    if not 0 < text_scale <= 2:
        raise ValueError('文字缩放应在 0 到 2 之间。')
    texts = dict(zip(SLOTS, (top_left, top_center, top_right, bottom_left, bottom_center, bottom_right)))
    if counter and texts[counter_slot].strip():
        raise ValueError('帧号位置已有文字，请清空该位置的文字或换一个帧号位置。')
    texts = {k: _tokens(v, transform) for k, v in texts.items() if v.strip()}
    short = transform.split('|')[-1].replace(':', '_')
    result = PlayblastResult()
    with atomic_undo_group('Shot mask: ' + short):
        result.details += ['替换已有遮幅：' + r for r in _remove_masks(transform)]
        near = max(cmds.getAttr(shape + '.nearClipPlane'), .1)
        z_border, z_label = near * 1.1, near * 1.09          # ShotMask L370-371 uses the same offsets
        width, height = _frustum(shape, z_border)
        lwidth, lheight = _frustum(shape, z_label)
        root = cmds.group(empty=True, name=':%s_shotMask' % short)
        root = cmds.ls(root, long=True)[0]
        cmds.addAttr(root, longName=MASK_ATTR, attributeType='message')
        cmds.addAttr(root, longName='ubikShotMaskNodes', attributeType='message', multi=True)
        cmds.connectAttr(transform + '.message', root + '.' + MASK_ATTR)
        border_sh, border_sg = _shader(short + '_shotMaskBorder', (0, 0, 0), 1 - border_opacity)
        label_sh, label_sg = _shader(short + '_shotMaskLabel', (1, 1, 1), 0)
        for i, node in enumerate((border_sh, border_sg, label_sh, label_sg)):
            cmds.connectAttr(node + '.message', root + '.ubikShotMaskNodes[%d]' % i)
        band, lband = border_thickness * height, border_thickness * lheight
        for flag, sign, name in ((top_border, 1, 'top'), (bottom_border, -1, 'bottom')):
            if not flag:
                continue
            plane = cmds.polyPlane(width=width, height=band, subdivisionsX=1, subdivisionsY=1,
                                   axis=(0, 0, 1), constructionHistory=False, name=':%s_%sBorder' % (short, name))[0]
            cmds.move(0, sign * (height - band) / 2, -z_border, plane)
            cmds.sets(plane, edit=True, forceElement=border_sg)
            cmds.parent(plane, root)
        pad = .1 * lband                                    # ShotMask DEFAULT_LABEL_PADDING
        probe = _text_mesh('AXgy0', font, root)
        box = cmds.exactWorldBoundingBox(probe)
        cmds.delete(probe)
        scale = lband * (1 - 2 * .1) / (box[4] - box[1]) * text_scale
        rows = {'top': lheight / 2 - lband + pad, 'bottom': -lheight / 2 + pad}
        for slot, text in texts.items():
            mesh = _text_mesh(text, font, root)
            cmds.scale(scale, scale, scale, mesh)
            cmds.makeIdentity(mesh, apply=True, scale=True)
            row, column = slot.split('_')
            _place(mesh, column, rows[row], -lwidth / 2 + pad, lwidth / 2 - pad, -z_label)
            mesh = cmds.rename(mesh, '%s_%sLabel' % (short, slot))
            cmds.sets(mesh, edit=True, forceElement=label_sg)
            result.details.append('%s：%s' % (slot, text))
        if counter:
            counter_grp = cmds.group(empty=True, parent=root, name='%s_counter' % short)
            lines, cursor = [], 0.
            for place in range(int(counter_padding)):           # place 0 is the ones digit (ShotMask L259-326)
                place_grp = cmds.group(empty=True, parent=counter_grp, name='%s_counterPlace%d' % (short, place))
                widths = []
                for digit in range(10):
                    mesh = _text_mesh(str(digit), font, place_grp)
                    cmds.scale(scale, scale, scale, mesh)
                    cmds.makeIdentity(mesh, apply=True, scale=True)
                    b = cmds.exactWorldBoundingBox(mesh)
                    widths.append(b[3] - b[0])
                    cmds.move(-b[3], 0, 0, mesh, relative=True)
                    mesh = cmds.rename(mesh, '%s_digit%d_%d' % (short, place, digit))
                    cmds.sets(mesh, edit=True, forceElement=label_sg)
                    lines.append('%s.visibility = (int(abs(frame) / %d) %% 10 == %d);' % (mesh, 10 ** place, digit))
                cmds.move(-cursor, 0, 0, place_grp)
                cursor += max(widths) * 1.05
            row, column = counter_slot.split('_')
            _place(counter_grp, column, rows[row], -lwidth / 2 + pad, lwidth / 2 - pad, -z_label)
            expression = cmds.expression(string='\n'.join(lines), alwaysEvaluate=True,
                                         name=':%s_shotMaskCounter' % short)
            cmds.connectAttr(expression + '.message', root + '.ubikShotMaskNodes[4]')
            result.details.append('帧号：%s，%d 位' % (counter_slot, counter_padding))
        _reference_display(root)
        cmds.parentConstraint(transform, root, maintainOffset=False)
        for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
            cmds.setAttr(root + '.' + attr, lock=True)
        result.changed.append(root)
        result.message = '已为 %s 创建遮幅：%s' % (short, root)
    return result


def remove_shot_mask(camera='', nodes=None):
    """Delete the shot mask attached to a camera (and its shaders and counter expression)."""
    transform, _ = _camera(camera, nodes)
    result = PlayblastResult()
    with atomic_undo_group('Remove shot mask'):
        result.changed = _remove_masks(transform)
    if not result.changed:
        raise ValueError('该摄像机没有遮幅：' + transform)
    result.message = '已删除 %d 个遮幅。' % len(result.changed)
    return result


# ---------------------------------------------------------------- playblast

VIEW_FLAGS = ('nurbsCurves', 'cameras', 'joints', 'ikHandles', 'deformers', 'locators', 'lights', 'grid',
              'manipulators', 'dimensions', 'handles', 'pivots', 'controlVertices', 'hulls', 'follicles',
              'nCloths', 'dynamicConstraints', 'motionTrails', 'selectionHiliteDisplay')


def _hud_items(company, project, author, camera, shape):
    """HUD content of the CrazySheep tool (L514-626): company, project, author, shot, FPS, range, date."""
    cmds = commands()
    from maya import mel
    scene = lambda: os.path.splitext(os.path.basename(cmds.file(query=True, sceneName=True) or ''))[0] or 'untitled'
    items = [(0, company, None), (2, project, None), (4, '镜头：', scene),
             (4, '帧范围：', lambda: '%g - %g' % (cmds.playbackOptions(query=True, minTime=True),
                                              cmds.playbackOptions(query=True, maxTime=True))),
             (5, 'FPS：', lambda: '%g' % mel.eval('currentTimeUnitToFPS()')),
             (5, '日期：', lambda: datetime.datetime.now().strftime('%Y-%m-%d %H:%M')),
             (5, author, None), (7, '摄像机：', lambda: camera.split('|')[-1]),
             (7, '焦距：', lambda: '%.1f' % cmds.getAttr(shape + '.focalLength')),
             (9, '帧：', lambda: '%d' % round(cmds.currentTime(query=True)))]
    return [item for item in items if item[1]]


def capture_playblast(camera='', width=1920, height=1080, start=None, end=None, output_dir='', file_name='',
                      format='image', compression='png', quality=100, show_hud=True, company='', project='',
                      author='', clean_view=True, apply_resolution=True, overwrite=False, open_viewer=False,
                      dry_run=False, nodes=None):
    """Playblast one camera with optional HUD text. Batch mode renders off-screen with the default view."""
    cmds = commands()
    transform, shape = _camera(camera, nodes)
    if format not in FORMATS:
        raise ValueError('输出格式无效：' + str(format))
    available = cmds.playblast(query=True, format=True) or []
    if FORMATS[format] not in available:
        raise ValueError('当前 Maya 不支持 %s 格式，可用格式：%s' % (format, ' '.join(available)))
    if not (16 <= int(width) <= 8192 and 16 <= int(height) <= 8192):
        raise ValueError('分辨率应在 16 到 8192 之间。')
    start = cmds.playbackOptions(query=True, minTime=True) if start is None else start
    end = cmds.playbackOptions(query=True, maxTime=True) if end is None else end
    if end < start:
        raise ValueError('结束帧应不小于开始帧。')
    if not 1 <= int(quality) <= 100:
        raise ValueError('质量应为 1 到 100。')
    scene = os.path.splitext(os.path.basename(cmds.file(query=True, sceneName=True) or ''))[0] or 'untitled'
    name = (file_name or scene).strip()
    if not name or any(c in name for c in '\\/:*?"<>|'):
        raise ValueError('文件名无效：' + name)
    root = output_dir or os.path.join(cmds.workspace(query=True, rootDirectory=True), 'movies')
    root = os.path.normpath(root)
    # Image sequences go into a folder per shot (L742); movies are written beside it (L762).
    target = os.path.join(root, name, name) if format == 'image' else os.path.join(root, name)
    folder = os.path.dirname(target)
    existing = [f for f in os.listdir(folder) if f.startswith(name + '.')] if os.path.isdir(folder) else []
    if existing and not overwrite:
        raise ValueError('输出位置已有同名文件：%s。勾选覆盖后再执行。' % os.path.join(folder, existing[0]))
    arguments = dict(startTime=start, endTime=end, format=FORMATS[format], filename=target.replace('\\', '/'),
                     widthHeight=(int(width), int(height)), percent=100, quality=int(quality),
                     offScreen=True, forceOverwrite=True, viewer=bool(open_viewer) and not cmds.about(batch=True),
                     showOrnaments=bool(show_hud), clearCache=True)
    if format == 'image':
        if compression not in ('png', 'jpg', 'tif', 'iff'):
            raise ValueError('图片序列压缩格式应为 png、jpg、tif 或 iff。')
        arguments.update(compression=compression, framePadding=4)
    else:
        arguments['compression'] = 'H.264' if format == 'qt' else 'none'
    result = PlayblastResult(arguments=arguments)
    result.details.append('摄像机：' + transform)
    if dry_run:
        result.message = '参数已检查，未执行拍屏。'
        return result
    os.makedirs(folder, exist_ok=True)
    batch = cmds.about(batch=True)
    panel = None if batch else cmds.playblast(activeEditor=True)
    restore, huds = [], []
    with atomic_undo_group('Playblast'):
        if apply_resolution:     # CrazySheep L1100-1101 writes the render resolution
            for attr, value in (('width', int(width)), ('height', int(height)),
                                ('deviceAspectRatio', float(width) / float(height))):
                cmds.setAttr('defaultResolution.' + attr, value)
        try:
            if panel and cmds.modelEditor(panel, exists=True):
                old_camera = cmds.modelEditor(panel, query=True, camera=True)
                cmds.modelEditor(panel, edit=True, camera=transform)
                restore.append(lambda: cmds.modelEditor(panel, edit=True, camera=old_camera))
                if clean_view:          # L1140-1186: hide helpers and gates while capturing
                    for flag in VIEW_FLAGS:
                        value = cmds.modelEditor(panel, query=True, **{flag: True})
                        cmds.modelEditor(panel, edit=True, **{flag: False})
                        restore.append(lambda f=flag, v=value: cmds.modelEditor(panel, edit=True, **{f: v}))
                    for attr, value in (('displayFilmGate', False), ('displayResolution', False), ('overscan', 1.)):
                        if cmds.getAttr(shape + '.' + attr, settable=True):
                            old = cmds.getAttr(shape + '.' + attr)
                            cmds.setAttr(shape + '.' + attr, value)
                            restore.append(lambda a=attr, v=old: cmds.setAttr(shape + '.' + a, v))
                hud_value = cmds.modelEditor(panel, query=True, headsUpDisplay=True)
                cmds.modelEditor(panel, edit=True, headsUpDisplay=bool(show_hud))
                restore.append(lambda: cmds.modelEditor(panel, edit=True, headsUpDisplay=hud_value))
            if show_hud:
                for hud in cmds.headsUpDisplay(listHeadsUpDisplays=True) or []:
                    visible = cmds.headsUpDisplay(hud, query=True, visible=True)
                    cmds.headsUpDisplay(hud, edit=True, visible=False)
                    restore.append(lambda h=hud, v=visible: cmds.headsUpDisplay(h, edit=True, visible=v))
                for index, (section, label, command) in enumerate(_hud_items(company, project, author, transform, shape)):
                    name = 'ubikPlayblastHUD%d' % index
                    if cmds.headsUpDisplay(name, exists=True):
                        cmds.headsUpDisplay(name, remove=True)
                    block = cmds.headsUpDisplay(nextFreeBlock=section)
                    options = dict(section=section, block=block, label=label, labelFontSize='large', blockSize='small')
                    if command:
                        options.update(command=command, attachToRefresh=True)
                    cmds.headsUpDisplay(name, **options)
                    huds.append(name)
            output = cmds.playblast(**arguments)
        finally:
            for name in huds:
                if cmds.headsUpDisplay(name, exists=True):
                    cmds.headsUpDisplay(name, remove=True)
            for undo in reversed(restore):
                undo()
    result.output = output or target
    result.changed.append(result.output)
    if batch:
        result.details.append('后台模式：使用默认视图离屏输出，不切换视图摄像机，不显示 HUD。')
    result.message = '拍屏完成：' + result.output
    return result
