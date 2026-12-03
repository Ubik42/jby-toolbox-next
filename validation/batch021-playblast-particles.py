import json
import os
import sys
import tempfile
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import playblast, particle_effects as pe, motion_effects as me, camera_rig

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(label, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        passed.append(label)
        return
    raise AssertionError(label)


def play(*frames):
    cmds.undoInfo(stateWithoutFlush=False)
    for f in frames:
        cmds.currentTime(f)
    cmds.undoInfo(stateWithoutFlush=True)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(minTime=1, maxTime=24)


def emitting_particle(rate=30):
    cmds.select(clear=True)
    emitter = cmds.emitter(type='omni', rate=rate, speed=2, name='src_em')[0]
    transform, shape = cmds.particle(name='src')
    cmds.connectDynamic(transform, emitters=emitter)
    return transform, shape


# ---------------------------------------------------------------- playblast and shot mask
new()
cmds.polyCube()
out = tempfile.mkdtemp(prefix='ubik021_')
dry = playblast.capture_playblast(camera='persp', width=320, height=240, start=1, end=3, output_dir=out,
                                  file_name='shot', dry_run=True)
check('playblast-dry-run-arguments', dry.arguments['widthHeight'] == (320, 240) and dry.arguments['format'] == 'image'
      and dry.arguments['filename'].endswith('shot/shot'))
res = playblast.capture_playblast(camera='persp', width=320, height=240, start=1, end=3, output_dir=out, file_name='shot')
files = sorted(os.listdir(os.path.join(out, 'shot')))
check('playblast-writes-frames', len(files) == 3 and files[0].endswith('.png'))
check('playblast-sets-resolution', cmds.getAttr('defaultResolution.width') == 320)
cmds.undo()
check('playblast-undo-resolution', cmds.getAttr('defaultResolution.width') != 320)
rejects('playblast-refuses-overwrite', playblast.capture_playblast, camera='persp', start=1, end=3, output_dir=out,
        file_name='shot')
rejects('playblast-bad-format', playblast.capture_playblast, camera='persp', format='mpeg', dry_run=True)

mask = playblast.create_shot_mask(camera='persp', top_left='{scene}', bottom_left='测试 {camera}', counter_padding=3)
root = mask.changed[0]
meshes = cmds.listRelatives(root, allDescendents=True, type='mesh') or []
check('mask-built-under-camera-constraint', cmds.listConnections(root + '.tx', type='parentConstraint'))
check('mask-has-borders-labels-digits', cmds.objExists('persp_topBorder') and cmds.objExists('persp_top_leftLabel')
      and len([m for m in meshes if 'digit' in m]) == 30)
play(57)
check('mask-counter-shows-frame', cmds.getAttr('persp_digit0_7.visibility') and cmds.getAttr('persp_digit1_5.visibility')
      and not cmds.getAttr('persp_digit0_6.visibility'))
box = cmds.exactWorldBoundingBox('persp_topBorder')
check('mask-border-at-near-clip', box[0] < box[3])
playblast.create_shot_mask(camera='persp', counter=False)
check('mask-rebuild-replaces', len(cmds.ls('*_shotMask', type='transform')) == 1)
cmds.undo()
check('mask-undo-restores-previous', cmds.objExists('persp_digit0_0'))
playblast.remove_shot_mask(camera='persp')
check('mask-remove', not cmds.ls('*_shotMask') and not cmds.ls('persp_shotMaskBorder*'))
rejects('mask-counter-slot-conflict', playblast.create_shot_mask, camera='persp', bottom_right='x')
rejects('mask-unknown-token', playblast.create_shot_mask, camera='persp', top_left='{shot}')

# ---------------------------------------------------------------- particle builders
new()
plane = cmds.polyPlane(width=50, height=50)[0]
cmds.select(plane)
res = pe.particle_explosion(name='boom')
check('explosion-layers', all(cmds.objExists('boom_' + k) for k in ('base', 'fire', 'core', 'smoke', 'debris'))
      and cmds.nodeType('boomShape' if cmds.objExists('boomShape') else 'boom_baseShape') == 'particle')
check('explosion-collision', cmds.listConnections('boom_baseShape', type='geoConnector'))
play(*range(0, 12))
check('explosion-emits', cmds.getAttr('boom_coreShape.count') > 0)
play(1)
cmds.undo()
check('explosion-undo', not cmds.objExists('boom_ctrl'))
cmds.select(clear=True)
pe.particle_explosion(name='boom2', debris=False)
rejects('explosion-name-taken', pe.particle_explosion, name='boom2', nodes=[])

new()
transform, shape = emitting_particle()
res = pe.particle_lights(count=5, start=1, end=10, nodes=[transform])
lights = res.changed
check('lights-count', len(lights) == 5 and cmds.nodeType(cmds.listRelatives(lights[0], shapes=True)[0]) == 'pointLight')
play(10)
pos = dict(zip(cmds.getAttr(shape + '.particleId'), cmds.getAttr(shape + '.worldPosition')))
light_pos = cmds.getAttr(lights[0] + '.translate')[0]
check('lights-follow-particle', max(abs(a - b) for a, b in zip(light_pos, pos[cmds.getAttr(lights[0] + '.particleId')])) < 1e-4)
play(1)
cmds.undo()
check('lights-undo', not cmds.ls('*_light*', type='transform'))
rejects('lights-bad-range', pe.particle_lights, red_min=2, red_max=1, nodes=[transform])

res = pe.particle_trail_curves(start=1, end=12, nodes=[transform])
check('trail-curves', len(res.changed) > 5 and cmds.getAttr(res.changed[0] + '.degree') in (1, 3))
cmds.undo()
check('trail-undo', not cmds.ls('*_trail*', type='transform'))
rejects('trail-needs-particle', pe.particle_trail_curves, nodes=[cmds.polyCube()[0]])

res = pe.particle_tornado(name='twister', controls=5)
check('tornado-nodes', cmds.objExists('twister_ctrl') and cmds.objExists('twister_dust') and len(cmds.ls('twister_cluster*', type='clusterHandle')) == 5)
cmds.undo()
check('tornado-undo', not cmds.objExists('twister_ctrl'))
pe.particle_tornado(name='twister', controls=5)
play(*range(1, 10))
check('tornado-particles-on-curve', cmds.getAttr('twister_dustShape.count') > 0)
play(1)
rejects('tornado-too-few-controls', pe.particle_tornado, name='t2', controls=2)

ball = cmds.polySphere(name='ball')[0]
cmds.setKeyframe(ball, attribute='tx', time=1, value=0)
cmds.setKeyframe(ball, attribute='tx', time=10, value=20)
res = pe.particle_speed_emission(rate=100, nodes=[ball])
emitter = res.changed[0]
play(5)
check('speed-emission-rate', cmds.getAttr(emitter + '.rate') > 0 and cmds.objExists('ball_particle.gtRate'))
play(1)
cmds.undo()
check('speed-emission-undo', not cmds.listRelatives(ball, type='pointEmitter'))
rejects('speed-emission-no-emitter', pe.particle_speed_emission, create_missing=False, nodes=[ball])

relief_plane = cmds.polyPlane(width=10, height=10, name='reliefPlane')[0]
block = cmds.polyCube(name='block', width=.3, height=1, depth=.3)[0]
ramp = cmds.shadingNode('ramp', asTexture=True)
cmds.setAttr(ramp + '.colorEntryList[0].color', 0, 0, 0, type='double3')
cmds.setAttr(ramp + '.colorEntryList[1].color', 1, 1, 1, type='double3')
cmds.setAttr(ramp + '.colorEntryList[1].position', 1)
res = pe.particle_texture_relief(plane=relief_plane, instance=block, texture=ramp, rows=4, columns=3, height=2,
                                 start=1, end=1)
objs = cmds.listRelatives(res.changed[0], children=True, fullPath=True)
heights = sorted(cmds.getAttr(o + '.scaleY') for o in objs)
check('relief-grid-and-heights', len(objs) == 12 and heights[-1] > heights[0] + 1)
cmds.undo()
check('relief-undo', not cmds.objExists('reliefPlane_reliefGrp'))
rejects('relief-missing-texture', pe.particle_texture_relief, plane=relief_plane, instance=block, texture='nope.png')

new()
transform, shape = emitting_particle(rate=40)
cube = cmds.polyCube(name='piece')[0]
cmds.particleInstancer(shape, addObject=True, object=cube)
res = pe.particle_bake_instances(mode='range', start=1, end=8, nodes=[transform])
copies = res.changed[1:]
play(8)
pos = dict(zip(cmds.getAttr(shape + '.particleId'), cmds.getAttr(shape + '.worldPosition')))
first = copies[0]
pid = int(first.rsplit('geo', 1)[1])
check('bake-instances-follow', len(copies) > 3 and max(abs(a - b) for a, b in zip(cmds.getAttr(first + '.translate')[0], pos[pid])) < 1e-3)
check('bake-instances-keys', cmds.keyframe(first + '.translateX', query=True, keyframeCount=True) > 1)
play(1)
cmds.undo()
check('bake-instances-undo', not cmds.objExists('src_baked'))
rejects('bake-instances-needs-instancer', pe.particle_bake_instances, nodes=[cmds.particle(p=[(0, 0, 0)])[0]])

# ---------------------------------------------------------------- motion effects
new()
c1 = cmds.curve(point=[(0, 0, 0), (0, 3, 0), (2, 6, 0), (4, 8, 0), (6, 9, 0)], name='vine1')
c2 = cmds.curve(point=[(5, 0, 0), (5, 3, 1), (6, 6, 2), (8, 8, 3), (9, 9, 4)], name='vine2')
mover = cmds.polySphere(radius=.3, name='bud')[0]
section = cmds.circle(normal=(0, 1, 0), radius=.2, name='section')[0]
res = me.path_growth(name='ivy', path_object=mover, profile=section, start=5, end=20, start_range=0, end_range=0,
                     nodes=[c1, c2])
check('growth-surfaces', len(res.changed) == 2 and cmds.objExists('ivy_motionPath0'))
cmds.undo()
check('growth-undo', not cmds.objExists('ivy_grp') and cmds.objExists('vine1'))
cmds.redo()
play(5)
early = cmds.getAttr('ivy_subCurve0.maxValue')
play(20)
check('growth-grows', cmds.getAttr('ivy_subCurve0.maxValue') > early + .5)
play(30)
check('growth-tail-follows', cmds.getAttr('ivy_subCurve0.minValue') > 0)
play(1)
rejects('growth-needs-profile', me.path_growth, path_object=mover, profile='', nodes=[c1])

sphere = cmds.polySphere(radius=1, name='blob')[0]
res = me.pixel_boxes(size=.5, solid=False, attach=True, nodes=[sphere])
cubes = cmds.ls('blob_pixel*', type='transform')
check('pixel-boxes-shell', len([c for c in cubes if 'Follicle' not in c and 'Grp' not in c]) > 10)
check('pixel-boxes-follicles', cmds.ls(type='follicle'))
cmds.undo()
check('pixel-boxes-undo', not cmds.objExists('blob_pixelGrp'))
solid = me.pixel_boxes(size=.5, solid=True, attach=False, nodes=[sphere])
check('pixel-boxes-solid-more', int(solid.details[0].split('：')[1].split()[0]) >= 8)
rejects('pixel-boxes-needs-mesh', me.pixel_boxes, nodes=[c1])

res = me.pfx_tubes(flow_speed=10, nodes=[c1, c2])
strokes = res.changed
check('pfx-strokes', len(strokes) == 2 and cmds.listRelatives(strokes[0], shapes=True, type='stroke'))
brush = cmds.listConnections(cmds.listRelatives(strokes[0], shapes=True)[0] + '.brush')[0]
check('pfx-growth-brush', cmds.getAttr(brush + '.timeClip') and cmds.getAttr(brush + '.flowSpeed') == 10)
play(48)
me.pfx_timing(operation='start_current', nodes=strokes)
check('pfx-start-current', abs(cmds.getAttr(brush + '.startTime') - 2) < 1e-6)
me.pfx_timing(operation='flow_speed', value=20, nodes=strokes)
check('pfx-flow-rescales-start', cmds.getAttr(brush + '.flowSpeed') == 20 and abs(cmds.getAttr(brush + '.startTime') - 1) < 1e-6)
cmds.undo()
check('pfx-timing-undo', cmds.getAttr(brush + '.flowSpeed') == 10)
rejects('pfx-timing-needs-stroke', me.pfx_timing, nodes=[sphere])
rejects('pfx-random-range', me.pfx_timing, operation='random_width', minimum=2, maximum=1, nodes=strokes)

# ---------------------------------------------------------------- camera
res = camera_rig.crane_camera(name='crane', height=4, arm_length=8)
cam = res.changed[1]
before = cmds.xform(cam, query=True, worldSpace=True, translation=True)
cmds.setAttr('crane_dolly.tz', 3)
after = cmds.xform(cam, query=True, worldSpace=True, translation=True)
check('crane-dolly-moves-camera', abs(after[2] - before[2] - 3) < 1e-4)
cmds.setAttr('crane_main.focalLength', 50)
check('crane-lens-attr', cmds.getAttr(cmds.listRelatives(cam, shapes=True)[0] + '.focalLength') == 50)
cmds.undo(); cmds.undo(); cmds.undo()
check('crane-undo', not cmds.objExists('crane_rig'))
camera_rig.crane_camera(name='crane')
rejects('crane-name-taken', camera_rig.crane_camera, name='crane')

(ROOT/'reports/validation/batch021-playblast-particles.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
