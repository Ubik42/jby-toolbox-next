import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import rig_cleanup, face_frame, secondary_controls, hair_dynamics, adv_controls

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call):
    try:
        call()
    except ValueError:
        passed.append(name)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def close(a, b, tol=1e-4):
    return all(abs(x-y) < tol for x, y in zip(a, b))


# ---- geo group / leftovers / rebuild / audio
new()
cube = cmds.polyCube(name='body')[0]
cmds.createNode('transform', name='emptyGrp')
cam = cmds.camera()[0]
tool = rig_cleanup.create_geo_group()
check('geo-group-collects-meshes', cmds.listRelatives('geo', children=True) == ['body', 'emptyGrp'] and cmds.listRelatives(cam, parent=True) is None)
cmds.undo()
check('geo-group-undo', not cmds.objExists('geo') and cmds.listRelatives('body', parent=True) is None)

place = cmds.shadingNode('place3dTexture', asUtility=True)
cmds.parent(place, 'body')
cmds.imagePlane(name='refPlane')
cmds.createNode('reference', name='staleRN')
rig_cleanup.clean_scene_leftovers()
check('leftovers-cleaned', not cmds.ls(type='imagePlane') and not cmds.objExists('staleRN') and cmds.listRelatives(place, parent=True) is None)
cmds.undo()
check('leftovers-undo', cmds.ls(type='imagePlane') and cmds.objExists('staleRN'))

cmds.setAttr('body.tx', 3)
cmds.polySmooth('body')
shader = cmds.shadingNode('lambert', asShader=True)
engine = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='redSG')
cmds.connectAttr(shader + '.outColor', engine + '.surfaceShader')
cmds.sets('body.f[0:3]', edit=True, forceElement=engine)
shape = cmds.listRelatives('body', shapes=True)[0]
count = cmds.polyEvaluate('body', face=True)
rig_cleanup.rebuild_meshes(nodes=['body'])
new_shape = cmds.listRelatives('body', shapes=True, fullPath=True)
check('rebuild-keeps-geometry-and-name', len(new_shape) == 1 and new_shape[0].endswith('|' + shape) and cmds.polyEvaluate('body', face=True) == count)
check('rebuild-frozen-no-history', cmds.getAttr('body.tx') == 0 and not cmds.ls(cmds.listHistory('body'), type='polySmoothFace'))
check('rebuild-keeps-face-material', len(cmds.ls(cmds.sets(engine, q=True), flatten=True)) == 4)
cmds.undo()
check('rebuild-undo', cmds.getAttr('body.tx') == 3 and cmds.ls(cmds.listHistory('body'), type='polySmoothFace'))

cmds.createNode('audio', name='music')
rig_cleanup.delete_audio()
check('audio-deleted', not cmds.ls(type='audio'))
cmds.undo()
check('audio-undo', cmds.objExists('music'))
cmds.delete('music')
rejects('audio-empty-rejected', rig_cleanup.delete_audio)

# ---- names
new()
a = cmds.createNode('transform', name='grpA')
b = cmds.createNode('transform', name='grpB')
cmds.createNode('transform', name='item', parent=a)
cmds.createNode('transform', name='item', parent=b)
rig_cleanup.make_unique_names(scope='scene')
check('unique-names', len(cmds.ls('item')) == 1 and cmds.objExists('item1'))
cmds.undo()
check('unique-undo', len(cmds.ls('item')) == 2)
cube = cmds.polyCube(name='head')[0]
cmds.rename(cmds.listRelatives(cube, shapes=True)[0], 'wrongName')
rig_cleanup.rename_shapes(nodes=[cube])
check('shape-renamed', cmds.listRelatives(cube, shapes=True) == ['headShape'])
cmds.namespace(add='old')
cmds.rename(cube, 'old:head')
rig_cleanup.strip_namespaces(nodes=['old:head'])
check('namespace-stripped', cmds.objExists('|head'))
cmds.undo()
check('namespace-undo', cmds.objExists('old:head'))

# ---- mesh symmetry edits
new()
plane = cmds.polyPlane(name='face', width=2, height=2, subdivisionsX=4, subdivisionsY=1, constructionHistory=False)[0]
cmds.move(.0005, 0, 0, plane + '.vtx[2]', plane + '.vtx[7]', relative=True)
rig_cleanup.edit_center_vertices(mode='select', nodes=[plane])
check('center-select', len(cmds.ls(sl=True, flatten=True)) == 2)
rig_cleanup.edit_center_vertices(mode='snap', nodes=[plane])
check('center-snap', abs(cmds.pointPosition(plane + '.vtx[2]')[0]) < 1e-9)
cmds.undo()
check('center-undo', abs(cmds.pointPosition(plane + '.vtx[2]')[0] - .0005) < 1e-7)
cmds.move(0, .3, 0, plane + '.vtx[0]', relative=True)
rig_cleanup.mirror_mesh_shape(direction='negative_to_positive', tolerance=.001, nodes=[plane])
check('mirror-shape', abs(cmds.pointPosition(plane + '.vtx[4]')[1] - .3) < 1e-6)
cmds.undo()
rig_cleanup.delete_mesh_half(side='positive', nodes=[plane])
check('delete-half', cmds.polyEvaluate(plane, face=True) == 2)
rig_cleanup.mirror_combine_meshes(nodes=[plane])
check('mirror-combine', cmds.polyEvaluate('face', face=True) == 4 and cmds.polyEvaluate('face', vertex=True) == 10)
cmds.undo()
check('mirror-combine-undo', cmds.polyEvaluate(plane, face=True) == 2)
rejects('mirror-shape-component-error', lambda: rig_cleanup.mirror_mesh_shape(nodes=[plane + '.e[0]']))

