import json
import math
import random
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import curve_extract, mesh_modeling, mesh_tools, place_brush

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, error, call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except error:
        check(name, True)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


# ------------------------------------------------------------------ KTools: BoolSet
new()
body = cmds.polyCube(width=4, height=2, depth=4, name='body', constructionHistory=False)[0]
cutter = cmds.polyCube(width=1, height=4, depth=1, name='cutter', constructionHistory=False)[0]
cmds.select(body, cutter)
mesh_modeling.bool_sets('save')
sets = mesh_modeling._bool_sets()
check('boolset-save-creates-two-sets', len(sets) == 2)
cmds.undo()
check('boolset-save-undo', not mesh_modeling._bool_sets())
cmds.redo()
cmds.select(body, cutter)
result = mesh_modeling.boolean('difference', soft_angle=30)
cutter_set = [s for s in mesh_modeling._bool_sets() if s.endswith('cutter')][0]
check('boolset-membership-survives-boolean', bool(cmds.sets(cutter_set, query=True)))
cmds.select(clear=True)
perimeter = mesh_modeling.bool_sets('perimeter').changed
check('boolset-perimeter-selects-edges', perimeter and all('.e[' in e for e in perimeter))
inner = mesh_modeling.bool_sets('inner_hard').changed
check('boolset-inner-hard-edges', all('.e[' in e for e in inner))
mesh_modeling.bool_sets('delete')
check('boolset-delete', not mesh_modeling._bool_sets())
rejects('boolset-convert-without-sets-rejected', ValueError, mesh_modeling.bool_sets, 'edges')

# ------------------------------------------------------------------ KTools: constraint, display, group, instance
mesh_modeling.edge_constraint('hard')
check('constraint-hard-continuous', cmds.polySelectConstraint(query=True, mode=True) == [2])
mesh_modeling.edge_constraint('flat', max_angle=5)
check('constraint-flat-continuous', cmds.polySelectConstraint(query=True, mode=True) == [2])
mesh_modeling.edge_constraint('off')
check('constraint-off', cmds.polySelectConstraint(query=True, mode=True) == [0])
rejects('constraint-bad-angle-rejected', ValueError, mesh_modeling.edge_constraint, 'flat', 200)

new()
cube = cmds.polyCube(name='cube', constructionHistory=False)[0]
shape = cmds.listRelatives(cube, shapes=True, fullPath=True)[0]
before = cmds.polyOptions(shape, query=True, softEdge=True)
mesh_modeling.edge_display('soft_hard', nodes=[cube])
check('edge-display-soft-hard', cmds.polyOptions(shape, query=True, softEdge=True) == [True])
cmds.undo()
check('edge-display-undo', cmds.polyOptions(shape, query=True, softEdge=True) == before)
mesh_modeling.edge_display('standard', nodes=[cube])
check('edge-display-standard', cmds.polyOptions(shape, query=True, allEdges=True) == [True])
rejects('edge-display-bad-mode-rejected', ValueError, mesh_modeling.edge_display, 'x', nodes=[cube])

other = cmds.polySphere(name='ball', constructionHistory=False)[0]
parent = cmds.group(empty=True, name='holder')
cmds.parent(cube, other, parent)
group = mesh_modeling.group_named('parts_grp', nodes=['cube', 'ball']).changed[0]
check('group-named-under-common-parent', group == '|holder|parts_grp'
      and len(cmds.listRelatives(group, children=True)) == 2)
cmds.undo()
check('group-named-undo', not cmds.objExists('parts_grp') and cmds.objExists('|holder|cube'))
rejects('group-named-bad-name-rejected', ValueError, mesh_modeling.group_named, '1 bad', nodes=['|holder|cube'])

new()
source = cmds.polyCube(name='orig', constructionHistory=False)[0]
copy = cmds.instance(source, name='inst')[0]
cmds.setAttr(copy + '.scaleX', -1)
result = mesh_modeling.instance_to_object(freeze=True, nodes=[copy])
copy_shape = cmds.listRelatives('inst', shapes=True, fullPath=True)
orig_shape = cmds.listRelatives('orig', shapes=True, fullPath=True)
check('instance-to-object-unique-shapes', len(cmds.listRelatives(copy_shape[0], allParents=True)) == 1
      and len(cmds.listRelatives(orig_shape[0], allParents=True)) == 1 and copy_shape[0] != orig_shape[0])
