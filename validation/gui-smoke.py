"""Open the workbench in Maya GUI, select every tool once, and write a report.

Launch (PowerShell):
    $env:MAYA_APP_DIR = "$PWD/local/maya_app"
    & "C:/Program Files/Autodesk/Maya2025/bin/maya.exe" -noAutoloadPlugins -command "python(\"exec(open(r'validation/gui-smoke.py', encoding='utf-8').read())\")"
Run from the project root. Maya quits when the check ends.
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
    report = {'failed': {}, 'checked': 0}
    window = None
    try:
        from ubik_maya_tools.ui import window as module
        window = module.show()
        window = window or next(w for w in module.QtWidgets.QApplication.topLevelWidgets()
                                if w.objectName() == 'UbikMayaToolsWindow')
        for spec in window.registry.list_tools():
            try:
                window.choose_tool(spec.id)
                window.parameters()
                report['checked'] += 1
            except Exception:
                report['failed'][spec.id] = traceback.format_exc(limit=3)
    except Exception:
        report['fatal'] = traceback.format_exc()
    finally:
        if window:
            window.close()
        (ROOT / 'reports/validation/gui-smoke.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
