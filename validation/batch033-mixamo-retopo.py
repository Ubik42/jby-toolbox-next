import json
import math
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import mixamo_rig, md_retopo, face_rig

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(label, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        check(label, True)
    else:
        raise AssertionError(label)


def new_scene():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def pos(node):
    return cmds.xform(node, query=True, worldSpace=True, translation=True)


# ------------------------------------------------------------------ Mixamo skeleton
def joint(name, parent, p):
    cmds.select(clear=True)
    j = cmds.joint(name='mixamorig:' + name, position=p)
    if parent:
        j = cmds.parent(j, 'mixamorig:' + parent)[0]
    return j


def mixamo_skeleton():
    new_scene()
    cmds.namespace(add='mixamorig')
    joint('Hips', None, (0, 100, 0))
    for name, parent, p in (('Spine', 'Hips', (0, 110, 0)), ('Spine1', 'Spine', (0, 120, 0)),
                            ('Spine2', 'Spine1', (0, 130, 0)), ('Neck', 'Spine2', (0, 145, 0)),
                            ('Head', 'Neck', (0, 155, 0)), ('HeadTop_End', 'Head', (0, 175, 0))):
        joint(name, parent, p)
    for side, sx in (('Left', 1), ('Right', -1)):
        for name, parent, p in (('Shoulder', 'Spine2', (5, 140, 0)), ('Arm', 'Shoulder', (15, 140, 0)),
                                ('ForeArm', 'Arm', (40, 140, -3)), ('Hand', 'ForeArm', (65, 140, 0)),
                                ('HandIndex1', 'Hand', (72, 140, 0)), ('HandIndex2', 'HandIndex1', (75, 140, 0)),
                                ('HandIndex3', 'HandIndex2', (78, 140, 0)),
                                ('UpLeg', 'Hips', (10, 95, 0)), ('Leg', 'UpLeg', (10, 52, 3)),
                                ('Foot', 'Leg', (10, 8, 0)), ('ToeBase', 'Foot', (10, 1, 12)),
                                ('Toe_End', 'ToeBase', (10, 1, 20))):
            joint(side + name, (side + parent) if parent not in ('Spine2', 'Hips') else parent, (p[0] * sx, p[1], p[2]))


mixamo_skeleton()
J = lambda n: 'mixamorig:' + n
rest_hand = pos(J('LeftHand'))
rest_foot = pos(J('LeftFoot'))
cmds.select(J('LeftForeArm'))
result = mixamo_rig.create_mixamo_rig(name='Mx')
check('mixamo-controls-created', len(result.controls) > 30 and cmds.objExists('Mx_Global_CTRL'))
check('mixamo-rest-pose-kept', math.dist(pos(J('LeftHand')), rest_hand) < 1e-3 and math.dist(pos(J('LeftFoot')), rest_foot) < 1e-3)
cmds.setAttr('Mx_LeftForeArm_FK_CTRL.rotateX', 40)
check('mixamo-fk-arm-drives-hand', math.dist(pos(J('LeftHand')), rest_hand) > 1)
cmds.setAttr('Mx_LeftForeArm_FK_CTRL.rotateX', 0)
cmds.setAttr('Mx_LeftArm_Settings_CTRL.ikfk', 1)
cmds.move(-10, -10, 5, 'Mx_LeftHand_IK_CTRL', relative=True, worldSpace=True)
check('mixamo-ik-arm-follows-control', math.dist(pos(J('LeftHand')), pos('Mx_LeftHand_IK_CTRL')) < 1e-2)
before = pos(J('LeftHand'))
mixamo_rig.match_ikfk(target='fk', nodes=['Mx_LeftHand_IK_CTRL'])
check('mixamo-match-to-fk-keeps-pose', cmds.getAttr('Mx_LeftArm_Settings_CTRL.ikfk') == 0 and math.dist(pos(J('LeftHand')), before) < .05)
cmds.undo()
check('mixamo-match-undo', cmds.getAttr('Mx_LeftArm_Settings_CTRL.ikfk') == 1)
cmds.setAttr('Mx_LeftArm_Settings_CTRL.ikfk', 0)
cmds.setAttr('Mx_LeftArm_FK_CTRL.rotateZ', -30)
before = pos(J('LeftHand'))
mixamo_rig.match_ikfk(nodes=['Mx_LeftArm_Settings_CTRL'])
check('mixamo-match-to-ik-keeps-pose', cmds.getAttr('Mx_LeftArm_Settings_CTRL.ikfk') == 1 and math.dist(pos(J('LeftHand')), before) < .05)
rejects('mixamo-match-rejects-plain-node', mixamo_rig.match_ikfk, nodes=[J('Hips')])
foot_y = pos(J('LeftFoot'))[1]
cmds.setAttr('Mx_LeftFoot_IK_CTRL.footRoll', 30)
check('mixamo-foot-roll-lifts-heel', pos(J('LeftFoot'))[1] > foot_y + 2 and abs(pos(J('LeftToeBase'))[1] - 1) < 1e-2)
cmds.setAttr('Mx_LeftFoot_IK_CTRL.footRoll', 0)
cmds.setAttr('Mx_Hips_CTRL.translateY', 5)
check('mixamo-hips-control-moves-hips', abs(pos(J('Hips'))[1] - 105) < 1e-3)
cmds.setAttr('Mx_Head_CTRL.rotateX', 20)
check('mixamo-head-control-rotates-head', abs(cmds.getAttr(J('Head') + '.rotateX')) > 1)
rejects('mixamo-rejects-second-rig', mixamo_rig.create_mixamo_rig, name='Mx2', nodes=[J('Hips')])
mixamo_skeleton()
mixamo_rig.create_mixamo_rig(name='Mx', nodes=[J('Hips')])
cmds.undo()
check('mixamo-undo-removes-rig', not cmds.objExists('Mx_Rig') and not cmds.attributeQuery('ubikMixamoRig', node=J('Hips'), exists=True))
cmds.select(clear=True)
plain = cmds.joint(name='plainJoint', position=(0, 0, 0))
rejects('mixamo-rejects-non-mixamo-joint', mixamo_rig.create_mixamo_rig, nodes=[plain])

# ------------------------------------------------------------------ MD retopo kit
new_scene()
pattern = cmds.polyPlane(name='pattern', width=4, height=4, subdivisionsX=4, subdivisionsY=4, axis=(0, 0, 1),
                         constructionHistory=False)[0]
borders = md_retopo.border_curves(angle=30, nodes=[pattern])
check('md-border-curves-split-at-corners', len(borders.changed) == 4 and not cmds.getAttr(pattern + '.visibility'))
check('md-border-curves-annotated', all(cmds.listRelatives(c, allDescendents=True, type='annotationShape') for c in borders.changed))
cmds.undo()
check('md-border-curves-undo', not cmds.ls('crv_GRP') and cmds.getAttr(pattern + '.visibility'))
rejects('md-border-curves-rejects-non-mesh', md_retopo.border_curves, nodes=[cmds.circle()[0]])
curves = md_retopo.border_curves(angle=30, nodes=[pattern]).changed
md_retopo.edit_curves(mode='rebuild', spans=6, nodes=curves[:1])
check('md-rebuild-curve-spans', md_retopo._spans(curves[0]) == 6)
cmds.undo()
check('md-rebuild-curve-undo', md_retopo._spans(curves[0]) == 4)
split = md_retopo.edit_curves(mode='split', index=1, nodes=curves[:1]).changed
check('md-split-curve-two-pieces', len(split) == 2 and sorted(md_retopo._spans(c) for c in split) == [1, 3])
cmds.undo()
rejects('md-split-rejects-bad-index', md_retopo.edit_curves, mode='split', index=9, nodes=curves[:1])
merged = md_retopo.edit_curves(mode='merge', nodes=curves[:2]).changed
check('md-merge-curves', len(merged) == 1 and md_retopo._spans(merged[0]) == 8)
cmds.undo()
surface = md_retopo.patch_surfaces(spans_u=4, spans_v=4, nodes=curves).changed[0]
check('md-patch-four-curves', cmds.nodeType(cmds.listRelatives(surface, shapes=True, fullPath=True)[0]) == 'nurbsSurface')
cmds.undo()
check('md-patch-undo', not cmds.listRelatives('nurbs_GRP', children=True))
rejects('md-patch-rejects-two-curves', md_retopo.patch_surfaces, nodes=curves[:2])
tri = [cmds.curve(degree=1, point=[(0, 0, 0), (2, 0, 0)]), cmds.curve(degree=1, point=[(0, 0, 0), (1, 2, 0)]),
       cmds.curve(degree=1, point=[(2, 0, 0), (1, 2, 0)])]
tri_surface = md_retopo.patch_surfaces(nodes=tri).changed[0]
check('md-patch-three-curves', cmds.objExists(tri_surface))
surface = md_retopo.patch_surfaces(spans_u=4, spans_v=4, nodes=curves).changed[0]
halves = md_retopo.edit_surfaces(mode='split_u', index=1, nodes=[surface]).changed
check('md-split-surface', len(halves) == 2)
cmds.undo()
rejects('md-split-surface-rejects-index', md_retopo.edit_surfaces, mode='split_v', index=0, nodes=[surface])
md_retopo.edit_surfaces(mode='reverse', nodes=[surface])
check('md-reverse-surface', cmds.objExists(surface))
poly = md_retopo.surfaces_to_mesh(nodes=[surface, tri_surface])
check('md-surfaces-to-mesh', cmds.polyEvaluate(poly.changed[0], face=True) >= 16)
cmds.undo()
check('md-surfaces-to-mesh-undo', cmds.getAttr(surface + '.visibility'))
rejects('md-surfaces-to-mesh-rejects-curve', md_retopo.surfaces_to_mesh, nodes=[curves[0]])

new_scene()
flat = cmds.polyPlane(name='flat', width=4, height=4, subdivisionsX=8, subdivisionsY=8, axis=(0, 0, 1), constructionHistory=False)[0]
shaped = cmds.duplicate(flat, name='shaped')[0]
cmds.move(10, 0, 0, shaped, relative=True)
for v in cmds.ls(shaped + '.vtx[*]', flatten=True):
    p = cmds.xform(v, query=True, objectSpace=True, translation=True)
    cmds.xform(v, objectSpace=True, translation=(p[0], p[1], math.sin(p[0]) * .5 + 1))
retopo = cmds.polyPlane(name='retopo', width=3, height=3, subdivisionsX=3, subdivisionsY=5, axis=(0, 0, 1), constructionHistory=False)[0]
wrapped = md_retopo.wrap_retopo(nodes=[shaped, flat, retopo]).changed[0]
zs = [cmds.pointPosition(v, world=True)[2] for v in cmds.ls(wrapped + '.vtx[*]', flatten=True)]
xs = [cmds.pointPosition(v, world=True)[0] for v in cmds.ls(wrapped + '.vtx[*]', flatten=True)]
check('md-wrap-follows-3d-garment', min(zs) > .4 and min(xs) > 7 and cmds.polyEvaluate(wrapped, face=True) == 15)
cmds.undo()
check('md-wrap-undo', not cmds.objExists('new_wrapped_mesh') and cmds.getAttr(retopo + '.visibility'))
rejects('md-wrap-rejects-topology-mismatch', md_retopo.wrap_retopo, nodes=[retopo, flat, shaped])

new_scene()
a = cmds.polyCreateFacet(point=[(-1, 0, 0), (0, 0, 0), (-.05, 1, 0), (-1, 1, 0)], constructionHistory=False)[0]
b = cmds.polyCreateFacet(point=[(0, 0, 0), (1, 0, 0), (1, 1, 0), (.05, 1, 0)], constructionHistory=False)[0]
c = cmds.polyCreateFacet(point=[(-1, 1, 0), (-.05, 1, 0), (-.05, 2, 0), (-1, 2, 0)], constructionHistory=False)[0]
d = cmds.polyCreateFacet(point=[(.05, 1, 0), (1, 1, 0), (1, 2, 0), (.05, 2, 0)], constructionHistory=False)[0]
mesh = cmds.polyUnite(a, b, c, d, constructionHistory=False, name='slit')[0]
cmds.polyMergeVertex(mesh, distance=.01, constructionHistory=False)
def edge_between(p, q):
    for e in cmds.ls(mesh + '.e[*]', flatten=True):
        vs = cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True)
        pts = sorted(tuple(round(x, 3) for x in cmds.pointPosition(v, world=True)) for v in vs)
        if pts == sorted([p, q]):
            return e
