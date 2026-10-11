"""Owned workbench shelf shortcut and explicit Maya preference persistence."""
from pathlib import Path
from .scene_preparation import PreparationResult
from ..host.scene import commands

TAG='ubik_maya_tools/workbench/v1'

def _shelves():
    from maya import mel
    cmds=commands()
    if cmds.about(batch=True):raise ValueError('工具架操作需要 Maya 图形界面。')
    top=mel.eval('$ubikShelfTop = $gShelfTopLevel')
    if not top or not cmds.shelfTabLayout(top,exists=True):raise ValueError('Maya 当前没有工具架面板。')
    return top,cmds.shelfTabLayout(top,q=True,childArray=True) or []

def _owned(shelf):
    cmds=commands();result=[];parent=cmds.shelfLayout(shelf,q=True,fullPathName=True)
    for child in cmds.shelfLayout(shelf,q=True,childArray=True) or []:
        path=child if '|' in child else parent+'|'+child
        if cmds.shelfButton(path,exists=True) and cmds.shelfButton(path,q=True,docTag=True)==TAG:result.append(path)
    return result

def manage_workbench_shelf(mode='install',shelf='',save=True,nodes=None):
    if mode not in {'install','remove','inspect'}:raise ValueError('工具架操作方式无效。')
    cmds=commands();top,shelves=_shelves();target=str(shelf).strip() or cmds.shelfTabLayout(top,q=True,selectTab=True)
    if target not in shelves:raise ValueError('指定工具架不存在。用户需要填写现有工具架名称，或留空使用当前工具架。')
    owned=_owned(target);result=PreparationResult()
    if mode=='inspect':
        result.changed=owned;result.details={target:'已安装' if owned else '尚未安装'};result.message=f'工具架 {target} 有 {len(owned)} 个本工程快捷入口。';return result
    source=str(Path(__file__).resolve().parents[2])
    command='import sys\n_ubik_source = '+ascii(source)+'\nif _ubik_source not in sys.path: sys.path.insert(0, _ubik_source)\nfrom ubik_maya_tools.ui.window import show\nshow()'
    if mode=='install':
        if owned:button=owned[0];cmds.shelfButton(button,e=True,label='Maya 工具台',annotation='打开 Maya 2025 统一工具工作台',image='pythonFamily.png',sourceType='python',command=command,commandRepeatable=False)
        else:button=cmds.shelfButton(parent=target,label='Maya 工具台',annotation='打开 Maya 2025 统一工具工作台',image='pythonFamily.png',docTag=TAG,sourceType='python',command=command,commandRepeatable=False)
        for duplicate in owned[1:]:cmds.deleteUI(duplicate)
        result.changed=[button]
    else:
        for button in owned:cmds.deleteUI(button)
        result.changed=owned
    if save:
        from maya import mel
        # Maya writes its own shelf preferences beneath the current MAYA_APP_DIR.
        mel.eval('saveAllShelves $gShelfTopLevel;')
    result.message=f'工具已在 {target} '+('更新快捷入口。' if mode=='install' else f'移除 {len(owned)} 个本工程快捷入口。')+('工具架设置已保存。' if save else '本次设置仅保留在当前会话。')
    return result
