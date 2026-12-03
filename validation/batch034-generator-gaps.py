import json
import math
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
from ubik_maya_tools.features import model_generators as gen
from ubik_maya_tools.features import model_parts as parts

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call):
    try:
        call()
    except ValueError:
        check(name, True)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def geo(item):
    return cmds.ls(item + '|*|*_GEO', long=True) or cmds.ls(item + '|*_GEO', long=True)


# curve array: bank, display type / LOD, per-axis random rotation and translation
new()
circle = cmds.ls(cmds.circle(radius=10, normal=(0, 1, 0), sections=16)[0], long=True)[0]
piece = cmds.polyCube(w=2, h=.5, d=1)[0]
cmds.select(piece)
r = gen.array_on_curve(curve=circle, count=12, bank=True, bank_scale=2, bank_limit=45, display_type='reference',
                       level_of_detail='bounding_box', random_rotate_y=30, random_translate_z=1, translate_y=.5,
                       seed=3)
group, items = r.changed[0], r.details
motion = cmds.listConnections(items[0] + '.translate', source=True, destination=False, type='motionPath')[0]
check('array-bank-driven', cmds.getAttr(motion + '.bank') and cmds.getAttr(motion + '.bankLimit') == 45
      and cmds.listConnections(motion + '.bankScale', source=True)[0] == group.split('|')[-1])
check('array-display-type', cmds.getAttr(group + '.overrideDisplayType') == 2
      and cmds.getAttr(group + '.overrideLevelOfDetail') == 1)
cmds.setAttr(group + '.displayType', 0)
check('array-display-control', cmds.getAttr(group + '.overrideDisplayType') == 0)
copies = [geo(i)[0] for i in items]
ry = [cmds.getAttr(c + '.rotateY') for c in copies]
tz = [cmds.getAttr(c + '.translateZ') for c in copies]
check('array-random-rotate-y', all(abs(v) <= 30 for v in ry) and max(ry) - min(ry) > 5
      and all(abs(cmds.getAttr(c + '.rotateX')) < 1e-9 for c in copies))
check('array-random-translate-z', all(abs(v) <= 1 for v in tz) and max(tz) - min(tz) > .2
      and all(abs(cmds.getAttr(c + '.translateY') - .5) < 1e-9 for c in copies))
cmds.undo(); cmds.undo()
check('array-gap-undo', not cmds.objExists(group))
rejects('array-bad-display-type-rejected', lambda: gen.array_on_curve(curve=circle, nodes=[piece], display_type='x'))
rejects('array-negative-random-rejected',
        lambda: gen.array_on_curve(curve=circle, nodes=[piece], random_translate_x=-1))

# curve array: follow ground and follow normal
new()
circle = cmds.ls(cmds.circle(radius=10, normal=(0, 1, 0), sections=16)[0], long=True)[0]
piece = cmds.polyCube(w=2, h=.5, d=1)[0]
ground = cmds.polyPlane(w=40, h=40, sx=4, sy=4)[0]
cmds.move(0, -3, 0, ground)
r = gen.array_on_curve(curve=circle, count=8, ground=ground, nodes=[circle, piece])
cmds.dgdirty(allPlugs=True)
heights = [cmds.xform(geo(i)[0], q=True, ws=True, t=True)[1] for i in r.details]
radii = [math.hypot(*cmds.xform(geo(i)[0], q=True, ws=True, t=True)[::2]) for i in r.details]
check('array-follow-ground-height', len(heights) == 8 and all(abs(h + 3) < 1e-3 for h in heights))
check('array-follow-ground-on-path', all(abs(v - 10) < .2 for v in radii))
cmds.move(0, -5, 0, ground)
cmds.dgdirty(allPlugs=True)
check('array-follow-ground-live', abs(cmds.xform(geo(r.details[0])[0], q=True, ws=True, t=True)[1] + 5) < 1e-3)
cmds.undo()   # the move
cmds.undo()
check('array-follow-ground-undo', not cmds.objExists(r.changed[0]))
cmds.rotate(20, 0, 0, ground)
r = gen.array_on_curve(curve=circle, count=4, ground=ground, follow_normal=True, nodes=[circle, piece])
cmds.dgdirty(allPlugs=True)
up = cmds.xform(geo(r.details[1])[0], q=True, ws=True, matrix=True)[4:7]
length = math.sqrt(sum(v * v for v in up))
normal = (0, math.cos(math.radians(20)), math.sin(math.radians(20)))
check('array-follow-normal', abs(sum(a * b for a, b in zip(up, normal)) / length - 1) < 1e-3)
rejects('array-curve-as-ground-rejected', lambda: gen.array_on_curve(curve=circle, ground=circle, nodes=[piece]))

# place on components: GPU cache mode
new()
cache_dir = tempfile.mkdtemp(prefix='ubik034_')
try:
    plane = cmds.polyPlane(w=10, h=10, sx=4, sy=4)[0]
    screw = cmds.polyCylinder(r=.2, h=1)[0]
    cmds.move(30, 4, 0, screw)
    cmds.rotate(0, 0, 45, screw)
    cmds.select(plane + '.vtx[0]', plane + '.vtx[4]')
    r = parts.place_on_components(source=screw, between=1, mode='gpu_cache', cache_dir=cache_dir, depth=.1)
    caches = cmds.ls(r.changed[0], dag=True, type='gpuCache', long=True)
    files = {cmds.getAttr(c + '.cacheFileName') for c in caches}
    check('gpu-cache-nodes', len(r.details) == 3 and len(caches) == 3 and len(files) == 1)
    path = files.pop()
    check('gpu-cache-file-written', os.path.isfile(path) and path.startswith(cache_dir.replace('\\', '/')))
    corner = cmds.xform(plane + '.vtx[0]', q=True, ws=True, t=True)
    cmds.gpuCache(caches[0], query=True, waitForBackgroundReading=True)   # standalone reads in the background
    box = cmds.exactWorldBoundingBox(caches[0])
    check('gpu-cache-object-space', abs(box[1] - (corner[1] - .4)) < 1e-3 and abs(box[4] - (corner[1] + .6)) < 1e-3
          and abs((box[0] + box[3]) / 2 - corner[0]) < 1e-3)
    cmds.undo()
    check('gpu-cache-undo', not cmds.objExists(r.changed[0]) and os.path.isfile(path))
    cmds.select(plane + '.f[0]', plane + '.f[5]')
    r = parts.place_on_components(source=path, mode='gpu_cache', rotate=45)
    check('gpu-cache-from-abc', len(cmds.ls(r.changed[0], dag=True, type='gpuCache')) == 2)
    rejects('gpu-cache-missing-abc-rejected',
            lambda: parts.place_on_components(source=cache_dir + '/missing.abc', mode='gpu_cache',
                                              nodes=[plane + '.f[0]']))
finally:
    cmds.file(new=True, force=True)
    shutil.rmtree(cache_dir, ignore_errors=True)

(ROOT/'reports/validation/batch034-generator-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