check('instance-to-object-freeze', cmds.getAttr('inst.scaleX') == 1)
cmds.undo()
check('instance-to-object-undo', len(cmds.listRelatives(cmds.listRelatives('orig', shapes=True, fullPath=True)[0],
                                                        allParents=True)) == 2)
result = mesh_modeling.instance_to_object(nodes=['orig', 'inst'])
check('instance-to-object-second-skipped', len(result.changed) == 1 and len(result.skipped) == 1)
rejects('instance-to-object-empty-rejected', ValueError, mesh_modeling.instance_to_object, nodes=[])

# ------------------------------------------------------------------ Place tool
from maya.api import OpenMaya as om
values = place_brush.placement((1, 0, 2), (1, 0, 0), random.Random(1), offset=0.5, align_normal=True)
up = om.MVector(0, 1, 0).rotateBy(om.MEulerRotation(*[math.radians(v) for v in values['rotation']]))
check('placement-offset-and-normal', values['position'] == (1, 0.5, 2) and (up - om.MVector(1, 0, 0)).length() < 1e-6)
values = place_brush.placement((0, 0, 0), (0, 1, 0), random.Random(1), source_rotation=(0, 30, 0),
                               rotate_min=90, rotate_max=90, scale_min=2, scale_max=2)
check('placement-yaw-scale-keep-source', abs(values['rotation'][1] - 120) < 1e-6 and values['scale'] == 2)
rejects('placement-zero-normal-rejected', ValueError, place_brush.placement, (0, 0, 0), (0, 0, 0),
        random.Random(), align_normal=True)

new()
ground = cmds.polyPlane(width=20, height=20, name='ground', constructionHistory=False)[0]
cmds.setAttr(ground + '.translateY', 1)
tree = cmds.polyCone(name='tree', constructionHistory=False)[0]
cmds.xform(tree, translation=(5, 5, 5))
settings = {'grounds': [cmds.ls(ground, uuid=True)[0]], 'sources': [cmds.ls(tree, uuid=True)[0]], 'count': 1,
            'rng': random.Random(0), 'group': None,
            'options': {'offset': 0.0, 'rotate_min': 0, 'rotate_max': 0, 'scale_min': 1, 'scale_max': 1,
                        'align_normal': True, 'keep_rotation': False}}
cmds.undoInfo(openChunk=True)
created = place_brush.place_rays([((2, 10, 3), (0, -1, 0)), ((50, 10, 0), (0, -1, 0))], settings)
cmds.undoInfo(closeChunk=True)
pivot = cmds.xform(created[0], query=True, worldSpace=True, rotatePivot=True)
check('place-rays-hit-only', len(created) == 1 and max(abs(a - b) for a, b in zip(pivot, (2, 1, 3))) < 1e-5)
cmds.undo()
check('place-rays-undo', not cmds.objExists('placeBrush_grp') and len(cmds.ls('tree*', type='transform')) == 1)
cmds.select(tree)
rejects('place-brush-batch-rejected', RuntimeError, place_brush.place_brush, ground='ground')
check('place-brush-no-context-in-batch', not cmds.draggerContext(place_brush.CONTEXT, exists=True))
rejects('place-brush-no-ground-rejected', ValueError, place_brush.place_brush, ground='')

# ------------------------------------------------------------------ arcEdgeLoop wire
new()
plane = cmds.polyPlane(width=10, height=2, subdivisionsX=10, subdivisionsY=2, name='strip',
                       constructionHistory=False)[0]
middle = [e for e in cmds.ls(plane + '.e[*]', flatten=True)
          if all(abs(cmds.pointPosition(v, world=True)[2]) < 1e-6
                 for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True))]
