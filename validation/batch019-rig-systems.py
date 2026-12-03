import json
import math
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import vehicle_rigs as vehicle, track_rigs as track, surface_chain_rigs as surface

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def scene():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(minTime=1, maxTime=24)
    cmds.currentTime(1)


def rejects(fn, **kw):
    before = set(cmds.ls(uuid=True))
    try:
        fn(**kw)
    except ValueError:
        return set(cmds.ls(uuid=True)) == before
    return False


def pos(n):
    return cmds.xform(n, q=True, ws=True, t=True)


def close(a, b, tol=1e-3):
    return all(abs(x-y) < tol for x, y in zip(a, b))


def step(frames):
    for f in frames:
        cmds.currentTime(f)


# vehicle.wheel_roll
scene()
car = cmds.createNode('transform', name='car')
wheel = cmds.polyCylinder(radius=1, height=.4, axis=(1, 0, 0), name='wheel', constructionHistory=False)[0]
wheel = cmds.parent(wheel, car)[0]
cmds.setKeyframe(car, attribute='translateZ', time=1, value=0)
cmds.setKeyframe(car, attribute='translateZ', time=2, value=math.pi)
r = vehicle.create_wheel_roll(nodes=[wheel])
check('wheel-diameter-from-bbox', abs(r.details[0]['diameter']-2) < 1e-3)
cmds.undo()
check('wheel-undo-removes-attributes', not cmds.attributeQuery('rollDiameter', node=wheel, exists=True))
cmds.redo()
step([1, 2])
check('wheel-rolls-half-turn-per-half-circumference', abs(cmds.getAttr(wheel+'.rotateX')-180) < 1e-2)
check('wheel-axis-equals-forward-rejected', rejects(vehicle.create_wheel_roll, axis='Z', nodes=[wheel]))

# vehicle.path_drive
scene()
root = cmds.createNode('transform', name='carRoot')
r = vehicle.create_path_drive(name='car', length=36., nodes=[root])
master, mover = r.details[0]['master'], r.details[0]['mover']
check('path-root-under-mover', cmds.listRelatives(r.changed[0], parent=True, fullPath=True)[0] == mover)
cmds.undo()
check('path-undo-restores-root', cmds.listRelatives(root, parent=True) is None and not cmds.objExists('car_pathRig'))
cmds.redo()
cmds.currentTime(24)
check('path-mover-reaches-end', abs(pos(mover)[2]-36) < .05)
check('path-travel-distance', abs(cmds.getAttr(master+'.travelDistance')-36) < .05)
check('path-two-roots-rejected', rejects(vehicle.create_path_drive, nodes=[root, cmds.createNode('transform')]))

# vehicle.front_steer
scene()
path = cmds.curve(degree=1, point=[(0, 0, -10), (0, 0, 10)], name='road')
wheels = []
for x in (-2, 2):
    g = cmds.createNode('transform', name='steerGrp%d' % (x > 0)); cmds.setAttr(g+'.translate', x, 1, 3)
    wheels.append(cmds.parent(cmds.createNode('transform', name='frontWheel%d' % (x > 0)), g, relative=True)[0])
r = vehicle.create_front_steer(path=path, nodes=wheels)
steer = r.details[0]['steer']
check('steer-auto-keeps-rest-orientation', abs(cmds.getAttr('steerGrp0.rotateY')) < 1e-3)
cmds.setAttr(steer+'.autoSteer', 0); cmds.setAttr(steer+'.rotateY', 30)
check('steer-manual-turns-wheel-groups', abs(cmds.getAttr('steerGrp1.rotateY')-30) < .1)
cmds.undo(); cmds.undo(); cmds.undo()
check('steer-undo-removes-constraints', not cmds.listConnections('steerGrp0.rotateY', source=True, destination=False))
check('steer-missing-path-rejected', rejects(vehicle.create_front_steer, nodes=wheels))

# vehicle.ground_contact
scene()
ground = cmds.polyPlane(width=40, height=40, name='ground', constructionHistory=False)[0]
car = cmds.createNode('transform', name='car')
wheel = cmds.parent(cmds.createNode('transform', name='wheel'), car)[0]
cmds.setAttr(wheel+'.translateY', 1)
r = vehicle.create_ground_contact(ground=ground, nodes=[wheel])
wheel = r.changed[0]
check('ground-rest-unchanged', abs(pos(wheel)[1]-1) < 1e-4)
cmds.setAttr(ground+'.translateY', .5)
check('ground-wheel-follows-ground', abs(pos(wheel)[1]-1.5) < 1e-3)
cmds.setAttr(wheel+'.groundStick', 0)
check('ground-stick-zero-disables', abs(pos(wheel)[1]-1) < 1e-3)
cmds.undo(); cmds.undo(); cmds.undo()
check('ground-undo-restores-parent', cmds.listRelatives('wheel', parent=True) == ['car'])
check('ground-missing-ground-rejected', rejects(vehicle.create_ground_contact, nodes=['wheel']))

