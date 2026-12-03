import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import scene_repairs as tool

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


cmds.file(new=True, force=True)
cmds.undoInfo(state=True, infinity=True)
cmds.lockNode('initialShadingGroup', lock=True, lockUnpublished=True)
tool.unlock_initial_shading_group()
check('shading-group-unlocked', not cmds.lockNode('initialShadingGroup', query=True, lock=True)[0])
cube = cmds.polyCube(name='box')[0]
cmds.polyNormal(cube+'.f[2]', normalMode=0, userNormalMode=0, constructionHistory=False)
result = tool.select_inward_faces(nodes=[cube])
check('inward-face-found', result.details[0]['inward_faces'] == 1)
check('probe-removed', not cmds.ls('ubikInwardProbe*'))
cmds.loadPlugin('AbcImport', quiet=True)
node = cmds.createNode('AlembicNode')
cmds.setAttr(node+'.abc_File', 'D:/old/cache/a.abc', type='string')
preview = tool.edit_alembic_paths(search='D:/old', replace='E:/new')
check('alembic-preview-does-not-write', cmds.getAttr(node+'.abc_File') == 'D:/old/cache/a.abc' and preview.details[0]['new_path'] == 'E:/new/cache/a.abc')
tool.edit_alembic_paths(search='D:/old', replace='E:/new', apply=True)
check('alembic-path-replaced', cmds.getAttr(node+'.abc_File') == 'E:/new/cache/a.abc')
cmds.undo()
check('alembic-undo', cmds.getAttr(node+'.abc_File') == 'D:/old/cache/a.abc')
try:
    tool.recover_offscreen_windows()
except RuntimeError:
    check('window-recovery-needs-gui', True)

(ROOT/'reports/validation/batch026-scene-repairs.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
