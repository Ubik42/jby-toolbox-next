"""Run our UI validation in an isolated Maya GUI process, then exit it."""
import os
import runpy
import traceback
from pathlib import Path
from maya import cmds
from PySide6 import QtCore

ROOT = Path(__file__).resolve().parents[1]


def run():
    os.environ['UBIK_GUI_VALIDATION'] = '1'
    try:
        runpy.run_path(str(ROOT / 'validation/ui002.py'), run_name='__main__')
    except Exception:
        (ROOT / 'reports/validation/gui002-error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    finally:
        cmds.quit(force=True)


QtCore.QTimer.singleShot(1500, run)
