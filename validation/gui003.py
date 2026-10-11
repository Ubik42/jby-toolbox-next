import runpy
import traceback
from pathlib import Path
from maya import cmds
from PySide6 import QtCore

ROOT=Path(__file__).resolve().parents[1]


def run():
    try:
        runpy.run_path(str(ROOT/'validation/ui003.py'),run_name='__main__')
    except Exception:
        (ROOT/'reports/validation/gui003-error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    finally:
        cmds.quit(force=True)


QtCore.QTimer.singleShot(1500,run)
