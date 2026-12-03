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


# uv.ratio
new()
plane = cmds.polyPlane(width=4, height=1, sx=4, sy=1, ch=False)[0]
for vertex in range(10):
    p = cmds.pointPosition(f'{plane}.vtx[{vertex}]', local=True)
    column = vertex % 5
    cmds.xform(f'{plane}.vtx[{vertex}]', objectSpace=True, translation=([-2, -1.5, 0, .5, 2][column], p[1], p[2]))
row = sorted(i for i in range(10) if abs(pos(plane, i)[1]) < 1e-6)
before = all_uvs(plane)
cmds.select([f'{plane}.map[{i}]' for i in row])
uv.uv_ratio(straight=True)
us = sorted(pos(plane, i)[0] for i in row)
check('ratio-follows-3d-lengths', abs(us[1] - .125) < 1e-4 and abs(us[3] - .625) < 1e-4 and abs(us[4] - 1) < 1e-4)
cmds.undo()
check('ratio-undo', all_uvs(plane) == before)
cmds.select(plane)
rejects('ratio-object-selection-rejected', uv.uv_ratio)
grid = cmds.polyPlane(width=4, height=4, sx=4, sy=4)[0]
cmds.xform(f'{grid}.vtx[0:4]', relative=True, translation=(0, 0, -1))
before = all_uvs(grid)
cmds.select(f'{grid}.map[12]')
uv.uv_ratio()
check('ratio-one-uv-cross', all_uvs(grid) != before and all_uvs(grid)[12] == before[12])
cmds.undo()
cmds.select([f'{grid}.map[0]', f'{grid}.map[15]'])
uv.uv_ratio(straight=False)
changed = {i for i, (x, y) in enumerate(zip(before, all_uvs(grid))) if x != y}
check('ratio-two-uv-segment', changed and changed <= {5, 10})

# uv.gridding
new()
plane = cmds.polyPlane(sx=3, sy=3, ch=False)[0]
for i in range(16):
    cmds.polyEditUV(f'{plane}.map[{i}]', u=.02 * ((i * 7) % 3 - 1), v=.015 * ((i * 5) % 3 - 1))
before = all_uvs(plane)
uv.uv_gridding(nodes=[plane], spacing='uniform', fit='bounds')
after = all_uvs(plane)
check('gridding-aligns-columns-and-rows', len({round(p[0], 4) for p in after}) == 4 and len({round(p[1], 4) for p in after}) == 4)
cmds.undo()
check('gridding-undo', all_uvs(plane) == before)
sphere = cmds.polySphere(ch=False)[0]
rejects('gridding-non-grid-shell-rejected', uv.uv_gridding, nodes=[sphere])

# uv.fit
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
before = all_uvs(plane)
uv.uv_fit(nodes=[plane], rect='0.2 0.2 0.4 0.6')
box = bbox(plane)
check('fit-matches-rect', all(abs(a - b) < 1e-4 for a, b in zip(box, (.2, .2, .4, .6))))
cmds.undo()
check('fit-undo', all_uvs(plane) == before)
rejects('fit-bad-rect-rejected', uv.uv_fit, nodes=[plane], rect='1 1 0 0')

# uv.shell_transform
cmds.polyEditUV(f'{plane}.map[*]', pivotU=0, pivotV=0, scaleU=.5, scaleV=1)
before = all_uvs(plane)
uv.uv_shell_transform(nodes=[plane], operation='rotate_ccw', keep_bounds=True)
check('rotate-keeps-bounds', all(abs(a - b) < 1e-4 for a, b in zip(bbox(plane), (0, 0, .5, 1))) and all_uvs(plane) != before)
cmds.undo()
check('rotate-undo', all_uvs(plane) == before)
rejects('shell-transform-bad-operation', uv.uv_shell_transform, nodes=[plane], operation='spin')

