"""Viewport HUD information and pose/selection shelf buttons.

Sources (read only):
- HUD信息设置工具.mel 118-261: headsUpDisplay rows for animator, scene, date, scene number,
  status and current frame; a remove procedure clears them.
- pose2Shelf.mel 87-182 (Erick Miller, Highend3d 2002, no license text): shelf button that
  re-applies the keyable values of the selection, or re-selects the selection.
HUD rows and shelf buttons are interface state, not scene data, so they do not enter Undo.
"""
from datetime import datetime

from ..host.scene import commands, resolve_nodes
from .procedural_animation import AnimResult

HUD_PREFIX = 'ubikHud'
SHELF_TAG = 'ubik_maya_tools/pose_shelf/v1'


def _require_gui(what):
    if commands().about(batch=True):
        raise ValueError(f'{what}需要 Maya 图形界面。')


def _remove_huds():
    cmds = commands()
    removed = [h for h in cmds.headsUpDisplay(listHeadsUpDisplays=True) or [] if h.startswith(HUD_PREFIX)]
    for name in removed:
        cmds.headsUpDisplay(name, remove=True)
    return removed


def hud_info(mode='create', artist='', scene_name=True, date=True, frame=True, scene_number='', status='', nodes=None):
    """原文件 132-216 行。空文本的行不显示；原版的“输入为空时报错”改为直接跳过。"""
    cmds = commands()
    if mode not in ('create', 'remove'):
        raise ValueError('模式需要是 create 或 remove。')
    _require_gui('HUD 显示')
    removed = _remove_huds()
    if mode == 'remove':
        return AnimResult(changed=removed, message=f'已移除 {len(removed)} 行 HUD 信息。')
    rows = []
    if str(artist).strip():
        rows.append(('Artist', 5, '动画作者', dict(command=lambda v=str(artist): v)))
    if scene_name:
        rows.append(('Scene', 5, '场景文件', dict(command=lambda: cmds.file(q=True, sceneName=True, shortName=True) or '未保存',
                                              event='SceneOpened')))
    if date:
        rows.append(('Date', 5, '日期时间', dict(command=lambda: datetime.now().strftime('%Y-%m-%d  %H:%M'), event='timeChanged')))
    if str(scene_number).strip():
        rows.append(('SceneNumber', 2, '镜头号', dict(command=lambda v=str(scene_number): v)))
    if str(status).strip():
        rows.append(('Status', 2, '当前状态', dict(command=lambda v=str(status): v)))
    if frame:
        rows.append(('Frame', 8, '当前帧', dict(preset='currentFrame')))
    if not rows:
        raise ValueError('至少启用一行 HUD 信息。')
    created = []
    for key, section, label, options in rows:
        name = HUD_PREFIX+key
        block = cmds.headsUpDisplay(nextFreeBlock=section)
        cmds.headsUpDisplay(name, section=section, block=block, label=label, labelFontSize='large',
                            dataFontSize='large', allowOverlap=True, **options)
        created.append(name)
    return AnimResult(created=created, message=f'已在视图中显示 {len(created)} 行 HUD 信息。')


def build_pose_command(nodes=None):
    """原文件 95-106 行：记录所选物体全部可写、未锁定、可设关键帧的标量属性值。"""
    cmds = commands()
    values = []
    for node in resolve_nodes(nodes):
        for attr in cmds.listAttr(node, keyable=True, unlocked=True, scalar=True, write=True, visible=True, multi=True) or []:
            plug = node+'.'+attr
            try:
                value = cmds.getAttr(plug)
            except RuntimeError:
                continue
            if isinstance(value, (int, float)):
                values.append((plug, value))
    if not values:
        raise ValueError('所选物体没有可记录的可动画属性。')
    return ('from maya import cmds\n_values = ' + repr(values) + '\nfor _plug, _value in _values:\n'
            '    try:\n        cmds.setAttr(_plug, _value)\n    except RuntimeError as _error:\n'
            '        print("跳过", _plug, _error)\n')


def build_selection_command(nodes=None):
    """原文件 148-153 行：清除选择后逐个添加，缺失的物体跳过。"""
    return ('from maya import cmds\ncmds.select(clear=True)\nfor _node in ' + repr(resolve_nodes(nodes)) + ':\n'
            '    if cmds.objExists(_node):\n        cmds.select(_node, add=True)\n')


def pose_to_shelf(mode='pose', label='', shelf='', nodes=None):
    cmds = commands()
    if mode not in ('pose', 'selection'):
        raise ValueError('模式需要是 pose 或 selection。')
    command = build_pose_command(nodes) if mode == 'pose' else build_selection_command(nodes)
    _require_gui('工具架按钮')
    from .workbench_shelf import _shelves
    top, shelves = _shelves()
    target = str(shelf).strip() or cmds.shelfTabLayout(top, q=True, selectTab=True)
    if target not in shelves:
        raise ValueError('指定工具架不存在。请填写现有工具架名称，或留空使用当前工具架。')
    label = str(label).strip() or ('pose' if mode == 'pose' else 'select')
    button = cmds.shelfButton(parent=target, label=label, imageOverlayLabel=label, annotation=label, docTag=SHELF_TAG,
                              image='menuIconCharacters.png' if mode == 'pose' else 'aselect.png',
                              style='iconOnly', sourceType='python', command=command)
    return AnimResult(created=[button], details=[{'shelf': target, 'mode': mode}],
                      message=f'已在工具架 {target} 添加按钮“{label}”。')
