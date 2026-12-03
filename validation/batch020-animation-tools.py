import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import procedural_animation as proc
from ubik_maya_tools.features import mirror_animation as mirror
from ubik_maya_tools.features import mesh_animation_bake as bake
from ubik_maya_tools.features import ghosting
from ubik_maya_tools.features import viewport_info as info

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call, error=ValueError):
    try:
        call()
    except error:
        check(name, True)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(minTime=1, maxTime=20)


def undo_tool():
    """撤销到最近一次工具操作（跳过 currentTime 等无名撤销项）。"""
    while not cmds.undoInfo(q=True, undoName=True).endswith(']'):
        cmds.undo()
    cmds.undo()


def close(a, b, tol=1e-4):
    return all(abs(x-y) < tol for x, y in zip(a, b))


# ---- time warp
new()
ball = cmds.createNode('transform', name='ball')
cmds.setKeyframe(ball+'.tx', time=1, value=0)
cmds.setKeyframe(ball+'.tx', time=11, value=10)
cmds.select(ball)
r = proc.time_warp(scope='selected', start=1, end=11)
warp = r.created[0]
check('warp-connected', cmds.listConnections('ball_translateX.input') == [warp])
cmds.keyframe(warp, time=(11, 11), edit=True, timeChange=21)   # 拉长到 21 帧
cmds.currentTime(21)
check('warp-stretches-time', abs(cmds.getAttr(ball+'.tx')-10) < 1e-4)
undo_tool()
check('warp-undo', not cmds.listConnections('ball_translateX.input'))
rejects('warp-empty-selection', lambda: proc.time_warp(nodes=[cmds.createNode('transform')]))

# ---- noise expression
new()
a, b = cmds.createNode('transform', name='boxA'), cmds.createNode('transform', name='boxB')
cmds.connectAttr(a+'.tx', b+'.tz')
r = proc.noise_expression(translate=True, axes='xz', minimum=1, maximum=2, nodes=[a, b])
check('noise-control-attrs', cmds.attributeQuery('trsAmplitude', node=a, exists=True))
check('noise-skips-connected', '|boxB.tz' in r.skipped and len(r.created) == 3)
values = set()
for t in (1, 7, 13):
    cmds.currentTime(t)
    values.add(round(cmds.getAttr(b+'.tx'), 4))
check('noise-animates', len(values) > 1)
undo_tool()
check('noise-undo', not cmds.ls(type='expression') and not cmds.attributeQuery('trsAmplitude', node=a, exists=True))
rejects('noise-no-channel', lambda: proc.noise_expression(translate=False, nodes=[a]))

# ---- delay expression
new()
driver = cmds.createNode('transform', name='drv')
f1 = cmds.createNode('transform', name='f1')
f2 = cmds.createNode('transform', name='f2')
cmds.setAttr(f2+'.tx', 5)
for t, v in ((1, 0), (21, 20)):
    cmds.setKeyframe(driver+'.ty', time=t, value=v, inTangentType='linear', outTangentType='linear')
r = proc.delay_expression(channel='translate', axes='y', nodes=[driver, f1, f2])
cmds.setAttr(driver+'.trsDelay', 2)
cmds.setAttr(driver+'.trsDelay_bias', 0)
cmds.currentTime(11)
check('delay-follower1', abs(cmds.getAttr('|f1TrsGrp.ty')-8) < 1e-3)
check('delay-follower2', abs(cmds.getAttr('|f2TrsGrp.ty')-6) < 1e-3)
check('delay-group-pivot', close(cmds.getAttr('|f2TrsGrp.rotatePivot')[0], (5, 0, 0)))
cmds.setAttr(driver+'.delayExpressionTrsOn', 0)
check('delay-switch-off', cmds.getAttr(r.created[2]+'.nodeState') == 1)
undo_tool()
check('delay-undo', cmds.objExists('|f1') and not cmds.objExists('f1TrsGrp'))
r = proc.delay_expression(channel='scale', axes='xyz', nodes=[driver, f1])
check('delay-scale-created', cmds.objExists('|f1SclGrp') and cmds.attributeQuery('sclDelay', node=driver, exists=True))
rejects('delay-needs-two', lambda: proc.delay_expression(nodes=[driver]))

# ---- tween
new()
node = cmds.createNode('transform', name='tw')
for t, v in ((1, 0), (11, 10)):
    cmds.setKeyframe(node+'.tx', time=t, value=v)
    cmds.setKeyframe(node+'.ry', time=t, value=v*2)
