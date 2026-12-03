"""GUI check for the drag tools mesh.cutter_draw_tool and mesh.slit_draw_tool. Needs interactive Maya.

Mouse events are simulated: the context callbacks run with draggerContext queries answered by
screen points across the middle of the top view. Launch like validation/gui-playblast.py.
Report: reports/validation/gui-drag-tools.json.
"""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path.cwd()
if not (ROOT / 'src/ubik_maya_tools').exists():
    ROOT = Path(r'D:/3D/_tools/_DCC/maya-unified-tools')
sys.path.insert(0, str(ROOT / 'src'))


def _run():
    from maya import cmds
    from maya.api import OpenMayaUI as omui
    report = {'passed': [], 'failed': {}}

    def check(name, ok, info=''):
        (report['passed'].append(name) if ok else report['failed'].__setitem__(name, str(info)))

    real_context, real_modifiers = cmds.draggerContext, cmds.getModifiers
    points = {}

    def fake_context(*args, **kwargs):
        if kwargs.get('query') and (kwargs.get('anchorPoint') or kwargs.get('dragPoint')):
            return points['anchor' if kwargs.get('anchorPoint') else 'drag'] + [0.0]
        return real_context(*args, **kwargs)

    def stroke(press, release, drags):
        cmds.draggerContext = fake_context
        cmds.getModifiers = lambda: 0
        try:
            x0, y0 = points['anchor'] = list(press)
            press_cmd()
            for i in range(1, drags + 1):
                points['drag'] = [x0 + (release[0] - x0) * i / drags, y0 + (release[1] - y0) * i / drags]
                drag_cmd()
            release_cmd()
        finally:
            cmds.draggerContext, cmds.getModifiers = real_context, real_modifiers

    try:
        from ubik_maya_tools.features import hard_surface_cutters as hc
        from ubik_maya_tools.features import hard_surface_cutter_tools as ht
        from ubik_maya_tools.features import hard_surface_slit as hs
        cmds.file(new=True, force=True)
        panel = next(p for p in cmds.getPanel(type='modelPanel') if cmds.modelPanel(p, q=True, camera=True) == 'persp')
        cmds.setFocus(panel)
        cmds.setAttr('persp.translate', 0, 30, 0.01)
        cmds.setAttr('persp.rotate', -89.9, 0, 0)
        view = omui.M3dView.active3dView()
        w, h = view.portWidth(), view.portHeight()
        cx, cy = w // 2, h // 2

        # cutter draw tool: a rectangle dragged on top of a 10-unit cube
        base = cmds.polyCube(width=10, height=2, depth=10, name='dragBase')[0]
        cmds.refresh(force=True)
        hc.setup_cutter_stack(nodes=[base])
        ht.cutter_draw_tool(nodes=[base])
        check('cutter-context', cmds.currentCtx() == ht.CONTEXT, cmds.currentCtx())
        global press_cmd, drag_cmd, release_cmd
        press_cmd, drag_cmd, release_cmd = ht._tool_press, ht._tool_drag, ht._tool_release
        cutters_before = set(cmds.ls(type='transform'))
        stroke((cx - 40, cy - 40), (cx + 40, cy + 40), 6)
        new = set(cmds.ls(type='transform')) - cutters_before
        check('cutter-created', bool(new), sorted(new))
        cmds.undo()
        check('cutter-undo', not (set(cmds.ls(type='transform')) - cutters_before),
              sorted(set(cmds.ls(type='transform')) - cutters_before))
        cmds.setToolTo('selectSuperContext')

        # slit draw tool: a stroke across a subdivided plane
        cmds.file(new=True, force=True)
        cmds.setFocus(panel)
        cmds.setAttr('persp.translate', 0, 30, 0.01)
        cmds.setAttr('persp.rotate', -89.9, 0, 0)
        plane = cmds.polyPlane(width=10, height=10, subdivisionsX=4, subdivisionsY=4, name='dragPlane')[0]
        cmds.refresh(force=True)
        edges_before = cmds.polyEvaluate(plane, edge=True)
        hs.slit_draw_tool(gap=0.1, nodes=[plane])
        check('slit-context', cmds.currentCtx() == hs.CONTEXT, cmds.currentCtx())
        press_cmd, drag_cmd, release_cmd = hs._on_press, lambda: hs._on_drag('dragPoint'), hs._on_release
        from maya.api import OpenMaya as om
        ends = [view.worldToView(om.MPoint(x, 0, 1.25)) for x in (-6, 6)]
        warnings = []
        real_warning = cmds.warning
        cmds.warning = lambda *a, **k: warnings.append(' '.join(map(str, a)))
        try:
            stroke(ends[0][:2], ends[1][:2], 24)
        finally:
            cmds.warning = real_warning
        report['slit_warnings'] = warnings
        edges_after = cmds.polyEvaluate(plane, edge=True)
        check('slit-cut', edges_after > edges_before, (edges_before, edges_after))
        cmds.undo()
        check('slit-undo', cmds.polyEvaluate(plane, edge=True) == edges_before,
              cmds.polyEvaluate(plane, edge=True))
        cmds.setToolTo('selectSuperContext')
    except Exception:
        report['fatal'] = traceback.format_exc()
    finally:
        (ROOT / 'reports/validation/gui-drag-tools.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
