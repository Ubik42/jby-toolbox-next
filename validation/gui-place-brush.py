"""GUI check for layout.place_brush: context setup, screen ray and placement. Needs interactive Maya.

Launch from the project root like validation/gui-playblast.py. Report: reports/validation/gui-place-brush.json.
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
    report = {'passed': [], 'failed': {}, 'info': {}}

    def check(name, ok, info=''):
        (report['passed'].append(name) if ok else report['failed'].__setitem__(name, str(info)))

    try:
        from maya.api import OpenMayaUI as omui
        from ubik_maya_tools.features import place_brush
        cmds.file(new=True, force=True)
        ground = cmds.polyPlane(width=40, height=40)[0]
        rock = cmds.polyCube()[0]
        cmds.move(0, 5, 30, rock)
        panel = next(p for p in cmds.getPanel(type='modelPanel') if cmds.modelPanel(p, q=True, camera=True) == 'persp')
        cmds.setFocus(panel)
        cmds.setAttr('persp.translate', 0, 30, 0.01)
        cmds.setAttr('persp.rotate', -89.9, 0, 0)
        cmds.refresh(force=True)

        cmds.select(rock, replace=True)
        place_brush.place_brush(ground=ground, nodes=[rock])
        check('context-current', cmds.currentCtx() == place_brush.CONTEXT, cmds.currentCtx())
        report['info']['space'] = cmds.draggerContext(place_brush.CONTEXT, query=True, space=True)
        check('context-screen-space', report['info']['space'] == 'screen', report['info']['space'])

        view = omui.M3dView.active3dView()
        x, y = view.portWidth() // 2, view.portHeight() // 2
        rays = place_brush._screen_rays(x, y)
        report['info']['ray'] = rays[0]
        check('ray-points-down', rays[0][1][1] < -.9, rays[0])

        cmds.undoInfo(openChunk=True)
        created = place_brush.place_rays(rays, place_brush._STATE['settings'])
        cmds.undoInfo(closeChunk=True)
        check('placed-one', len(created) == 1, created)
        if created:
            pos = cmds.xform(created[0], q=True, ws=True, rotatePivot=True)
            check('placed-at-centre', abs(pos[0]) < .5 and abs(pos[1]) < .01 and abs(pos[2]) < .5, pos)
        cmds.undo()
        check('stroke-undo', not cmds.ls('placeBrush_grp'))
        cmds.setToolTo('selectSuperContext')
    except Exception:
        report['fatal'] = traceback.format_exc()
    finally:
        (ROOT / 'reports/validation/gui-place-brush.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
