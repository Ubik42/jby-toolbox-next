import json
import math
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import face_rig, face_parts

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


def pos(node):
    return cmds.xform(node, query=True, worldSpace=True, translation=True)


def ring(mesh, nth):
    """Edges of the nth vertex ring from the +Z pole of a polySphere built along Z."""
    count = cmds.polyEvaluate(mesh, vertex=True)
    zs = sorted({round(cmds.pointPosition(f'{mesh}.vtx[{i}]', world=True)[2], 4) for i in range(count)}, reverse=True)
    target = zs[nth]
    edges = []
    for e in cmds.ls(mesh + '.e[*]', flatten=True):
        verts = cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True)
        if all(abs(cmds.pointPosition(v, world=True)[2] - target) < 1e-3 for v in verts):
            edges.append(e)
    return edges


def locator(name, p):
    node = cmds.spaceLocator(name=name)[0]
    cmds.move(*p, node)
    return node


cmds.file(new=True, force=True)
cmds.undoInfo(state=True, infinity=True)
head = cmds.polySphere(name='head', radius=10, subdivisionsX=24, subdivisionsY=24, axis=(0, 0, 1), constructionHistory=False)[0]
jaw = face_rig.create_jaw_rig(nodes=[locator('jawPivot', (0, 1, 2)), locator('chin', (0, -4, 9))])

# ------------------------------------------------------------------ lips
mouth = ring(head, 2)
cmds.select(mouth)
lips = face_parts.create_lip_rig(jaw='Jaw_JNT', upper_jaw='JawUp_JNT')
check('lips-joints-created', len(lips.joints) == 13 + 11 and cmds.objExists('Lip_Shapes.MdUp'))
cmds.undo()
check('lips-undo', not cmds.objExists('Lip_Rig'))
cmds.redo()
width = lips.details['width']; height = lips.details['shape_height']
right = pos('LipUp01_JNT'); left = pos('LipUp13_JNT'); top = pos('LipUp07_JNT'); bottom = pos('LipDn07_JNT')
check('lips-rest-on-edge-loop', right[0] < -2 and left[0] > 2 and top[1] > 2 and bottom[1] < -2
      and abs(math.hypot(top[0], top[1]) - width / 2) < 1e-2)
check('lips-controls-placed-after-redo', math.dist(pos('Lip_L_Corner_CTRL'), left) < 1e-3
      and math.dist(pos('Lip_Up3_CTRL'), top) < .5)
cmds.setAttr('Lip_ShapeLf_CTRL.translateY', 10)
check('lips-shape-weight-from-panel', abs(cmds.getAttr('Lip_Shapes.LfUp') - 1) < 1e-6 and cmds.getAttr('Lip_Shapes.RtUp') == 0)
check('lips-shape-moves-corner', pos('LipUp13_JNT')[1] - left[1] > .9 * height and abs(pos('LipUp01_JNT')[1] - right[1]) < 1e-4)
cmds.setAttr('Lip_ShapeLf_CTRL.translateY', -10)
check('lips-negative-driver', abs(cmds.getAttr('Lip_Shapes.LfDn') - 1) < 1e-6 and cmds.getAttr('Lip_Shapes.LfUp') == 0)
cmds.setAttr('Lip_ShapeLf_CTRL.translateY', 10); cmds.setAttr('Lip_Shape_CTRL.driveRange', 20)
check('lips-drive-range-attribute', abs(cmds.getAttr('Lip_Shapes.LfUp') - .5) < 1e-6)
cmds.setAttr('Lip_Shape_CTRL.driveRange', 10); cmds.setAttr('Lip_ShapeLf_CTRL.translateY', 0)
cmds.setAttr('Lip_ShapeUp_CTRL.translateY', 10)
check('lips-product-shapes', abs(cmds.getAttr('Lip_Shapes.UpRt') - 1) < 1e-6 and abs(cmds.getAttr('Lip_Shapes.UpLf') - 1) < 1e-6)
cmds.setAttr('Lip_ShapeUp_CTRL.translateX', -10)
check('lips-product-fade', cmds.getAttr('Lip_Shapes.UpRt') < 1e-6 and abs(cmds.getAttr('Lip_Shapes.UpLf') - 1) < 1e-6)
cmds.setAttr('Lip_ShapeUp_CTRL.translate', 0, 0, 0)
cmds.setAttr('Lip_Shape_CTRL.translateZ', 10)
check('lips-summed-drivers', abs(cmds.getAttr('Lip_Shapes.LfIn') - 1) < 1e-6 and abs(cmds.getAttr('Lip_Shapes.RtUpU') - 1) < 1e-6)
cmds.setAttr('Lip_Shape_CTRL.translateZ', 0)
check('lips-rest-restored', math.dist(pos('LipUp07_JNT'), top) < 1e-4)
near = pos('LipUp11_JNT')
cmds.setAttr('Lip_L_Corner_CTRL.translateX', 1)
check('lips-corner-control-falloff', pos('LipUp13_JNT')[0] - left[0] > .9 and .05 < pos('LipUp11_JNT')[0] - near[0] < .9)
cmds.setAttr('Lip_L_Corner_CTRL.translateX', 0)
cmds.setAttr('Lip_R_Corner_CTRL.zip', 10)
check('lips-zip-closes', math.dist(pos('LipUp07_JNT'), pos('LipDn07_JNT')) < 1e-3 < math.dist(top, bottom))
cmds.setAttr('Lip_R_Corner_CTRL.zip', 0)
cmds.setAttr('Jaw_CTRL.translateY', -3)
check('lips-follow-jaw', bottom[1] - pos('LipDn07_JNT')[1] > .5 and abs(pos('LipUp07_JNT')[1] - top[1]) < 1e-3)
cmds.setAttr('Jaw_CTRL.translateY', 0)
rejects('lips-rejects-upper-only', face_parts.create_lip_rig, upper=mouth[:4], prefix='LipB')
upper = [e for e in mouth if all(cmds.pointPosition(v, world=True)[1] > -1e-4 for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True))]
lower = [e for e in mouth if e not in upper]
split = face_parts.create_lip_rig(upper=upper, lower=lower, joint_count=5, prefix='LipB')
check('lips-from-component-fields', len(split.joints) == 8 and abs(pos('LipBUp03_JNT')[1] - top[1]) < 1e-2)