cmds.select(middle)
result = mesh_tools.arc_edge_wire(control_points=3, dropoff=0.5, arc=False)
curve, wire = result.details[0]['curve'], result.details[0]['wire']
check('arc-wire-created', cmds.nodeType(wire) == 'wire' and cmds.objExists(curve))
cmds.move(0, 2, 0, curve + '.cv[3]', relative=True)
heights = [cmds.pointPosition(f'{plane}.vtx[{i}]', world=True)[1] for i in range(cmds.polyEvaluate(plane, vertex=True))]
check('arc-wire-deforms-mesh', max(heights) > 0.5)
cmds.undo()
cmds.undo()
check('arc-wire-undo', not cmds.ls(type='wire') and not cmds.objExists(curve))
cmds.select(middle)
result = mesh_tools.arc_edge_wire(control_points=4, dropoff=0.5)
curve = result.details[0]['curve']
cmds.move(0, 1, 0, curve + '.cv[3]', relative=True)
mesh_tools.arc_edge_wire_finish(nodes=[curve])
heights = [cmds.pointPosition(f'{plane}.vtx[{i}]', world=True)[1] for i in range(cmds.polyEvaluate(plane, vertex=True))]
check('arc-wire-finish-bakes', not cmds.ls(type='wire') and not cmds.objExists(curve) and max(heights) > 0.2
      and not cmds.ls(type='nurbsCurve'))
cmds.undo()
check('arc-wire-finish-undo', len(cmds.ls(type='wire')) == 1)
cmds.select(clear=True)
rejects('arc-wire-no-edges-rejected', ValueError, mesh_tools.arc_edge_wire)
cmds.select(middle)
rejects('arc-wire-bad-count-rejected', ValueError, mesh_tools.arc_edge_wire, control_points=7)

# ------------------------------------------------------------------ curves from tubes: quad caps and torus
new()
box = cmds.polyCube(width=1, height=6, depth=1, subdivisionsX=2, subdivisionsY=6, subdivisionsZ=2,
                    name='box', constructionHistory=False)[0]
torus = cmds.polyTorus(radius=3, sectionRadius=0.5, subdivisionsAxis=12, subdivisionsHeight=8, name='ring',
                       constructionHistory=False)[0]
cmds.xform(torus, translation=(10, 0, 0))
half = cmds.polyCube(width=1, height=4, depth=1, subdivisionsX=2, subdivisionsY=4, subdivisionsZ=2,
                     name='halfbox', constructionHistory=False)[0]
cmds.xform(half, translation=(-10, 0, 0))
bottom = [f for f in cmds.ls(half + '.f[*]', flatten=True)
          if cmds.polyInfo(f, faceNormals=True)[0].split()[-2].startswith('-1')]
cmds.delete(bottom)
cmds.select(box, torus, half)
result = curve_extract.curves_from_tubes(threshold=0.001)
names = {c.rsplit('|', 1)[-1]: c for c in result.changed}
check('tubes-three-curves', len(result.changed) == 3 and not result.skipped)
cvs = cmds.getAttr(names['box_crv'] + '.cv[*]')
check('tubes-quad-caps-axis', len(cvs) == 7 and all(abs(p[0]) < 1e-4 and abs(p[2]) < 1e-4 for p in cvs)
      and abs(abs(cvs[0][1]) - 3) < 1e-4)
cvs = cmds.getAttr(names['ring_crv'] + '.cv[*]')
check('tubes-torus-circle', len(cvs) == 13 and all(abs(math.dist((p[0], p[2]), (10, 0)) - 3) < 0.2 for p in cvs)
      and math.dist(cvs[0], cvs[-1]) < 1e-4)
cvs = cmds.getAttr(names['halfbox_crv'] + '.cv[*]')
check('tubes-one-quad-cap-one-open', len(cvs) == 5)
cmds.undo()
check('tubes-undo', not cmds.ls('*_crv', type='transform'))
sphere = cmds.polyPlane(name='flat', constructionHistory=False)[0]
cmds.select(sphere)
rejects('tubes-plane-rejected', ValueError, curve_extract.curves_from_tubes)

# arc_edge_loop keeps working after the refactor
new()
plane = cmds.polyPlane(width=10, height=2, subdivisionsX=10, subdivisionsY=2, name='strip',
                       constructionHistory=False)[0]
middle = [e for e in cmds.ls(plane + '.e[*]', flatten=True)
          if all(abs(cmds.pointPosition(v, world=True)[2]) < 1e-6
                 for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True))]
cmds.move(0, 0, 1, middle[5], relative=True)
cmds.select(middle)
mesh_tools.arc_edge_loop()
check('arc-edge-loop-still-works', True)

(ROOT/'reports/validation/batch027-modeling-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