cmds.currentTime(5)
r = proc.tween_key(ratio=25, nodes=[node])
check('tween-value', abs(cmds.keyframe(node+'.tx', q=True, time=(5, 5), valueChange=True)[0]-2.5) < 1e-6)
check('tween-all-curves', len(r.changed) == 2)
undo_tool()
check('tween-undo', cmds.keyframe(node+'.tx', q=True, keyframeCount=True) == 2)
r = proc.tween_key(ratio=50, time=6, attributes=['ry'], nodes=[node])
check('tween-attributes-filter', len(r.changed) == 1 and cmds.keyframe(node+'.tx', q=True, keyframeCount=True) == 2)
rejects('tween-outside-keys', lambda: proc.tween_key(time=30, nodes=[node]))

# ---- camera shake
new()
cam = cmds.rename(cmds.camera()[0], 'shotCam')
curve_name = None
cmds.setKeyframe(cam+'.tx', time=1, value=0)
cmds.setKeyframe(cam+'.tx', time=20, value=10)
curve_name = cmds.listConnections(cam+'.tx')[0]
cmds.currentTime(1)
r = proc.camera_shake(camera=cam, magnitude=0)
con, mid = r.created[0], r.created[2]
check('shake-curve-transferred', cmds.listConnections(con+'.tx', source=True, destination=False) == [curve_name])
cmds.currentTime(20)
check('shake-camera-follows', abs(cmds.xform(r.changed[0], q=True, ws=True, translation=True)[0]-10) < 1e-4)
cmds.setAttr(con+'.magnitude', 20)
values = set()
for t in (3, 9, 15):
    cmds.currentTime(t)
    values.add(round(cmds.getAttr(mid+'.rx'), 5))
check('shake-noise', len(values) > 1)
undo_tool()
check('shake-undo', cmds.objExists('|shotCam') and not cmds.ls('*shakeCON*'))
cmds.setAttr('|shotCam.tz', lock=True)
rejects('shake-locked-camera', lambda: proc.camera_shake(camera='|shotCam'))

# ---- mirror pairing and copy
new()
l = cmds.circle(name='arm_l', normal=(1, 0, 0))[0]
rr = cmds.circle(name='arm_r', normal=(1, 0, 0))[0]
cmds.delete(l, rr, constructionHistory=True)
lonely = cmds.createNode('transform', name='hand_l')
r = mirror.pair_mirror_objects(mode='name', search='_l', replace='_r', nodes=[l, lonely])
check('pair-created', cmds.isConnected('|arm_l.'+mirror.ATTR, '|arm_r.'+mirror.ATTR) and '|hand_l' in r.skipped)
mirror.select_mirror_objects(role='inputs')
check('pair-select-inputs', cmds.ls(selection=True) == ['arm_r'])
cmds.setAttr(l+'.tx', 3); cmds.setAttr(l+'.ry', 30)
mirror.mirror_copy(mode='pose', flip=['tx'], nodes=[l])
check('copy-pose-flip', cmds.getAttr('|arm_r.tx') == -3 and abs(cmds.getAttr('|arm_r.ry')-30) < 1e-6)
undo_tool()
check('copy-pose-undo', cmds.getAttr('|arm_r.tx') == 0)
cmds.setKeyframe(l+'.tx', time=1, value=1)
cmds.setKeyframe(l+'.tx', time=10, value=4)
mirror.mirror_copy(mode='curves', translate=True, rotate=False, flip=['tx'], nodes=[l])
check('copy-curves-flip', cmds.keyframe('|arm_r.tx', q=True, valueChange=True) == [-1., -4.])
rejects('copy-both-sides', lambda: mirror.mirror_copy(nodes=[l, rr]))
cv = cmds.xform('|arm_r.cv[0]', q=True, os=True, t=True)
mirror.mirror_controller_shape(color=13, nodes=[l])
shape = cmds.listRelatives('|arm_l', shapes=True, fullPath=True)
check('mirror-shape-negated', close(cmds.xform('|arm_l.cv[0]', q=True, os=True, t=True), [-c for c in cv]))
check('mirror-shape-name-color', shape == ['|arm_l|arm_lShape'] and cmds.getAttr(shape[0]+'.overrideColor') == 13)
undo_tool()
check('mirror-shape-undo', len(cmds.listRelatives('|arm_l', shapes=True)) == 1 and cmds.getAttr('|arm_l|arm_lShape.overrideColor') == 0)
rejects('pair-two-needs-two', lambda: mirror.pair_mirror_objects(mode='two', nodes=[l]))

