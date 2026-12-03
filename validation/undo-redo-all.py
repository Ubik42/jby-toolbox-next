"""Undo/redo check over every tool that runs with its form defaults (mayapy).

Scene per run: a skinned, keyed cube, a joint chain and a curve, all selected (and once with
nothing selected). For each tool that succeeds: record the DAG nodes (by UUID) and their world
matrices, undo once and compare with the scene before the tool, redo once and compare with the
scene after the tool. Report: reports/validation/undo-redo-all.json.

Run: pwsh scripts/mayapy.ps1 validation/undo-redo-all.py [tool-id-prefix ...]
"""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from maya import standalone  # noqa: E402
standalone.initialize(name='python')
from maya import cmds  # noqa: E402
from ubik_maya_tools.core.builtins import builtin_registry  # noqa: E402
from ubik_maya_tools.ui.forms import FORMS  # noqa: E402

# Tools that change files, preferences or the session rather than the scene, or have no undo
# by design (file import, tool settings).
SKIP_PREFIX = ('workbench.', 'pose.to_shelf', 'file.', 'security.', 'install', 'mesh.edge_constraint',
               'scene.recover', 'playblast.capture')
PREFIXES = tuple(sys.argv[1:])


def defaults(tool_id):
    values = {}
    for field in FORMS.get(tool_id, []):
        name, kind, default = field[0], field[2], field[3]
        if kind in {'bezier', 'retention'}:
            return None
        if kind == 'optional_number':
            value = float(default) if str(default).strip() else None
        elif kind in {'words', 'optional_words', 'nodes', 'components'}:
            value = str(default).split() or (None if kind in {'optional_words', 'components'} else [])
        elif kind in {'source', 'text', 'file_open', 'file_save'}:
            value = str(default).strip()
        else:
            value = default
        values[name] = value
    return values


def scene(selected):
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


def snapshot():
    state = {}
    for node in cmds.ls(dag=True, long=True, type='transform') or []:
        uid = cmds.ls(node, uuid=True)[0]
        try:
            state[uid] = tuple(round(v, 3) for v in cmds.xform(node, query=True, worldSpace=True, matrix=True))
        except RuntimeError:
            state[uid] = None
    return state


def diff(a, b):
    added, removed = set(b) - set(a), set(a) - set(b)
    moved = [k for k in set(a) & set(b) if a[k] != b[k]]
    out = []
    if added:
        out.append('多出 %d 个节点：%s' % (len(added), ', '.join(sorted(cmds.ls(list(added)) or [])[:3])))
    if removed:
        out.append('缺少 %d 个节点' % len(removed))
    if moved:
        out.append('%d 个节点位置不同：%s' % (len(moved), ', '.join((cmds.ls(moved) or [])[:3])))
    return '；'.join(out)


report = {'checked': 0, 'undo_failed': {}, 'redo_failed': {}, 'errors': {}}
registry = builtin_registry()
for spec in registry.list_tools():
    if spec.id.startswith(SKIP_PREFIX) or (PREFIXES and not spec.id.startswith(PREFIXES)):
        continue
    params = defaults(spec.id)
    if params is None:
        continue
    for selected in (False, True):
        key = spec.id + (' (selected)' if selected else '')
        try:
            scene(selected)
            cmds.undoInfo(state=True, infinity=True)
            cmds.flushUndo()
            before = snapshot()
            registry.resolve(spec.id)(**params)
        except (ValueError, RuntimeError):
            continue
        except Exception:
            report['errors'][key] = traceback.format_exc(limit=-2)
            continue
        try:
            after = snapshot()
            if before == after:
                continue  # inspection or attribute-only tool: nothing to compare here
            report['checked'] += 1
            cmds.undo()
            problem = diff(before, snapshot())
            if problem:
                report['undo_failed'][key] = problem
                continue
            cmds.redo()
            problem = diff(after, snapshot())
            if problem:
                report['redo_failed'][key] = problem
        except Exception:
            report['errors'][key] = traceback.format_exc(limit=-2)

(ROOT / 'reports/validation/undo-redo-all.json').write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                                             encoding='utf-8')
print('checked', report['checked'], 'undo_failed', len(report['undo_failed']), 'redo_failed',
      len(report['redo_failed']), 'errors', len(report['errors']))