# ------------------------------------------------------------------ eyelids
socket = cmds.polySphere(name='socket', radius=1.5, subdivisionsX=24, subdivisionsY=24, axis=(0, 0, 1), constructionHistory=False)[0]
cmds.move(3, 4, 7, socket)
eye = cmds.polySphere(name='eyeL', radius=1.4, constructionHistory=False)[0]
cmds.move(3, 4, 7, eye)
eye_joint = cmds.createNode('joint', name='eyeL_JNT'); cmds.move(3, 4, 7, eye_joint)
cmds.select(ring(socket, 3))
lids = face_parts.create_eyelid_rig(eye=eye, eye_joint=eye_joint)
check('eyelid-joints-created', len(lids.joints) == 14 and cmds.objExists('Eyelid_L_CTRL.blink') and cmds.objExists('Eyelid_L_Up_CRV'))
cmds.undo()
check('eyelid-undo', not cmds.objExists('Eyelid_L_Rig'))
cmds.redo()
up0, dn0 = pos('Eyelid_L_Up04_JNT'), pos('Eyelid_L_Dn04_JNT')
cmds.setAttr('Eyelid_L_CTRL.blink', 1)
meet = pos('Eyelid_L_Up04_JNT')
check('eyelid-blink-closes', math.dist(meet, pos('Eyelid_L_Dn04_JNT')) < 1e-3 and meet[1] < 4)
cmds.setAttr('Eyelid_L_CTRL.blinkHeight', .5)
check('eyelid-blink-height', abs(pos('Eyelid_L_Up04_JNT')[1] - 4) < 1e-2)
cmds.setAttr('Eyelid_L_CTRL.blink', 0); cmds.setAttr('Eyelid_L_CTRL.blinkHeight', .7)
cmds.setAttr('Eyelid_L_UpMd_CTRL.translateY', .3)
check('eyelid-control-opens', pos('Eyelid_L_Up04_JNT')[1] > up0[1] + .1)
cmds.setAttr('Eyelid_L_UpMd_CTRL.translateY', -5)
check('eyelid-collision', pos('Eyelid_L_Up04_JNT')[1] >= pos('Eyelid_L_Dn04_JNT')[1] - 1e-3)
cmds.setAttr('Eyelid_L_UpMd_CTRL.translateY', 0)
cmds.setAttr(eye_joint + '.rotateX', 20)
check('eyelid-eye-follow', pos('Eyelid_L_Up04_JNT')[1] < up0[1] - .05 and pos('Eyelid_L_Dn04_JNT')[1] < dn0[1] - .05)
cmds.setAttr(eye_joint + '.rotateX', 0)
rejects('eyelid-rejects-missing-eye', face_parts.create_eyelid_rig, nodes=ring(socket, 3), prefix='LidB')

