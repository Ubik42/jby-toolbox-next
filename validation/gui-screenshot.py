"""Save screenshots of the workbench for a few tools, then quit. Needs interactive Maya.

Launch from the project root like validation/gui-playblast.py. Output: local/screenshots/*.png.
Optional: set UBIK_SHOT_TOOLS to a comma-separated list of tool ids.
"""
import os
import sys
import traceback
from pathlib import Path

ROOT = Path.cwd()
if not (ROOT / 'src/ubik_maya_tools').exists():
    ROOT = Path(r'D:/3D/_tools/_DCC/maya-unified-tools')
sys.path.insert(0, str(ROOT / 'src'))
OUT = ROOT / 'local/screenshots'
TOOLS = os.environ.get('UBIK_SHOT_TOOLS', 'jt.ribbon,playblast.shot_mask,scene.diagnose').split(',')


def _run():
    from maya import cmds
    try:
        from ubik_maya_tools.ui import window as module
        OUT.mkdir(parents=True, exist_ok=True)
        cmds.polyCube(name='shotCube')
        window = module.show() or next(w for w in module.QtWidgets.QApplication.topLevelWidgets()
                                       if w.objectName() == 'UbikMayaToolsWindow')
        window.resize(1100, 760)
        for tool in [t.strip() for t in TOOLS if t.strip()]:
            window.choose_tool(tool)
            module.QtWidgets.QApplication.processEvents()
            window.grab().save(str(OUT / (tool + '.png')))
        window.close()
    except Exception:
        (OUT / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    finally:
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
