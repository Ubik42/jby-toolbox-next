import json
import math
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import uv_tools, mesh_tools, rename_tools

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call, error=ValueError):
    try:
        call()
    except error:
        check(name, True)
    else:
        raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def uvs(node):
    return cmds.polyEditUV(node + '.map[*]', query=True)


# uv.transfer：最后选择为来源，拓扑采样
new()
src = cmds.polyPlane(sx=3, sy=3, name='src')[0]
cmds.polyEditUV(src + '.map[*]', scaleU=0.5, pivotU=0, pivotV=0)
cmds.delete(src, ch=True)
dst = cmds.polyPlane(sx=3, sy=3, name='dst')[0]
cmds.move(5, 0, 0, dst)
other = cmds.polyPlane(sx=2, sy=2, name='other')[0]
before = uvs(dst)
cmds.select(dst, other, src)
res = uv_tools.transfer_uvs()
check('transfer-topology-copies-uv', all(abs(a-b) < 1e-5 for a, b in zip(uvs(dst), uvs(src))))
check('transfer-skips-mismatched-topology', any('other' in k for k in res.skipped))
cmds.undo()
check('transfer-undo', uvs(dst) == before)
# 蒙皮目标写入原始形状
cmds.select(clear=True)
joint = cmds.joint(position=(5, 0, 0))
cmds.select(clear=True)
cmds.skinCluster(joint, dst)
res = uv_tools.transfer_uvs([dst, src])
check('transfer-deformed-target-uses-orig', res.details[0]['receiver'] == '底层原始形状' and cmds.ls(cmds.listHistory(dst), type='skinCluster'))
check('transfer-deformed-uv-visible', abs(max(uvs(dst)[0::2]) - 0.5) < 1e-5)
rejects('transfer-needs-two', lambda: uv_tools.transfer_uvs([src]))

# uv.check
new()
plane = cmds.polyPlane(sx=2, sy=1, name='uvp')[0]
cmds.polyEditUV(plane + '.map[*]', uValue=0.25, relative=True)
uv_tools.select_uv_problem_faces([plane], check='cross_tile')
check('cross-tile-faces', len(cmds.ls(selection=True, flatten=True)) == 1)
cmds.polyEditUV(plane + '.map[*]', uValue=-0.25, relative=True)
res = uv_tools.select_uv_problem_faces([plane], check='overlap')
check('no-overlap-on-clean-layout', res.details[0]['faces'] == 0)
cmds.polyMapCut(plane + '.e[*]')
face1 = cmds.polyListComponentConversion(plane + '.f[1]', toUV=True)
cmds.polyEditUV(face1, uValue=-0.25, relative=True)
res = uv_tools.select_uv_problem_faces([plane], check='overlap')
check('overlap-edge-crossing', len(cmds.ls(selection=True, flatten=True)) == 2 and res.details[0]['faces'] == 2)
cmds.polyEditUV(face1, uValue=-0.25, relative=True)
res = uv_tools.select_uv_problem_faces([plane], check='overlap')
check('overlap-stacked-faces', res.details[0]['faces'] == 2)
rejects('uv-check-bad-mode', lambda: uv_tools.select_uv_problem_faces([plane], check='x'))

# uv.checker
new()
cube = cmds.polyCube(name='box')[0]
uv_tools.checker_material([cube], action='assign', repeat=8)
sg = cmds.listConnections(cmds.listRelatives(cube, shapes=True)[0], type='shadingEngine')
check('checker-assigned', sg == ['ubikUvChecker_SG'] and cmds.getAttr('ubikUvChecker_P2D.repeatU') == 8)
cmds.undo()
check('checker-undo', not cmds.objExists('ubikUvChecker_SG'))
uv_tools.checker_material([cube], action='assign')
uv_tools.checker_material(action='delete')
check('checker-delete', not cmds.objExists('ubikUvChecker_MAT') and cmds.listConnections(cmds.listRelatives(cube, shapes=True)[0], type='shadingEngine') == ['initialShadingGroup'])
rejects('checker-missing-texture', lambda: uv_tools.checker_material([cube], texture='Z:/none.png'))

# mesh.select_components
new()
tri = cmds.polyCube(name='tri')[0]
cmds.polyTriangulate(tri + '.f[0]')
mesh_tools.select_mesh_components([tri], kind='triangles')
check('select-triangles', len(cmds.ls(selection=True, flatten=True)) == 2)
plane = cmds.polyPlane(sx=2, sy=2, name='border')[0]
mesh_tools.select_mesh_components([plane], kind='border')
check('select-border-edges', len(cmds.ls(selection=True, flatten=True)) == 8)
res = mesh_tools.select_mesh_components([tri], kind='ngons')
check('select-none-clears', not cmds.ls(selection=True) and res.details[0]['count'] == 0)
rejects('select-bad-kind', lambda: mesh_tools.select_mesh_components([tri], kind='x'))

# mesh.nth_edge
new()
plane = cmds.polyPlane(sx=6, sy=6, name='grid')[0]
cmds.select(plane + '.e[1]')
mesh_tools.select_every_nth_edge(mode='ring', step=2)
check('nth-ring', len(cmds.ls(selection=True, flatten=True)) == 4)
cmds.select(plane + '.e[31]')
mesh_tools.select_every_nth_edge(mode='ring_loops', step=2)
picked = {int(e.rsplit('[', 1)[1][:-1]) for e in cmds.ls(selection=True, flatten=True)}
check('alternate-loops', {5, 18, 31, 44, 57, 70, 9, 22, 35, 48, 61, 74} <= picked and 33 not in picked)
cmds.select(plane)
rejects('nth-needs-edges', lambda: mesh_tools.select_every_nth_edge())