# ------------------------------------------------------------------ cheeks
vertex = min(cmds.ls(head + '.vtx[*]', flatten=True), key=lambda v: math.dist(cmds.pointPosition(v, world=True), (6, -2, 8)))
cheeks = face_parts.create_cheek_rig(jaw='Jaw_JNT', upper_jaw='JawUp_JNT', lip_rig='Lip', nodes=[vertex])
check('cheek-mirrored-pair', [c.rsplit('|', 1)[-1] for c in cheeks.controls] == ['Cheek_L1_CTRL', 'Cheek_R1_CTRL'])
cmds.undo()
check('cheek-undo', not cmds.objExists('Cheek_Rig'))
cmds.redo()
c0 = pos('Cheek_L1_JNT'); r0 = pos('Cheek_R1_JNT')
check('cheek-rest-on-guide', math.dist(c0, cmds.pointPosition(vertex, world=True)) < 1e-4 and abs(r0[0] + c0[0]) < 1e-4)
cmds.setAttr('Cheek_L1_CTRL.puff', 10)
check('cheek-puff-pushes-out', pos('Cheek_L1_JNT')[0] > c0[0] + .1)
cmds.setAttr('Cheek_L1_CTRL.puff', 0)
cmds.setAttr('Lip_L_Corner_CTRL.translateY', 1)
check('cheek-follows-lip-corner', pos('Cheek_L1_JNT')[1] - c0[1] > .4 and abs(pos('Cheek_R1_JNT')[1] - r0[1]) < 1e-4)
cmds.setAttr('Lip_L_Corner_CTRL.translateY', 0)
rejects('cheek-rejects-unknown-lip-rig', face_parts.create_cheek_rig, lip_rig='NoLip', prefix='CheekB', nodes=[vertex])

# ------------------------------------------------------------------ tongue
guides = [locator(f'tongue{i}', p) for i, p in enumerate(((0, -1, 3), (0, -1, 5), (0, -.5, 7)))]
tongue = face_parts.create_tongue_rig(count=5, jaw='Jaw_JNT', nodes=guides)
check('tongue-chain', len(tongue.joints) == 5 and math.dist(pos(tongue.joints[0]), (0, -1, 3)) < 1e-4
      and math.dist(pos(tongue.joints[-1]), (0, -.5, 7)) < 1e-4)
cmds.undo()
check('tongue-undo', not cmds.objExists('Tongue_Rig'))
cmds.redo()
tip = pos('Tongue05_JNT')
cmds.setAttr('Tongue02_CTRL.rotateZ', 30)
check('tongue-fk-bends', math.dist(pos('Tongue05_JNT'), tip) > .5 and math.dist(pos('Tongue01_JNT'), (0, -1, 3)) < 1e-4)
cmds.setAttr('Tongue02_CTRL.rotateZ', 0)
cmds.setAttr('Jaw_CTRL.translateY', -3)
check('tongue-follows-jaw', pos('Tongue05_JNT')[1] < tip[1] - .5)
cmds.setAttr('Jaw_CTRL.translateY', 0)
rejects('tongue-rejects-one-locator', face_parts.create_tongue_rig, prefix='TongueB', nodes=guides[:1])

# ------------------------------------------------------------------ teeth
pair = [locator('teethUp', (0, .5, 8)), locator('teethDn', (0, -.5, 8))]
teeth = face_parts.create_teeth_rig(upper_jaw='JawUp_JNT', jaw='Jaw_JNT', nodes=pair)
check('teeth-created', [j.rsplit('|', 1)[-1] for j in teeth.joints] == ['Teeth_Up_JNT', 'Teeth_Dn_JNT'])
cmds.undo()
check('teeth-undo', not cmds.objExists('Teeth_Rig'))
cmds.redo()
cmds.setAttr('Jaw_CTRL.translateY', -3)
check('teeth-follow-jaws', pos('Teeth_Dn_JNT')[1] < -1 and abs(pos('Teeth_Up_JNT')[1] - .5) < 1e-4)
cmds.setAttr('Jaw_CTRL.translateY', 0)
cmds.setAttr('Teeth_Up_CTRL.translateY', .2)
check('teeth-control-drives-joint', abs(pos('Teeth_Up_JNT')[1] - .7) < 1e-4)
front = [v for v in cmds.ls(head + '.vtx[*]', flatten=True) if cmds.pointPosition(v, world=True)[2] > 9.9]
comp = face_parts.create_teeth_rig(upper=front, prefix='TeethB')
check('teeth-from-components', len(comp.joints) == 1 and pos(comp.joints[0])[2] > 9.9)
rejects('teeth-rejects-one-node', face_parts.create_teeth_rig, prefix='TeethC', nodes=pair[:1])

(ROOT/'reports/validation/batch037-face-rig-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