start = [edge_between((0, 0, 0), (-.05, 1, 0)), edge_between((0, 0, 0), (.05, 1, 0))]
count = cmds.polyEvaluate(mesh, vertex=True)
zip_result = md_retopo.zipper_edges(loop=True, nodes=start)
check('md-zipper-sews-slit', cmds.polyEvaluate(mesh, vertex=True) == count - 2 and zip_result.details[0][1] == 2)
cmds.undo()
check('md-zipper-undo', cmds.polyEvaluate(mesh, vertex=True) == count)
rejects('md-zipper-rejects-one-edge', md_retopo.zipper_edges, nodes=start[:1])

new_scene()
grid = cmds.polyPlane(name='grid', width=4, height=4, subdivisionsX=4, subdivisionsY=4, constructionHistory=False)[0]
cmds.move(0, 1, 0, grid + '.vtx[12]', relative=True)
corner = cmds.pointPosition(grid + '.vtx[0]', world=True)
md_retopo.relax_interior(iterations=3, nodes=[grid])
check('md-relax-moves-interior', cmds.pointPosition(grid + '.vtx[12]', world=True)[1] < .9 and cmds.pointPosition(grid + '.vtx[0]', world=True) == corner)
cmds.undo()
check('md-relax-undo', abs(cmds.pointPosition(grid + '.vtx[12]', world=True)[1] - 1) < 1e-6)
rejects('md-relax-rejects-bad-iterations', md_retopo.relax_interior, iterations=0, nodes=[grid])

