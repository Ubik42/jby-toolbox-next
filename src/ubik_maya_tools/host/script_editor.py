"""Keep native editor widgets in one retained Maya workspace across dock/float changes."""
from ..host.scene import commands
from ..features.animation_capture import CaptureResult
WORKSPACE='UbikNativeScriptEditor'
_state={}

def _editor_widget():
    from .qt import wrap_instance,shiboken
    if _state.get('widget') is not None and shiboken.isValid(_state['widget']):return _state['widget']
    from maya import OpenMayaUI
    control=commands().scriptedPanel('scriptEditorPanel1',q=True,control=True);pointer=OpenMayaUI.MQtUtil.findControl(control)
    if not pointer:raise RuntimeError('Maya脚本编辑器的原生面板无法读取。')
    return wrap_instance(pointer)

def open_script_editor(dock=True,nodes=None):
    cmds=commands()
    if cmds.about(batch=True):raise RuntimeError('脚本编辑器需要在Maya图形界面中打开。')
    if not cmds.workspaceControl(WORKSPACE,exists=True):
        from maya import mel
        mel.eval('ScriptEditor;')
        cmds.workspaceControl(WORKSPACE,label='脚本编辑器',retain=True,dockToMainWindow=('right',False),uiScript='from ubik_maya_tools.host.script_editor import attach_script_editor; attach_script_editor()')
    attach_script_editor()
    if cmds.window('scriptEditorPanel1Window',exists=True):cmds.window('scriptEditorPanel1Window',e=True,visible=False)
    cmds.workspaceControl(WORKSPACE,e=True,closeCommand='')
    if dock:cmds.workspaceControl(WORKSPACE,e=True,dockToMainWindow=('right',False))
    else:cmds.workspaceControl(WORKSPACE,e=True,floating=True)
    cmds.workspaceControl(WORKSPACE,e=True,restore=True)
    return CaptureResult(message='工具已显示'+('停靠' if dock else '浮动')+'Maya脚本编辑器，已有内容保留。')

def attach_script_editor():
    cmds=commands()
    if not cmds.scriptedPanel('scriptEditorPanel1',exists=True):
        from maya import mel
        mel.eval('ScriptEditor;')
    from maya import OpenMayaUI
    from .qt import wrap_instance,QtWidgets
    widget=_editor_widget();pointer=OpenMayaUI.MQtUtil.findControl(WORKSPACE)
    if not pointer:raise RuntimeError('脚本编辑器停靠容器无法读取。')
    container=wrap_instance(pointer);layout=container.layout() or QtWidgets.QVBoxLayout(container)
    if layout.indexOf(widget)<0:layout.addWidget(widget)
    _state['widget']=widget;widget.show()

def detach_script_editor(show=False):
    # Compatibility for a previously saved development workspace close callback.
    cmds=commands()
    if cmds.workspaceControl(WORKSPACE,exists=True):cmds.workspaceControl(WORKSPACE,e=True,closeCommand='')