# ---- mesh bakes
new()
cube = cmds.polyCube(name='blob')[0]
bend = cmds.nonLinear(cube, type='bend')
cmds.setKeyframe(bend[0]+'.curvature', time=1, value=0)
cmds.setKeyframe(bend[0]+'.curvature', time=5, value=90)
r = bake.bake_inbetween_shape(playback=False, start=1, end=5, nodes=[cube])
base, blend = r.created
check('inbetween-count', r.details[0]['inbetweens'] == 3)
for t in (3, 5):
    cmds.currentTime(t)
    src = cmds.xform('|blob.vtx[2]', q=True, ws=True, t=True)
    check(f'inbetween-matches-frame-{t}', close(cmds.xform(base+'.vtx[2]', q=True, ws=True, t=True), src, 1e-3))
undo_tool()
check('inbetween-undo', not cmds.objExists(base) and cmds.getAttr('|blob.visibility'))
r = bake.bake_vertex_keys(playback=False, start=1, end=5, nodes=[cube])
copy = r.created[0]
for t in (2, 4):
    cmds.currentTime(t)
    check(f'vertex-keys-frame-{t}', close(cmds.xform(copy+'.vtx[5]', q=True, ws=True, t=True),
                                         cmds.xform('|blob.vtx[5]', q=True, ws=True, t=True), 1e-3))
undo_tool()
check('vertex-keys-undo', not cmds.objExists(copy))
rejects('bake-non-mesh', lambda: bake.bake_vertex_keys(nodes=[cmds.createNode('transform')]))

# ---- ghosts
new()
body = cmds.polySphere(name='body')[0]
cmds.setKeyframe(body+'.tx', time=1, value=0)
cmds.setKeyframe(body+'.tx', time=9, value=8)
r = ghosting.create_ghosts(frames='keys', key_source=body, nodes=[body])
check('ghosts-on-keys', sorted(ghosting._ghosts()) == [1., 9.])
check('ghost-position', abs(cmds.exactWorldBoundingBox(ghosting._ghosts()[9.])[0]-7) < 1e-3)
toon = '|ubikGhostToonA|ubikGhostToonAShape'
check('ghost-toon-inputs', len(cmds.listConnections(toon+'.inputSurface', source=True) or []) == 4)
undo_tool()
check('ghosts-undo', not cmds.objExists('|ubikGhosts'))
ghosting.create_ghosts(frames='range', start=1, end=3, nodes=[body], slot='B', color='blue')
cmds.currentTime(2)
ghosting.clear_ghosts(scope='current')
check('ghost-clear-current', sorted(ghosting._ghosts()) == [1., 3.])
ghosting.ghost_display(visible=False, line_width=.5, hide_on_playback=True)
check('ghost-display', cmds.getAttr('|ubikGhostToonB|ubikGhostToonBShape.lineWidth') == .5 and cmds.objExists(ghosting.LAYER))
tracker = ghosting.add_ghost_tracker(nodes=[body])
ghosting.clear_ghosts(scope='all', remove_trackers=True)
check('ghost-clear-all', not cmds.objExists('|ubikGhosts') and not cmds.objExists(tracker.created[0]))
rejects('ghost-bad-color', lambda: ghosting.create_ghosts(color='pink', nodes=[body]))

# ---- HUD and pose shelf (GUI only; check the command text in batch mode)
new()
ctrl = cmds.createNode('transform', name='ctrl')
cmds.setAttr(ctrl+'.tx', 4)
pose = info.build_pose_command([ctrl])
cmds.setAttr(ctrl+'.tx', 0)
exec(pose, {})
check('pose-command-restores', cmds.getAttr(ctrl+'.tx') == 4)
cmds.select(clear=True)
exec(info.build_selection_command([ctrl]), {})
check('selection-command', cmds.ls(selection=True, long=True) == ['|ctrl'])
rejects('hud-needs-gui', lambda: info.hud_info())
rejects('shelf-needs-gui', lambda: info.pose_to_shelf(nodes=[ctrl]))

(ROOT/'reports/validation/batch020-animation-tools.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
