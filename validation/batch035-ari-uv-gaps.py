import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import ari_uv as uv
from ubik_maya_tools.features import ari_modeling as mod

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        check(name, True)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def pos(node, index):
    return cmds.polyEditUV(f'{node}.map[{index}]', query=True)


def all_uvs(node):
    count = cmds.polyEvaluate(node, uvcoord=True)
    return [tuple(round(x, 5) for x in pos(node, i)) for i in range(count)]


def bbox(node):
    values = all_uvs(node)
    return min(v[0] for v in values), min(v[1] for v in values), max(v[0] for v in values), max(v[1] for v in values)


def close(a, b, eps=1e-4):
    return all(abs(x - y) < eps for x, y in zip(a, b))


# uv.gridding scope='selected'
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
clean = all_uvs(plane)
corner = [i for i, p in enumerate(clean) if p[0] >= .5 and p[1] >= .5 and p != (.5, .5)]
for n, i in enumerate(corner):
    cmds.polyEditUV(f'{plane}.map[{i}]', u=.03 * (n + 1), v=-.02 * (n + 1))
before = all_uvs(plane)
cmds.select([f'{plane}.map[{i}]' for i in corner])
uv.uv_gridding(scope='selected')
check('gridding-selected-completes-corners', close([c for p in all_uvs(plane) for c in p], [c for p in clean for c in p]))
check('gridding-selected-other-uvs-fixed', all(all_uvs(plane)[i] == before[i] for i in range(len(clean)) if i not in corner))
cmds.undo()
check('gridding-selected-undo', all_uvs(plane) == before)
single = cmds.polyPlane(sx=1, sy=1, ch=False)[0]
for i in range(4):
    cmds.polyEditUV(f'{single}.map[{i}]', u=.01 * i, v=.013 * (3 - i))
cmds.select(f'{single}.map[0:3]')
rejects('gridding-selected-no-aligned-face', uv.uv_gridding, scope='selected')

# uv.edge_texel_density geometry modes
new()
plane = cmds.polyPlane(width=10, height=10, sx=4, sy=4, ch=False)[0]
cmds.xform(plane, translation=(5, 0, 0))
cmds.select(f'{plane}.e[0]')
uv.uv_edge_texel_density(action='scale_mesh', texture_size=1024, target_pixels=5120, per_length=100,
                         mesh_pivot='shell')
box = cmds.exactWorldBoundingBox(plane)
check('density-scale-mesh-doubles', abs((box[3] - box[0]) - 20) < 1e-3 and abs((box[3] + box[0]) / 2 - 5) < 1e-3)
result = uv.uv_edge_texel_density(nodes=[f'{plane}.e[0]'], texture_size=1024, target_pixels=5120, per_length=100)
check('density-after-mesh-scale-on-target', abs(result.details[0]['pixels_per_length'] - 5120) < 1)
cmds.undo()
box = cmds.exactWorldBoundingBox(plane)
check('density-scale-mesh-undo', abs((box[3] - box[0]) - 10) < 1e-3)
cmds.select(f'{plane}.e[0]')
uv.uv_edge_texel_density(action='scale_transform', texture_size=1024, target_pixels=5120, per_length=100)
check('density-scale-transform', close(cmds.getAttr(plane + '.scale')[0], (2, 2, 2)))
cmds.undo()
check('density-scale-transform-undo', close(cmds.getAttr(plane + '.scale')[0], (1, 1, 1)))
cmds.setAttr(plane + '.scaleX', lock=True)
rejects('density-locked-scale-rejected', uv.uv_edge_texel_density, nodes=[f'{plane}.e[0]'],
        action='scale_transform')