# vehicle.body_follow
scene()
car = cmds.createNode('transform', name='car')
body = cmds.parent(cmds.createNode('transform', name='body'), car)[0]; cmds.setAttr(body+'.translateY', 1)
names = []
for x, z in ((-1, 2), (1, 2), (-1, -2), (1, -2)):
    w = cmds.parent(cmds.createNode('transform', name='w%d%d' % (x > 0, z > 0)), car)[0]
    cmds.setAttr(w+'.translate', x, 0, z); names.append(w)
r = vehicle.create_body_follow(body=body, nodes=names)
body = r.changed[1]
check('body-rest-unchanged', close(pos(body), (0, 1, 0)) and close(cmds.xform(body, q=True, ws=True, ro=True), (0, 0, 0)))
for w in names:
    cmds.setAttr(w+'.translateY', 1)
check('body-follows-average-height', close(pos(body), (0, 2, 0)))
cmds.setAttr('w11.translateY', 2); cmds.setAttr('w01.translateY', 2)
check('body-pitches-with-front-wheels', cmds.xform(body, q=True, ws=True, ro=True)[0] < -10)
for _ in range(7):
    cmds.undo()
check('body-undo-restores-parent', cmds.listRelatives('body', parent=True) == ['car'] and not cmds.objExists('body_follow'))
check('body-two-wheels-rejected', rejects(vehicle.create_body_follow, body='body', nodes=['w00', 'w01']))

# vehicle.track_curve
scene()
pieces = []
for i in range(8):
    a = 2*math.pi*i/8
    p = cmds.createNode('transform', name='link%d' % i); cmds.setAttr(p+'.translate', 0, 3*math.sin(a), 3*math.cos(a)); pieces.append(p)
r = track.create_track_curve(nodes=pieces)
shape = cmds.listRelatives(r.changed[0], shapes=True, fullPath=True)[0]
check('track-curve-closed-with-one-span-per-piece', cmds.getAttr(shape+'.form') != 0 and cmds.getAttr(shape+'.spans') == 8)
cmds.undo()
check('track-curve-undo', not cmds.ls(type='nurbsCurve'))
check('track-curve-two-pieces-rejected', rejects(track.create_track_curve, nodes=pieces[:2]))

# vehicle.track and vehicle.gear_roll
scene()
loop = cmds.circle(normal=(1, 0, 0), radius=3, sections=12, name='loop', constructionHistory=False)[0]
link = cmds.polyCube(width=1, height=.2, depth=.5, name='link', constructionHistory=False)[0]
r = track.create_track(curve=loop, nodes=[link])
control = r.details[0]['control']; drivers = [cmds.listRelatives(n, parent=True, fullPath=True)[0] for n in r.changed[1:]]
check('track-fill-count-from-length', r.details[0]['count'] == int(2*math.pi*3/.5) and r.details[0]['normal'] == 'X')
check('track-pieces-on-curve', all(abs(math.hypot(pos(d)[1], pos(d)[2])-3) < .05 for d in drivers))
gear = cmds.polyCylinder(radius=1, height=.5, axis=(1, 0, 0), name='gear', constructionHistory=False)[0]
g = track.create_gear_roll(source=control, mode='track', nodes=[gear])
before = pos(drivers[0])
cmds.setKeyframe(control, attribute='translateZ', time=1, value=0)
cmds.setKeyframe(control, attribute='translateZ', time=2, value=1)
step([1, 2])
travel = cmds.getAttr(control+'.trackTravel')
check('track-travel-accumulates', abs(travel-1) < 1e-3)
check('track-pieces-slide-along-loop', not close(pos(drivers[0]), [before[0], before[1], before[2]+1]))
check('gear-follows-track-travel', abs(cmds.getAttr(gear+'.rotateX')-travel*g.details[0]['ratio']) < 1e-3)
small = cmds.polyCylinder(radius=.5, height=.5, axis=(1, 0, 0), name='small', constructionHistory=False)[0]
track.create_gear_roll(source=gear, mode='gear', nodes=[small])
cmds.disconnectAttr(cmds.listConnections(gear+'.rotateX', source=True, destination=False, plugs=True)[0], gear+'.rotateX'); cmds.setAttr(gear+'.rotateX', 90)
check('gear-meshing-ratio-opposite', cmds.getAttr(small+'.gearRatio') < -1.9 and abs(cmds.getAttr(small+'.rotateX')-90*cmds.getAttr(small+'.gearRatio')) < 1e-3)
check('gear-track-source-without-travel-rejected', rejects(track.create_gear_roll, source=small, mode='track', nodes=[link]))
open_curve = cmds.curve(degree=1, point=[(0, 0, 0), (0, 0, 5)])
check('track-open-curve-rejected', rejects(track.create_track, curve=open_curve, nodes=[link]))
cmds.currentTime(1)
scene()
loop = cmds.circle(normal=(1, 0, 0), radius=3, name='loop', constructionHistory=False)[0]
links = []
for i in range(4):
    a = 2*math.pi*i/4
    links.append(cmds.polyCube(name='plate%d' % i, constructionHistory=False)[0]); cmds.setAttr(links[-1]+'.translate', 0, 3*math.sin(a), 3*math.cos(a))
