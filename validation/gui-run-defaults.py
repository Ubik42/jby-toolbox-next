"""Run every tool once with its form defaults in interactive Maya and sort the outcomes.

Each tool runs twice in a new scene: with nothing selected and with a skinned cube, a
joint chain and a NURBS curve selected. ValueError is the expected input rejection; RuntimeError messages are listed under
"runtime_errors" for review because a failed Maya command raises it. Other exception types (TypeError, AttributeError, NameError,
KeyError, IndexError, ...) point to programming errors and are listed under "bugs".

Launch from the project root like validation/gui-playblast.py.
Report: reports/validation/gui-run-defaults.json (written after every tool).
"""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path.cwd()
if not (ROOT / 'src/ubik_maya_tools').exists():
    ROOT = Path(r'D:/3D/_tools/_DCC/maya-unified-tools')
sys.path.insert(0, str(ROOT / 'src'))
REPORT = ROOT / 'reports/validation/gui-run-defaults.json'
# Tools that change the session itself rather than the scene.
SKIP = {'workbench.shelf', 'pose.to_shelf'}


def _scene(selected):
    from maya import cmds
    cmds.file(new=True, force=True)
    if not selected:
        return
    cube = cmds.polyCube(subdivisionsY=4, height=4, name='smokeCube')[0]
    cmds.select(clear=True)
    joints = [cmds.joint(position=(0, y, 0), name='smokeJoint%d' % i) for i, y in enumerate((-2, 0, 2))]
    cmds.skinCluster(joints, cube, toSelectedBones=True)
    curve = cmds.curve(point=[(0, 0, 0), (1, 1, 0), (2, 0, 0), (3, 1, 0)], name='smokeCurve')
    cmds.setKeyframe(cube, attribute='translateX', time=1, value=0)
    cmds.setKeyframe(cube, attribute='translateX', time=10, value=5)
    cmds.select(cube, joints[0], curve, replace=True)


def _run():
    from maya import cmds
    report = {'ok': 0, 'rejected': 0, 'bugs': {}, 'runtime_errors': {}, 'last': None}
    window = None
    try:
        from ubik_maya_tools.ui import window as module
        window = module.show() or next(w for w in module.QtWidgets.QApplication.topLevelWidgets()
                                       if w.objectName() == 'UbikMayaToolsWindow')
        specs = [s for s in window.registry.list_tools() if s.id not in SKIP]
        for spec in specs:
            for selected in (False, True):
                report['last'] = (spec.id, selected)
                REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
                try:
                    _scene(selected)
                    window.choose_tool(spec.id)
                    params = window.parameters()
                    window.registry.resolve(spec.id)(**params)
                    report['ok'] += 1
                except ValueError:
                    report['rejected'] += 1
                except RuntimeError as exc:
                    # Our own rejections use ValueError; a RuntimeError is usually a failed Maya command.
                    report['rejected'] += 1
                    report['runtime_errors']['%s%s' % (spec.id, ' (selected)' if selected else '')] = str(exc)[:300]
                except Exception as exc:
                    if type(exc).__name__ == 'MayaCommandError' or 'maya' in type(exc).__module__:
                        report['rejected'] += 1
                    else:
                        report['bugs']['%s%s' % (spec.id, ' (selected)' if selected else '')] = \
                            traceback.format_exc(limit=-3)
                finally:
                    try:
                        cmds.setToolTo('selectSuperContext')
                    except Exception:
                        pass
        report['last'] = None
    except Exception:
        report['fatal'] = traceback.format_exc()
    finally:
        try:
            if window:
                window.close()
        except Exception:
            pass
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