cmds.setAttr(plane + '.scaleX', lock=False)
new()
a = cmds.polyPlane(width=10, height=10, sx=4, sy=4, ch=False)[0]
b = cmds.polyPlane(width=10, height=10, sx=4, sy=4, ch=False)[0]
cmds.xform(b, translation=(20, 0, 0))
merged = cmds.polyUnite(a, b, ch=False)[0]
count = cmds.polyEvaluate(merged, vertex=True)
before = [cmds.pointPosition(f'{merged}.vtx[{i}]', world=True) for i in range(count)]
cmds.select(f'{merged}.e[0]')
uv.uv_edge_texel_density(action='scale_mesh_shell', texture_size=1024, target_pixels=5120, per_length=100)
after = [cmds.pointPosition(f'{merged}.vtx[{i}]', world=True) for i in range(count)]
moved = sum(1 for p, q in zip(before, after) if not close(p, q))
check('density-scale-mesh-shell-only-one-piece', moved == count // 2 - 1 or moved == count // 2)

# uv.shell_move
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
before = all_uvs(plane)
uv.uv_shell_move(nodes=[f'{plane}.map[0]'], direction='up', amount='1/4')
check('shell-move-fraction', all(abs(q[1] - p[1] - .25) < 1e-4 and abs(q[0] - p[0]) < 1e-6
                                 for p, q in zip(before, all_uvs(plane))))
cmds.undo()
check('shell-move-undo', all_uvs(plane) == before)
rejects('shell-move-bad-amount', uv.uv_shell_move, nodes=[plane], amount='1/0')

# uv.export_reference_plane + uv.fit round trip
new()
source = cmds.polyPlane(sx=1, sy=1, ch=False)[0]
cmds.polyEditUV(f'{source}.map[*]', pivotU=0, pivotV=0, scaleU=.2, scaleV=.4)
cmds.polyEditUV(f'{source}.map[*]', u=.2, v=.2)
result = uv.uv_export_reference_plane(nodes=[source], rect='0.5 0.5 1 1')
exported = result.changed[0]
check('export-plane-two-faces', cmds.polyEvaluate(exported, face=True) == 2)
box = cmds.exactWorldBoundingBox(exported)
check('export-plane-layout-u-minus-v', close((box[0], box[2], box[3], box[5]), (.2, -1, 1, -.2)))
target = cmds.polyPlane(sx=1, sy=1, ch=False)[0]
uv.uv_fit(nodes=[target], reference=[f'{exported}.f[0:1]'], pick='order')
check('export-plane-usable-as-fit-reference', close(bbox(target), (.2, .2, .4, .6)))
for _ in range(3):  # 适配、创建目标平面、导出
    cmds.undo()
check('export-plane-undo', not cmds.objExists(exported))
rejects('export-plane-bad-rect', uv.uv_export_reference_plane, nodes=[source], rect='1 1 0 0')

# uv.symmetry
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
clean = all_uvs(plane)
right = next(i for i, p in enumerate(clean) if p == (1, .5))
left = next(i for i, p in enumerate(clean) if p == (0, .5))
uv.uv_symmetry(nodes=[plane], action='check', centre=.5)
check('symmetry-clean-plane', not cmds.ls(selection=True))
cmds.polyEditUV(f'{plane}.map[{right}]', u=.0005)
uv.uv_symmetry(nodes=[plane], action='check', centre=.5)
check('symmetry-check-selects-pair', len(cmds.ls(selection=True, flatten=True)) == 2)
before = all_uvs(plane)
uv.uv_symmetry(nodes=[plane], action='distance', centre=.5, keep='plus')
check('symmetry-distance-moves-minus', abs(pos(plane, left)[0] + .0005) < 1e-6 and not cmds.ls(selection=True))
cmds.undo()
check('symmetry-distance-undo', all_uvs(plane) == before)
cmds.polyEditUV(f'{plane}.map[{right}]', u=.05)
uv.uv_symmetry(nodes=[plane], action='topology', centre=.5, keep='minus')
check('symmetry-topology-restores-plus', close(pos(plane, right), (1, .5)))
cmds.undo()
uv.uv_symmetry(nodes=[plane], action='from_vertices', centre=.5, keep='minus')
check('symmetry-from-vertices', close(pos(plane, right), (1, .5)))
cmds.undo()
check('symmetry-from-vertices-undo', abs(pos(plane, right)[0] - 1.0505) < 1e-6)
rejects('symmetry-bad-action', uv.uv_symmetry, nodes=[plane], action='spin')

# mesh.select_irregular_quads
new()
plane = cmds.polyPlane(sx=1, sy=1, ch=False)[0]
mod.select_irregular_quads(nodes=[plane], kind='nonplanar')
check('irregular-clean-quad', not cmds.ls(selection=True))
cmds.xform(f'{plane}.vtx[0]', relative=True, translation=(0, 1, 0))
mod.select_irregular_quads(nodes=[plane], kind='nonplanar')
check('irregular-nonplanar', cmds.ls(selection=True, flatten=True) == [f'{plane}.f[0]'])
cmds.undo()
check('irregular-undo-restores-selection', not cmds.ls(selection=True))
cmds.xform(f'{plane}.vtx[0]', relative=True, translation=(0, -1, 0))
p0 = cmds.pointPosition(f'{plane}.vtx[0]', local=True)
cmds.xform(f'{plane}.vtx[0]', objectSpace=True, translation=(-p0[0] * .6, 0, -p0[2] * .6))
mod.select_irregular_quads(nodes=[plane], kind='concave')
check('irregular-concave', cmds.ls(selection=True, flatten=True) == [f'{plane}.f[0]'])
mod.select_irregular_quads(nodes=[plane], kind='wide')
check('irregular-wide-includes-concave', cmds.ls(selection=True, flatten=True) == [f'{plane}.f[0]'])
rejects('irregular-bad-kind', mod.select_irregular_quads, nodes=[plane], kind='round')

(ROOT/'reports/validation/batch035-ari-uv-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