# ------------------------------------------------------------------ face rig
new_scene()
pivot = cmds.spaceLocator(name='jawPivot')[0]; cmds.move(0, 10, 0, pivot)
chin = cmds.spaceLocator(name='chin')[0]; cmds.move(0, 7, 4, chin)
jaw = face_rig.create_jaw_rig(nodes=[pivot, chin])
cmds.setAttr('Jaw_CTRL.translateY', -1)
check('face-jaw-opens', cmds.getAttr('Jaw_Parent.rotateX') > 5 and abs(cmds.getAttr('JawUp_Parent.rotateX')) < 1e-6)
cmds.setAttr('Jaw_CTRL.translateY', 1)
check('face-jaw-upper-follows-closing', cmds.getAttr('JawUp_Parent.rotateX') < -5 and len(jaw.joints) == 2)
cmds.undo(); cmds.undo(); cmds.undo()
check('face-jaw-undo', not cmds.objExists('Jaw_Rig'))
rejects('face-jaw-rejects-one-node', face_rig.create_jaw_rig, nodes=[pivot])

head = cmds.polyCylinder(name='lips', radius=2, height=1, subdivisionsX=16, subdivisionsY=1, axis=(0, 0, 1), constructionHistory=False)[0]
loop = [e for e in cmds.ls(head + '.e[0:15]', flatten=True)]
strips = face_rig.create_curve_joints(joint_count=5, control_count=4, prefix='lip', nodes=loop)
check('face-curve-joints-split-loop', set(strips.details) == {'lipUp', 'lipDn'} and len(strips.joints) == 10)
top = 'lipUp03_JNT'
y0 = cmds.xform(top, query=True, worldSpace=True, translation=True)[1]
cmds.move(0, 1, 0, strips.controls[1], relative=True)
check('face-curve-joints-follow-controls', cmds.xform(top, query=True, worldSpace=True, translation=True)[1] > y0 + .1)
cmds.undo(); cmds.undo()
check('face-curve-joints-undo', not cmds.objExists('lip_FaceCurves'))
rejects('face-curve-joints-rejects-empty', face_rig.create_curve_joints, nodes=[pivot])

eyes = [cmds.polySphere(name=n, radius=.5, constructionHistory=False)[0] for n in ('eyeL', 'eyeR')]
cmds.move(1, 12, 2, eyes[0]); cmds.move(-1, 12, 2, eyes[1])
aim = face_rig.create_eye_aim(nodes=eyes)
cmds.move(3, 0, 0, 'Eye_Aim_CTRL', relative=True)
check('face-eye-aim-turns-eyes', cmds.getAttr('Eye_L_JNT.rotateY') > 5 and cmds.getAttr(eyes[0] + '.rotateY') > 5)
cmds.undo(); cmds.undo()
check('face-eye-aim-undo', not cmds.objExists('Eye_Rig') and cmds.getAttr(eyes[0] + '.rotateY') == 0)
cmds.setAttr(eyes[1] + '.rotateY', lock=True)
rejects('face-eye-aim-rejects-locked-eye', face_rig.create_eye_aim, nodes=eyes)

(ROOT/'reports/validation/batch033-mixamo-retopo.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
