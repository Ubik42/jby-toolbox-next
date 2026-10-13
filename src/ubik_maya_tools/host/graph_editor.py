"""Open installed native graph layouts and set their infinity display preference."""
from .scene import commands
from ..features.keyframe_offsets import CurveResult
import json

LAYOUTS = ('window', 'Persp/Graph', 'Persp/Graph/Outliner', 'Persp/Graph/Hypergraph', 'Persp/Outliner')


def _editors():
    cmds = commands()
    return list(dict.fromkeys(name for name in cmds.lsUI(editors=True) or [] if cmds.animCurveEditor(name, exists=True)))


def show_graph_editor(nodes=None, layout='window', infinity='keep'):
    cmds = commands()
    if cmds.about(batch=True):
        raise RuntimeError('曲线编辑器需要 Maya 图形界面。')
    if layout not in LAYOUTS or infinity not in ('keep', 'show', 'hide', 'toggle'):
        raise ValueError('曲线编辑器布局或延伸显示选项无效。')
    editors = _editors()
    value = None
    if infinity != 'keep':
        previous = cmds.animCurveEditor(editors[0], query=True, displayInfinities=True) if editors else bool(cmds.optionVar(query='graphEditorDisplayInfinities'))
        value = not previous if infinity == 'toggle' else infinity == 'show'
        # Native restore schedules application of this same native preference.
        cmds.optionVar(intValue=('graphEditorDisplayInfinities', int(value)))
    from maya import mel
    if layout == 'window':
        mel.eval('GraphEditor;')
    else:
        mel.eval('setNamedPanelLayout (localizedPanelLabel("' + layout + '"));')
    editors = _editors()
    if value is not None:
        if not editors:
            mel.eval('GraphEditor;')
            editors = _editors()
        for editor in editors:
            mel.eval('animCurveEditor -edit -displayInfinities ' + str(int(value)) + ' ' + json.dumps(editor) + ';')
    return CurveResult(message='工具已显示原生曲线布局，并应用延伸显示选项。')