# ---- face frame
new()
face_frame.create_face_frame(name='hero')
check('frame-created', cmds.objExists('hero_faceFrame.FrameHnum') and len(cmds.listRelatives('hero_faceFrame', shapes=True)) == 2)
rejects('frame-name-used', lambda: face_frame.create_face_frame(name='hero'))
out = face_frame.add_face_slider(kind='square', control='mouth', v_min=-1, v_max=.5, nodes=['hero_faceFrame'])
ctrl = out.changed[1]
check('slider-limits', cmds.transformLimits(ctrl, query=True, translationY=True) == [-1, .5] and cmds.getAttr(ctrl + '.rx', lock=True))
check('slider-label', cmds.objExists('hero_mouth_label') and cmds.getAttr('hero_faceFrame.FrameHnum') == 1)
eye = face_frame.add_face_slider(kind='eye', control='eyeL', nodes=['hero_faceFrame'])
check('eye-three-controls', len(eye.changed) == 4)
face_frame.add_face_slider(kind='horizontal', control='brow', label=False, nodes=['hero_faceFrame'])
cmds.undo()
check('slider-undo', not cmds.objExists('hero_brow') and cmds.getAttr('hero_faceFrame.FrameHnum') == 2)
face_frame.set_face_frame_display(mode='finish', nodes=['hero_faceFrame'])
check('finish-template', cmds.getAttr('hero_mouth_label.overrideDisplayType') == 1 and cmds.getAttr(ctrl + '.overrideColor') == 22)
face_frame.set_face_frame_display(mode='edit', nodes=['hero_faceFrame'])
check('edit-restores', not cmds.getAttr('hero_mouth_label.overrideEnabled'))
rejects('slider-needs-frame', lambda: face_frame.add_face_slider(nodes=[ctrl]))

# ---- secondary controls
new()
mesh = cmds.polyPlane(name='cheek', width=4, height=4, subdivisionsX=8, subdivisionsY=8, constructionHistory=False)[0]
loc = cmds.spaceLocator(name='spot')[0]
cmds.move(1, .5, 1, loc)
out = secondary_controls.create_secondary_controls(mirror='X', nodes=[mesh, loc])
check('secondary-two-controls', len(out.changed) == 2 and not cmds.getAttr('cheek.visibility'))
copy = out.details['copy']
skin = out.details['skin']
vertex = copy + '.vtx[60]'
cmds.skinPercent(skin, vertex, transformValue=[('cheek_sec_JNT_1', 1.)])
before = cmds.pointPosition(vertex)
cmds.setAttr(out.changed[0] + '.ty', 1)
after = cmds.pointPosition(vertex)
moved = sum((x-y)**2 for x, y in zip(after, before)) ** .5
check('secondary-control-deforms-copy', abs(moved - 1) < 1e-3)
cmds.setAttr(out.changed[0] + '.ty', 0)
cmds.move(0, 2, 0, 'cheek.vtx[60]', relative=True)
check('secondary-copy-follows-original', abs(cmds.pointPosition(vertex)[1] - before[1] - 2) < 1e-3)
for _ in range(5):
    cmds.undo()
check('secondary-undo', not cmds.objExists('cheek_SEC_system') and cmds.getAttr('cheek.visibility'))
rejects('secondary-needs-locator', lambda: secondary_controls.create_secondary_controls(nodes=[mesh]))

# ---- hair dynamics
new()
cmds.select(clear=True)
joints = [cmds.joint(position=(0, i, 0), name=f'tail{i}') for i in range(4)]
out = hair_dynamics.add_joint_curve_shapes(nodes=['tail0'])
check('curve-shapes', len(out.changed) == 3 and cmds.objExists('tail0_grp') and cmds.listRelatives('tail1', shapes=True))
check('curve-shapes-pose', close(cmds.xform('tail2', q=True, ws=True, t=True), (0, 2, 0)))
cmds.undo()
check('curve-shapes-undo', not cmds.objExists('tail0_grp') and not cmds.listRelatives('tail1', shapes=True))
rejects('hair-needs-joint', lambda: hair_dynamics.create_hair_chain(nodes=[cmds.createNode('transform')]))
out = hair_dynamics.create_hair_chain(tip_pin=True, nodes=['tail0'])
control = out.changed[0]
hair = cmds.ls(type='hairSystem')[0]
check('hair-chain-network', cmds.listConnections(hair + '.stiffness', plugs=True)[0].endswith('.stiffness') and cmds.ls(type='ikHandle') and cmds.ls(type='hairConstraint'))
cmds.playbackOptions(minTime=1, maxTime=4)
for frame in range(1, 5):
    cmds.currentTime(frame)