before = [pos(n) for n in links]
r = track.create_track(curve=loop, nodes=links)
check('track-attach-keeps-piece-positions', all(close(a, pos(n), 1e-3) for a, n in zip(before, r.changed[1:])))
cmds.undo()
check('track-attach-undo', all(cmds.listRelatives(n, parent=True) is None for n in links) and not cmds.objExists('loop_trackRig'))

# vehicle.track_joints
scene()
plates = [cmds.polyCube(name='p%d' % i, constructionHistory=False)[0] for i in range(3)]
for i, p in enumerate(plates):
    cmds.setAttr(p+'.translateX', i*2)
r = track.create_track_joints(nodes=plates)
cmds.undo()
check('track-joints-undo', not cmds.ls(type='joint'))
cmds.redo()
cmds.setAttr(plates[1]+'.translateY', 3); cmds.setAttr(plates[1]+'.rotateZ', 45)
check('track-joints-follow-pieces', close(pos(r.changed[1]), pos(plates[1])) and abs(cmds.xform(r.changed[1], q=True, ws=True, ro=True)[2]-45) < 1e-3)

# rig.ribbonize
scene()
plane = cmds.nurbsPlane(width=1, lengthRatio=8, patchesU=1, patchesV=8, axis=(0, 1, 0), name='band', constructionHistory=False)[0]
before = set(cmds.ls(uuid=True))
r = surface.ribbonize(prefix='band', control_count=4, joint_count=9, add_fk=True, nodes=[plane])
d = r.details[0]
check('ribbon-long-direction-swapped-to-u', d['swapped_uv'] and len(d['joints']) == 9 and len(d['controls']) == 4 and len(d['fk']) == 3)
check('ribbon-joints-span-long-direction', abs(abs(pos(d['joints'][-1])[2]-pos(d['joints'][0])[2])-8) < .05)
old = pos(d['joints'][-1]); cmds.setAttr(d['fk'][0]+'.rotateY', 30)
check('ribbon-fk-drives-joints', not close(old, pos(d['joints'][-1]), .1))
cmds.undo(); cmds.undo()
check('ribbon-undo', set(cmds.ls(uuid=True)) == before)
cylinder = cmds.cylinder(constructionHistory=False)[0]
check('ribbon-periodic-built', bool(surface.ribbonize(nodes=[cylinder]).changed))  # batch 029: periodic surfaces are supported

# rig.skirt
scene()
skirt = cmds.cylinder(radius=3, heightRatio=1, axis=(0, 1, 0), sections=8, spans=3, name='skirt', constructionHistory=False)[0]
shape = cmds.listRelatives(skirt, shapes=True)[0]
before = set(cmds.ls(uuid=True))
r = surface.create_skirt_rig(chains=8, joints=4, along='U', nodes=[skirt])
d = r.details[0]
check('skirt-grid-counts', d['closed'] and len(d['joints']) == 32 and len(d['controls']) == 24)
check('skirt-joints-on-surface', all(abs(math.hypot(pos(j)[0], pos(j)[2])-3) < 1e-3 for j in d['joints']))
old = pos(d['joints'][3]); cmds.setAttr(skirt+'.translateY', 2)
check('skirt-follows-surface', close(pos(d['joints'][3]), (old[0], old[1]+2, old[2])))
cmds.setAttr(d['controls'][0]+'.rotateZ', 40)
check('skirt-fk-control-drives-chain', not close(pos(d['joints'][3]), (old[0], old[1]+2, old[2]), .1))
cmds.undo(); cmds.undo(); cmds.undo()
check('skirt-undo', set(cmds.ls(uuid=True)) == before)
check('skirt-mesh-rejected', rejects(surface.create_skirt_rig, nodes=[cmds.polyCube(constructionHistory=False)[0]]))

(ROOT/'reports/validation/batch019-rig-systems.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