# uv.pixel_scale
new()
plane = cmds.polyPlane(sx=1, sy=1, ch=False)[0]
before = all_uvs(plane)
uv.uv_pixel_scale(nodes=[plane], pixels=1, direction='grow', width=1024, height=1024)
box = bbox(plane)
check('pixel-scale-grows-two-pixels', abs((box[2] - box[0]) - (1 + 2 / 1024)) < 1e-4)
cmds.undo()
check('pixel-scale-undo', all_uvs(plane) == before)
rejects('pixel-scale-zero-rejected', uv.uv_pixel_scale, nodes=[plane], pixels=0)

# uv.select_flipped
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
cmds.select(clear=True)
uv.uv_select_flipped(nodes=[plane])
check('flipped-none-on-clean-plane', not cmds.ls(selection=True))
cmds.polyEditUV(f'{plane}.map[*]', pivotU=.5, pivotV=.5, scaleU=-1)
cmds.select(plane)
uv.uv_select_flipped(check='flipped')
check('flipped-faces-selected', len(cmds.ls(selection=True, flatten=True)) == 4)
cmds.undo()
check('flipped-undo-restores-selection', cmds.ls(selection=True, long=True) == cmds.ls(plane, long=True))
rejects('flipped-bad-check', uv.uv_select_flipped, nodes=[plane], check='sideways')

# uv.edge_texel_density
new()
plane = cmds.polyPlane(width=10, height=10, sx=4, sy=4, ch=False)[0]
cmds.select(f'{plane}.e[0]')
result = uv.uv_edge_texel_density(texture_size=1024, per_length=100)
check('density-measure', abs(result.details[0]['pixels_per_length'] - 10240) < 1)
before = all_uvs(plane)
uv.uv_edge_texel_density(action='scale', texture_size=1024, target_pixels=5120, per_length=100, pivot='origin')
check('density-scale-halves-shell', abs(bbox(plane)[2] - .5) < 1e-4)
cmds.undo()
check('density-undo', all_uvs(plane) == before)
cmds.select(plane)
rejects('density-needs-edges', uv.uv_edge_texel_density)

# uv.snap_sew
new()
plane = cmds.polyPlane(width=2, height=1, sx=2, sy=1, ch=False)[0]
middle = [e for e in range(cmds.polyEvaluate(plane, edge=True))
          if all(abs(cmds.pointPosition(v, world=True)[0]) < 1e-6
                 for v in cmds.ls(cmds.polyListComponentConversion(f'{plane}.e[{e}]', toVertex=True), flatten=True))]
cmds.polyMapCut(f'{plane}.e[{middle[0]}]', constructionHistory=False)
count = cmds.polyEvaluate(plane, uvcoord=True)
vertices = cmds.ls(cmds.polyListComponentConversion(f'{plane}.e[{middle[0]}]', toVertex=True), flatten=True)
seam = cmds.ls(cmds.polyListComponentConversion(vertices, toUV=True), flatten=True)
left = [u for u in seam if cmds.ls(cmds.polyListComponentConversion(u, toFace=True), flatten=True) ==
        cmds.ls(cmds.polyListComponentConversion(seam[0], toFace=True), flatten=True)]
right_shell = [u for u in cmds.ls(f'{plane}.map[*]', flatten=True) if u not in left and
               pos(plane, int(u.rsplit('[', 1)[1][:-1]))[0] >= .5 - 1e-6]
cmds.polyEditUV(right_shell, u=.3, v=.2)
cmds.select(left)
uv.uv_snap_sew(mode='shell', merge=True)
check('snap-shell-merges-seam', cmds.polyEvaluate(plane, uvcoord=True) == count - 2)
cmds.undo()
check('snap-shell-undo', cmds.polyEvaluate(plane, uvcoord=True) == count)
cmds.select(left)
uv.uv_snap_sew(mode='uvs', merge=False)
partner_positions = sorted(tuple(round(x, 5) for x in cmds.polyEditUV(u, query=True)) for u in seam)
check('snap-uvs-moves-partners', len(set(partner_positions)) == 2)
cmds.undo()
cmds.select(f'{plane}.map[0]')
corner_partner_free = len(cmds.ls(cmds.polyListComponentConversion(cmds.polyListComponentConversion(f'{plane}.map[0]', toVertex=True), toUV=True), flatten=True)) == 1
if corner_partner_free:
    rejects('snap-without-seam-rejected', uv.uv_snap_sew)

