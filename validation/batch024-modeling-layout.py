import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import (layout, mesh_modeling as mm, mesh_normals as mn, curve_extract as ce,
                                      dynamic_rope as dr, file_obj, camera_clone, texture_warp)

passed = []
TMP = Path(tempfile.mkdtemp(prefix='ubik024_'))


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call, error=ValueError):
    try:
        call()
    except error:
        passed.append(name)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def ty(node):
    return cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)[1]


def curve_length(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(node)
    return om.MFnNurbsCurve(selection.getDagPath(0).extendToShape()).length()


def bbox(node):
    return cmds.exactWorldBoundingBox(node, calculateExactly=True)


# layout.snap_to_ground
new()
ground = cmds.polyPlane(width=20, height=20, name='ground')[0]
cmds.setAttr(ground + '.ty', -2)
box = cmds.polyCube(name='box')[0]
cmds.setAttr(box + '.ty', 5)
below = cmds.polyCube(name='below')[0]
cmds.setAttr(below + '.ty', -5)
r = layout.snap_to_ground(ground=ground, mode='bottom', nodes=[box, below])
check('snap-bottom-on-ground', abs(bbox(box)[1] + 2) < 1e-4)
check('snap-below-skipped', len(r.skipped) == 1)
cmds.undo()
check('snap-undo', abs(ty(box) - 5) < 1e-6)
rejects('snap-needs-ground', lambda: layout.snap_to_ground(ground='', nodes=[box]))

# layout.arrange_grid
new()
cubes = [cmds.polyCube(width=w, height=1, name=f'c{w}')[0] for w in (3, 1, 2)]
for c in cubes:
    cmds.move(5, 5, 5, c)
layout.arrange_grid(columns=2, spacing_x=1, spacing_y=1, plane='xy', order='area', nodes=cubes)
check('arrange-first-at-origin', abs(sum(bbox('c1')[i] + bbox('c1')[i + 3] for i in (0,))) < 1e-4)
check('arrange-gap', abs(bbox('c2')[0] - bbox('c1')[3] - 1) < 1e-4)
check('arrange-second-row', abs((bbox('c3')[1] + bbox('c3')[4]) / 2 - 2) < 1e-4)
cmds.undo()
check('arrange-undo', abs(bbox('c1')[0] - 4.5) < 1e-4)

# layout.distribute_along_axis
new()
cubes = [cmds.polyCube(width=w, name=f'd{w}')[0] for w in (1, 2, 4)]
layout.distribute_along_axis(axis='x', direction='plus', spacing=0.5, nodes=cubes)
check('distribute-adjacent', abs(bbox('d2')[0] - 1.0) < 1e-4 and abs(bbox('d4')[0] - 3.5) < 1e-4)
cmds.undo()
check('distribute-undo', abs(bbox('d4')[0] + 2) < 1e-4)
rejects('distribute-needs-two', lambda: layout.distribute_along_axis(nodes=cubes[:1]))

# layout.scatter_on_surface
new()
ground = cmds.polyPlane(width=10, height=10, name='ground')[0]
tree = cmds.polyCone(name='tree')[0]
r = layout.scatter_on_surface(ground=ground, count=7, seed=3, rotate_max=180, scale_min=.5, scale_max=1.5,
                              align_normal=True, nodes=[tree])
check('scatter-count', len(r.changed) == 7)
check('scatter-on-plane', all(abs(cmds.xform(n, query=True, worldSpace=True, rotatePivot=True)[1]) < 1e-4 for n in r.changed))
cmds.undo()
check('scatter-undo', not cmds.ls('ground_scatter_grp'))

# layout.zero_axis
new()
box = cmds.polyCube()[0]
cmds.move(3, 4, 5, box)
layout.zero_axis(axis='x', nodes=[box])
check('zero-x', abs(cmds.xform(box, query=True, worldSpace=True, rotatePivot=True)[0]) < 1e-6)
cmds.undo()

# mesh.boolean / bake / split / cut plane
new()
main = cmds.polyCube(width=2, height=2, depth=2, name='main')[0]
cutter = cmds.polyCylinder(radius=.5, height=4, name='hole')[0]
r = mm.boolean(operation='difference', nodes=[main, cutter])
check('boolean-result', cmds.objExists(r.changed[0]) and not cmds.ls('hole'))
cmds.undo()
check('boolean-undo', cmds.objExists('main') and cmds.objExists('hole'))
r = mm.boolean(operation='difference', live=True, nodes=['main', 'hole'])
check('boolean-live-history', cmds.ls(cmds.listHistory(r.changed[0]), type='polyCBoolOp') and cmds.objExists('main_bool_cutters'))
mm.bake_boolean(nodes=r.changed)
check('boolean-bake', not cmds.ls(cmds.listHistory('main_bool'), type='polyCBoolOp') and not cmds.objExists('main_bool_cutters'))
rejects('boolean-needs-two', lambda: mm.boolean(nodes=['main_bool']))

new()
main = cmds.polyCube(width=2, height=2, depth=2, name='rock')[0]
plane = mm.create_cut_plane(divisions=4, nodes=[main]).changed[0]
check('cut-plane-size', abs(bbox(plane)[3] - bbox(plane)[0] - 3) < 1e-4)
r = mm.split_boolean(nodes=[main, plane])
vols = [bbox(p) for p in r.changed]
check('split-two-halves', len(r.changed) == 2 and all(abs(b[4] - b[1] - 1) < 1e-3 for b in vols))
cmds.undo()
check('split-undo', cmds.objExists('rock') and cmds.objExists('rock_cutPlane'))

# mesh.bake_pivot / flip_mirror / select_edges
new()
box = cmds.polyCube(name='pv')[0]
cmds.move(2, 0, 0, 'pv.vtx[*]', relative=True)
cmds.setAttr(box + '.ry', 30)
mm.bake_pivot(nodes=[box])
check('bake-pivot', abs(cmds.getAttr(box + '.ry') - 30) < 1e-4 and abs(cmds.getAttr(box + '.tx') - 2 * 0.8660254) < 1e-4)
cmds.undo()
check('bake-pivot-undo', abs(cmds.getAttr(box + '.tx')) < 1e-6)
cmds.move(0, 0, 0, box)
r = mm.flip_mirror(mode='mirror_copy', axis='x', pivot='world', nodes=[box])
copy = r.changed[0]
check('mirror-copy', abs(bbox(copy)[3] + bbox(box)[0]) < 1e-4)
cmds.undo()
r = mm.flip_mirror(mode='flip_world', axis='y', nodes=[box])
check('flip-world-same-bbox', abs(bbox(box)[4] - 0.5) < 1e-4)
cmds.undo()
new()
cyl = cmds.polyCylinder(subdivisionsAxis=8, subdivisionsHeight=2)[0]
cmds.polySoftEdge(cyl, angle=30, constructionHistory=False)
mm.select_edges(mode='hard', nodes=[cyl])
check('select-hard-edges', len(cmds.ls(selection=True, flatten=True)) == 32)
mm.select_edges(mode='flat', max_angle=1, nodes=[cyl])
check('select-flat-edges', len(cmds.ls(selection=True, flatten=True)) == 8)

# mesh.md_cloth_retopo
new()
flat = cmds.polyPlane(width=4, height=6, subdivisionsX=2, subdivisionsY=2, axis=(0, 0, 1), name='flat')[0]
shaped = cmds.polyPlane(width=4, height=6, subdivisionsX=2, subdivisionsY=2, axis=(0, 0, 1), name='shaped')[0]
cmds.move(0, 0, 3, shaped)
cmds.move(1, 0, 0, shaped + '.vtx[4]', relative=True)
r = mm.md_cloth_retopo(shaped=shaped, flat=flat, cell_size=.5)
node = r.changed[0]
check('md-retopo-dense', cmds.polyEvaluate(node, face=True) >= 60)
check('md-retopo-wrapped', abs(bbox(node)[2] - 3) < .05)
cmds.undo()
check('md-retopo-undo', not cmds.objExists(node))
rejects('md-retopo-same', lambda: mm.md_cloth_retopo(shaped=flat, flat=flat))

# mesh normals
new()
sphere = cmds.polySphere(subdivisionsX=8, subdivisionsY=6)[0]
mn.normal_direction(mode='set', axis='y', nodes=[sphere + '.vtx[0]'])
check('normal-set-y', abs(mn._normal(sphere + '.vtx[0]')[1] - 1) < 1e-4)
cmds.undo()
check('normal-set-undo', abs(mn._normal(sphere + '.vtx[0]')[1] - 1) > 1e-3)
loc = cmds.spaceLocator()[0]
cmds.move(0, 10, 0, loc)
mn.normal_direction(mode='toward', target=loc, strength=1, nodes=[sphere + '.vtx[1]'])
check('normal-toward', mn._normal(sphere + '.vtx[1]')[1] > .9)
mn.normal_state(operation='spherical', nodes=[sphere + '.vtx[2]'])
check('normal-spherical', abs(mn._normal(sphere + '.vtx[2]')[1]) < .9)
mn.normal_state(operation='lock', nodes=[sphere])
check('normal-lock', all(cmds.polyNormalPerVertex(sphere + '.vtx[3]', query=True, freezeNormal=True)))
mn.normal_state(operation='hard', nodes=[sphere])
mn.copy_normal(nodes=[sphere + '.vtx[1]'])
mn.paste_normal(nodes=[sphere + '.vtx[5]'])
check('normal-paste', abs(mn._normal(sphere + '.vtx[5]')[1] - mn._normal(sphere + '.vtx[1]')[1]) < 1e-3)
other = cmds.polySphere(subdivisionsX=8, subdivisionsY=6)[0]
mn.transfer_attributes(source=sphere, attribute='normals', nodes=[other])
check('transfer-normals', abs(mn._normal(other + '.vtx[1]')[1] - mn._normal(sphere + '.vtx[1]')[1]) < 1e-2)
rejects('normal-target-required', lambda: mn.normal_direction(mode='toward', target='', nodes=[sphere]))

# curves from tubes / pivot / edge loops / intersection
new()
tube = cmds.polyCylinder(radius=.2, height=6, subdivisionsAxis=8, subdivisionsHeight=6, subdivisionsCaps=0, name='tube')[0]
cmds.delete(tube + '.f[48:49]')
capped = cmds.polySphere(radius=.3, subdivisionsX=8, subdivisionsY=10, name='pill')[0]
cmds.move(3, 0, 0, capped)
r = ce.curves_from_tubes(nodes=[tube, capped])
check('tube-curves', len(r.changed) == 2)
crv = r.changed[0]
check('tube-curve-length', abs(curve_length(crv) - 6) < .05)
check('tube-curve-pivot-start', abs(abs(cmds.xform(crv, query=True, worldSpace=True, rotatePivot=True)[1]) - 3) < 1e-3)
cmds.undo()
check('tube-curves-undo', not cmds.objExists('curvesFromTubes_grp'))
r = ce.curves_from_tubes(wire=True, nodes=[tube])
check('tube-wire', cmds.ls(cmds.listHistory(tube), type='wire'))
rejects('tube-bad-topology', lambda: ce.curves_from_tubes(nodes=[cmds.polyCube()[0]]))

new()
curve = cmds.curve(point=[(1, 1, 1), (2, 1, 1), (3, 2, 1), (4, 2, 2)])
ce.pivot_to_start(nodes=[curve])
check('pivot-start', cmds.xform(curve, query=True, worldSpace=True, rotatePivot=True) == [1, 1, 1])
cmds.undo()
cyl = cmds.polyCylinder(subdivisionsAxis=8, subdivisionsHeight=4)[0]
r = ce.curves_from_edge_loops(nodes=[cyl + '.e[8]'])
check('edge-loop-curves', len(r.changed) == 5)
cmds.undo()
check('edge-loop-undo', not cmds.ls(type='nurbsCurve', long=True) or len(cmds.ls(type='nurbsCurve')) == 1)

new()
a = cmds.polySphere(radius=1)[0]
b = cmds.polyCube(width=1.5, height=1.5, depth=1.5)[0]
cmds.move(1, 0, 0, b)
r = ce.mesh_intersection_curves(nodes=[a, b])
check('intersection-curves', r.changed and not cmds.ls(type='pfxToon'))
cmds.undo()
check('intersection-undo', not cmds.ls(type='nurbsCurve'))

# dynamic rope
new()
floor = cmds.polyPlane(width=20, height=20)[0]
curve = cmds.curve(point=[(-3, 2, 0), (-1, 2, 0), (1, 2, 0), (3, 2, 0)], name='rope')
r = dr.create_rope(radius=.1, v_number=40, nodes=[floor, curve])
group = r.changed[0]
check('rope-created', cmds.objExists(group) and cmds.ls(type='hairSystem') and cmds.ls(type='nRigid'))
cmds.undo()
check('rope-undo', not cmds.ls(type='hairSystem') and cmds.getAttr('rope.visibility'))
r = dr.create_rope(radius=.1, v_number=40, nodes=[curve])
start = r.details[1]
cmds.move(0, 1, 0, start, relative=True)
dr.reset_rope(nodes=[start])
check('rope-reset', abs(cmds.xform(start, query=True, worldSpace=True, translation=True)[1] - 2) < 1e-4)
r = dr.finish_rope(nodes=[start])
check('rope-finish', cmds.objExists('rope_Rope') and cmds.objExists('rope_Poly') and not cmds.ls(type='hairSystem'))
rejects('rope-not-rope', lambda: dr.remove_rope(nodes=['rope_Rope']))

# file OBJ
new()
cubes = [cmds.polyCube(name=n)[0] for n in ('objA', 'objB')]
folder = TMP/'obj'
r = file_obj.export_obj(folder=str(folder), nodes=cubes)
check('obj-export', sorted(os.listdir(folder)) == ['objA.obj', 'objB.obj'])
new()
r = file_obj.import_obj(folder=str(folder), pattern='obja*', namespace=True)
check('obj-import', len(r.details) == 1 and cmds.ls('obja:*', type='mesh'))
check('obj-import-only-match', len(cmds.ls(type='mesh')) == 1)
rejects('obj-missing-folder', lambda: file_obj.import_obj(folder=str(TMP/'none')))

# camera clone
new()
cam = cmds.camera()[0]
cmds.playbackOptions(minTime=1, maxTime=10)
cmds.setKeyframe(cam + '.tx', time=1, value=0)
cmds.setKeyframe(cam + '.tx', time=10, value=9)
cmds.setKeyframe(cam + '.focalLength', time=1, value=35)
cmds.setKeyframe(cam + '.focalLength', time=10, value=50)
grp = cmds.group(cam)
cmds.setAttr(grp + '.ty', 2)
r = camera_clone.clone_camera(nodes=[cam])
copy = r.changed[0]
check('camera-baked-world', abs(cmds.getAttr(copy + '.tx', time=10) - 9) < 1e-4 and abs(cmds.getAttr(copy + '.ty', time=10) - 2) < 1e-4)
check('camera-lens-baked', abs(cmds.getAttr(cmds.listRelatives(copy, shapes=True, fullPath=True)[0] + '.focalLength', time=10) - 50) < 1e-3 and
      not cmds.listConnections(cmds.listRelatives(copy, shapes=True, fullPath=True)[0] + '.focalLength', type='camera'))
check('camera-no-constraints', not cmds.listRelatives(copy, type='constraint'))
cmds.undo()
check('camera-undo', not cmds.objExists(copy))
rejects('camera-needs-camera', lambda: camera_clone.clone_camera(nodes=[cmds.polyCube()[0]]))

# texture warp / uv sets
new()
plane = cmds.polyPlane(width=1, height=1, subdivisionsX=1, subdivisionsY=1)[0]
texture_warp.uv_sets(operation='copy', uv_set='map1', target_set='uv2', nodes=[plane])
check('uv-copy', 'uv2' in cmds.polyUVSet(plane, query=True, allUVSets=True))
cmds.polyEditUV(plane + '.map[*]', uvSetName='uv2', scaleU=.5, scaleV=.5, pivotU=0, pivotV=0)
texture_warp.uv_sets(operation='set_current', uv_set='uv2', nodes=[plane])
check('uv-current', cmds.polyUVSet(plane, query=True, currentUVSet=True) == ['uv2'])
cmds.polyUVSet(plane, currentUVSet=True, uvSet='map1')
image = str(TMP/'src.png').replace('\\', '/')
from maya.api import OpenMaya as om
img = om.MImage()
img.create(16, 16)
img.writeToFile(image, 'png')
shader = cmds.shadingNode('lambert', asShader=True)
tex = cmds.shadingNode('file', asTexture=True)
cmds.setAttr(tex + '.fileTextureName', image, type='string')
cmds.connectAttr(tex + '.outColor', shader + '.color')
sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
cmds.connectAttr(shader + '.outColor', sg + '.surfaceShader')
cmds.sets(plane, edit=True, forceElement=sg)
r = texture_warp.warp_textures(folder=str(TMP/'warp'), base_uv='map1', work_uv='uv2', x_resolution=32,
                               y_resolution=32, nodes=[plane])
check('warp-output', len(r.changed) == 1 and os.path.isfile(r.changed[0]))
rejects('warp-same-uv', lambda: texture_warp.warp_textures(base_uv='map1', work_uv='map1', nodes=[plane]))

shutil.rmtree(TMP, ignore_errors=True)
(ROOT/'reports/validation/batch024-modeling-layout.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