check('hair-chain-solves', close(cmds.xform('tail0', q=True, ws=True, t=True), (0, 0, 0)))
collider = hair_dynamics.create_hair_collider(nodes=[control]).changed[0]
check('hair-collider', cmds.getAttr(cmds.listRelatives(collider, shapes=True, fullPath=True)[0] + '.constraintMethod') == 6)
air = hair_dynamics.create_air_field().changed[0]
hair_dynamics.connect_hair_dynamics(nodes=[control, air])
check('hair-field-connected', air.rsplit('|', 1)[-1] in (cmds.listConnections(hair, type='airField') or []))
cmds.currentTime(1)
hair_dynamics.bake_hair_chains(nodes=[control])
check('hair-baked', cmds.keyframe('tail1.rx', query=True, keyframeCount=True) == 4)
hair_dynamics.remove_hair_chains(nodes=[control])
check('hair-removed', not cmds.ls(type='hairSystem') and cmds.listRelatives('tail0', parent=True) is None and cmds.getAttr('tail3.visibility'))
cmds.undo()
check('hair-remove-undo', cmds.ls(type='hairSystem') and cmds.objExists(control))

# ---- curve proxy
new()
sphere = cmds.sphere(name='lipCtrl', radius=.5, constructionHistory=False)[0]
grp = cmds.group(sphere, name='lipGrp')
cmds.move(2, 3, 0, grp)
cmds.setAttr(sphere + '.tx', .4)
adv_controls.toggle_curve_proxy(nodes=[sphere])
check('proxy-created', cmds.objExists('lipCtrl.tgNew') and cmds.objExists('lipCtrlOld') and not cmds.getAttr('lipCtrlOld.visibility'))
cmds.setAttr('lipCtrl.tx', 1)
check('proxy-drives-original', cmds.getAttr('lipCtrlOld.tx') == 1)
box = cmds.exactWorldBoundingBox('lipCtrl')
check('proxy-centered', close([(box[0]+box[3])/2-1, (box[1]+box[4])/2], (2, 3), 1e-3))
adv_controls.toggle_curve_proxy(nodes=['lipCtrl'])
check('proxy-restored', not cmds.objExists('lipCtrl.tgNew') and cmds.getAttr('lipCtrl.visibility'))
for _ in range(3):
    cmds.undo()
check('proxy-undo', cmds.getAttr('lipCtrl.tx') == .4 and not cmds.objExists('lipCtrlOld'))
rejects('proxy-needs-surface', lambda: adv_controls.toggle_curve_proxy(nodes=[cmds.createNode('transform')]))

# ---- IK control orient
new()
cmds.select(clear=True)
arm = [cmds.joint(position=p, name=n) for p, n in (((0, 0, 0), 'shoulder'), ((2, 0, -.2), 'elbow'), ((4, 0, 0), 'wrist'))]
cmds.joint('shoulder', edit=True, orientJoint='xyz', secondaryAxisOrient='yup', children=True, zeroScaleOrient=True)
handle = cmds.ikHandle(startJoint='shoulder', endEffector='wrist', name='armIk')[0]
ctrl_grp = cmds.group(empty=True, name='armCtrlOffset')
cmds.move(4, 0, 0, ctrl_grp)
ctrl = cmds.circle(name='armCtrl', normal=(1, 0, 0), constructionHistory=False)[0]
cmds.parent(ctrl, ctrl_grp, relative=True)
cmds.parent(handle, ctrl)
cmds.orientConstraint(ctrl, 'wrist', maintainOffset=True)
before = cmds.xform('wrist', q=True, ws=True, ro=True)
adv_controls.orient_ik_control(nodes=[ctrl])
check('ik-orient-group', cmds.listRelatives('armCtrl', parent=True) == ['armCtrlrotOffsetGrp'] and cmds.listRelatives('armIk', parent=True) == ['armCtrl'])
check('ik-orient-pose-kept', close(cmds.xform('wrist', q=True, ws=True, ro=True), before, 1e-3) and close(cmds.xform('armCtrl', q=True, ws=True, t=True), (4, 0, 0)))
check('ik-orient-axis', close(cmds.xform('armCtrl', q=True, ws=True, ro=True), cmds.xform('wrist', q=True, ws=True, ro=True), 1e-3))
cmds.undo()
check('ik-orient-undo', not cmds.objExists('armCtrlrotOffsetGrp') and cmds.ls(type='orientConstraint'))
rejects('ik-orient-needs-handle', lambda: adv_controls.orient_ik_control(nodes=[ctrl_grp]))

(ROOT/'reports/validation/batch018-rig-utilities.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