# mesh.grow_edge_ring
new()
plane = cmds.polyPlane(sx=6, sy=6, ch=False)[0]
ring = cmds.polySelect(plane, edgeRing=20, noSelection=True)
cmds.select(f'{plane}.e[20]')
mod.grow_edge_ring(steps=2)
grown = len(cmds.ls(selection=True, flatten=True))
cmds.undo()
check('grow-ring-two-steps', grown == 5 and len(cmds.ls(selection=True, flatten=True)) == 1)
cmds.select(f'{plane}.e[20]')
mod.grow_edge_ring(steps=2, skip=1)
check('grow-ring-skip', len(cmds.ls(selection=True, flatten=True)) == 3)
rejects('grow-ring-bad-steps', mod.grow_edge_ring, nodes=[f'{plane}.e[20]'], steps=0)

# material.select_linked
new()
a = cmds.polyCube(ch=False)[0]
b = cmds.polyCube(ch=False)[0]
material = cmds.shadingNode('lambert', asShader=True, name='ariRed')
group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='ariRedSG')
cmds.connectAttr(material + '.outColor', group + '.surfaceShader')
cmds.sets(a, edit=True, forceElement=group)
cmds.select(material)
mod.select_material_linked()
check('material-to-objects', cmds.ls(selection=True, long=True, objectsOnly=True)[0].startswith(cmds.ls(a, long=True)[0]))
cmds.undo()
check('material-select-undo', cmds.ls(selection=True) == [material])
cmds.select(a)
mod.select_material_linked()
check('object-to-material', cmds.ls(selection=True) == [material])
cmds.select([a, b, material])
mod.select_material_linked()
check('objects-and-material-filter', all(n.split('.')[0].split('|')[1] == a for n in cmds.ls(selection=True, long=True)))
cmds.select(clear=True)
rejects('material-empty-selection', mod.select_material_linked)

# mesh.select_special_edges
new()
plane = cmds.polyPlane(sx=2, sy=2, ch=False)[0]
cmds.polyCrease(f'{plane}.e[3]', value=2)
mod.select_special_edges(nodes=[plane], kind='crease')
check('crease-edges', cmds.ls(selection=True, flatten=True) == [f'{plane}.e[3]'])
cmds.undo()
cmds.polySoftEdge(plane, angle=0, constructionHistory=False)
mod.select_special_edges(nodes=[plane], kind='planar_hard', max_angle=1)
check('planar-hard-edges', len(cmds.ls(selection=True, flatten=True)) == 4)
rejects('special-edges-bad-kind', mod.select_special_edges, nodes=[plane], kind='wavy')

# mesh.center_crossing
new()
plane = cmds.polyPlane(width=2, height=2, sx=2, sy=2, ch=False)[0]
cmds.xform(f'{plane}.vtx[4]', objectSpace=True, translation=(.3, 0, 0))
mod.center_crossing_faces(nodes=[plane], mode='select')
check('crossing-faces-selected', len(cmds.ls(cmds.filterExpand(cmds.ls(selection=True), selectionMask=34) or [], flatten=True)) == 2)
mod.center_crossing_faces(nodes=[plane], mode='fix')
check('crossing-fix-moves-vertex', abs(cmds.xform(f'{plane}.vtx[4]', query=True, objectSpace=True, translation=True)[0]) < 1e-6)
cmds.undo()
check('crossing-fix-undo', abs(cmds.xform(f'{plane}.vtx[4]', query=True, objectSpace=True, translation=True)[0] - .3) < 1e-6)
rejects('crossing-bad-axis', mod.center_crossing_faces, nodes=[plane], axis='W')

# referenced / locked input is rejected before writing
cmds.lockNode(plane, lock=True)
rejects('locked-mesh-rejected', uv.uv_fit, nodes=[plane])
cmds.lockNode(plane, lock=False)

(ROOT/'reports/validation/batch030-ari-uv.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
