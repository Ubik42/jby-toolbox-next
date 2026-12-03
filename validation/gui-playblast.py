"""GUI check for playblast.capture and the shot mask. Needs interactive Maya (not mayapy).

Launch from the project root (PowerShell):
    $env:MAYA_APP_DIR = "$PWD/local/maya_app"; $env:MAYA_DISABLE_CER = '1'
    Start-Process "C:/Program Files/Autodesk/Maya2025/bin/maya.exe" -WorkingDirectory $PWD -ArgumentList '-noAutoloadPlugins -command "python(\"exec(open(r''validation/gui-playblast.py'', encoding=''utf-8'').read())\")"'
Maya quits when the check ends. Report: reports/validation/gui-playblast.json.
"""
import json
import shutil
import sys
import traceback
from pathlib import Path

ROOT = Path.cwd()
if not (ROOT / 'src/ubik_maya_tools').exists():
    ROOT = Path(r'D:/3D/_tools/_DCC/maya-unified-tools')
sys.path.insert(0, str(ROOT / 'src'))
OUT = ROOT / 'local/gui-playblast'


def _bright_rows(path, rows):
    """Mean brightness of the top `rows` image rows (0..1), read with QImage."""
    from ubik_maya_tools.host.qt import QtGui
    image = QtGui.QImage(str(path))
    total = count = 0
    for y in range(rows):
        for x in range(0, image.width(), 8):
            c = image.pixelColor(x, y)
            total += (c.red() + c.green() + c.blue()) / 765.0
            count += 1
    return total / max(count, 1), image.width(), image.height()


def _run():
    from maya import cmds
    report = {'passed': [], 'failed': {}}

    def check(name, ok, info=''):
        (report['passed'].append(name) if ok else report['failed'].__setitem__(name, str(info)))

    try:
        from ubik_maya_tools.features import playblast
        cmds.file(new=True, force=True)
        sphere = cmds.polySphere()[0]
        cmds.setKeyframe(sphere, attribute='ty', time=1, value=0)
        cmds.setKeyframe(sphere, attribute='ty', time=3, value=2)
        cam = cmds.camera()[0]
        cmds.xform(cam, translation=(0, 2, 12))
        cmds.setAttr('defaultRenderGlobals.imageFormat', 32)
        shutil.rmtree(OUT, ignore_errors=True)

        plain = playblast.capture_playblast(camera=cam, width=320, height=180, start=1, end=3,
                                            output_dir=str(OUT), file_name='plain', show_hud=False,
                                            overwrite=True)
        files = sorted((OUT / 'plain').glob('*.png'))
        check('capture-frames', len(files) == 3, [f.name for f in OUT.iterdir()] if OUT.exists() else plain)
        plain_top = _bright_rows(files[0], 6)[0] if files else None

        cmds.select(cam, replace=True)
        playblast.create_shot_mask(camera=cam, top_left='TEST', border_thickness=.1)
        masked = playblast.capture_playblast(camera=cam, width=320, height=180, start=1, end=1,
                                             output_dir=str(OUT), file_name='mask', show_hud=False,
                                             overwrite=True)
        mfiles = sorted((OUT / 'mask').glob('*.png'))
        check('mask-capture', len(mfiles) == 1, masked)
        if mfiles and plain_top is not None:
            top, w, h = _bright_rows(mfiles[0], 6)
            check('mask-border-visible', top < plain_top - .05 or top < .05, (plain_top, top))
            check('mask-size', (w, h) == (320, 180), (w, h))
        playblast.remove_shot_mask(camera=cam)
        check('mask-removed', not playblast._existing_masks(cmds.ls(cam, long=True)[0]))

        hud = playblast.capture_playblast(camera=cam, width=320, height=180, start=1, end=1,
                                          output_dir=str(OUT), file_name='hud', show_hud=True,
                                          company='UBIK', overwrite=True)
        check('hud-capture', len(list((OUT / 'hud').glob('*.png'))) == 1, hud)
        check('hud-cleaned', not [h for h in cmds.headsUpDisplay(listHeadsUpDisplays=True) or []
                                  if h.lower().startswith('ubik')], cmds.headsUpDisplay(listHeadsUpDisplays=True))
    except Exception:
        report['fatal'] = traceback.format_exc()
    finally:
        (ROOT / 'reports/validation/gui-playblast.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        cmds.quit(force=True)


from maya import utils  # noqa: E402
utils.executeDeferred(_run)