# mesh.unsmooth
new()
cube = cmds.polyCube(ch=False, name='smoothBox')[0]
cmds.polySmooth(cube, divisions=1)
cmds.delete(cube, ch=True)
mesh_tools.unsmooth_mesh([cube])
check('unsmooth-restores-cube', cmds.polyEvaluate(cube, vertex=True) == 8 and cmds.polyEvaluate(cube, face=True) == 6)
cmds.undo()
check('unsmooth-undo', cmds.polyEvaluate(cube, vertex=True) == 26)
tri = cmds.polyCube(ch=False, name='triBox')[0]
cmds.polyTriangulate(tri)
rejects('unsmooth-rejects-triangles', lambda: mesh_tools.unsmooth_mesh([tri]))

# mesh.arc_edge_loop
new()
plane = cmds.polyPlane(sx=8, sy=1, w=8, h=1, ch=False, name='strip')[0]
cmds.move(0, 1, 0, plane + '.vtx[4]', relative=True)
row = cmds.polyListComponentConversion(plane + '.vtx[0:8]', toEdge=True, internal=True)
cmds.select(row)
mesh_tools.arc_edge_loop(even=True)
pts = [cmds.pointPosition(f'{plane}.vtx[{i}]', world=True) for i in range(9)]
# 外接圆：(-4,0,.5),(0,1,.5),(4,0,.5) → 圆心 y=-7.5，半径 8.5
check('arc-on-circle', all(abs(math.dist(p, (0, -7.5, pts[0][2])) - 8.5) < 1e-3 for p in pts))
check('arc-even-spacing', abs(math.dist(pts[0], pts[1]) - math.dist(pts[3], pts[4])) < 1e-3)
cmds.undo()
check('arc-undo', abs(cmds.pointPosition(plane + '.vtx[1]', world=True)[1]) < 1e-6)
cmds.select(plane + '.e[0]', plane + '.e[5]')
rejects('arc-needs-chain', lambda: mesh_tools.arc_edge_loop())

# mesh.curve_to_tube
new()
curve = cmds.curve(degree=1, point=[(0, 0, 0), (0, 5, 0), (3, 8, 0)], name='path')
res = mesh_tools.curve_to_tube([curve], radius=0.5, sections=8)
tube = res.changed[0]
box = cmds.exactWorldBoundingBox(tube)
check('tube-created', cmds.polyEvaluate(tube, face=True) > 0 and abs(box[0] + 0.5) < 0.05)
cmds.setAttr(tube + '.tubeRadius', 1.0)
check('tube-radius-live', abs(cmds.exactWorldBoundingBox(tube)[0] + 1.0) < 0.1)
cmds.undo(); cmds.undo()
check('tube-undo', not cmds.objExists('path_tube'))
rejects('tube-rejects-non-curve', lambda: mesh_tools.curve_to_tube([cmds.polyCube()[0]]))

# mesh.texture_refresh
state = cmds.renderThumbnailUpdate(query=True)
mesh_tools.texture_thumbnail_update('toggle')
check('thumbnail-toggle', cmds.renderThumbnailUpdate(query=True) != state)
mesh_tools.texture_thumbnail_update('on')
check('thumbnail-on', cmds.renderThumbnailUpdate(query=True))
rejects('thumbnail-bad-mode', lambda: mesh_tools.texture_thumbnail_update('x'))

# name.compose
new()
nodes = [cmds.createNode('transform', name='n%d' % i) for i in range(3)]
rename_tools.compose_names(nodes, text='arm_', variable='number', start=1, padding=0, suffix='_ctl')
check('compose-number-auto-pad', cmds.objExists('arm_1_ctl') and cmds.objExists('arm_3_ctl'))
cmds.undo()
check('compose-undo', cmds.objExists('n0'))
rename_tools.compose_names(nodes, placement='prefix', text='L_', variable='upper')
check('compose-letter-prefix', cmds.objExists('L_An0') and cmds.objExists('L_Cn2'))
cmds.undo()
rename_tools.compose_names(['n0'], text='hand', variable='number', padding=3, single_plain=True)
check('compose-single-plain', cmds.objExists('hand'))
rejects('compose-invalid-name', lambda: rename_tools.compose_names(['hand'], text='1x', variable='none'))

# name.swap_from_reference
a = cmds.createNode('transform', name='L_arm_ctl')
b = cmds.createNode('transform', name='control1')
rename_tools.rename_from_reference([a, b], search='L_', replacement='R_')
check('swap-renames-second', cmds.objExists('R_arm_ctl') and cmds.objExists('L_arm_ctl'))
rejects('swap-search-missing', lambda: rename_tools.rename_from_reference(['L_arm_ctl', 'R_arm_ctl'], search='zz'))

# name.attribute_rename
node = cmds.createNode('transform', name='attrNode')
cmds.addAttr(node, longName='oldAttr', keyable=True)
rename_tools.rename_attribute([node], attribute='oldAttr', new_name='newAttr')
check('attribute-renamed', cmds.attributeQuery('newAttr', node=node, exists=True))
cmds.undo()
check('attribute-undo', cmds.attributeQuery('oldAttr', node=node, exists=True))
rejects('attribute-missing', lambda: rename_tools.rename_attribute([node], attribute='nope', new_name='x'))

(ROOT/'reports/validation/batch023-modeling-selection-uv.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
