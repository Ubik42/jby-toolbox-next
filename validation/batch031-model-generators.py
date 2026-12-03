import json
import math
import sys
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


def path():
    return cmds.ls(cmds.curve(p=[(0, 0, 0), (0, 3, 1), (2, 6, 0), (0, 10, 0)]), long=True)[0]


def faces(node):
    return cmds.polyEvaluate(node, face=True)


# braid
new()
c = path()
r = gen.create_braid(curve=c, loops=3, tube_radius=.2, seed=1)
group = r.changed[0]
strands = cmds.listRelatives(group, children=True, type='transform', fullPath=True)
meshes = [n for n in strands if cmds.listRelatives(n, shapes=True, type='mesh')]
check('braid-three-strands-and-tubes', len(strands) == 6 and len(meshes) == 3 and all(faces(m) > 0 for m in meshes))
cvs = cmds.getAttr(strands[0] + '.cv[*]')
check('braid-strand-follows-path', len(cvs) == 49 and max(math.dist(p, (0, 0, 0)) for p in cvs[:1]) < 1.01)
cmds.undo()
check('braid-undo', not cmds.objExists(group))
rejects('braid-zero-loops-rejected', lambda: gen.create_braid(curve=c, loops=0))
cmds.select(cmds.polyCube()[0])
rejects('braid-non-curve-rejected', lambda: gen.create_braid())

# spiral
new()
c = cmds.ls(cmds.curve(p=[(0, 0, 0), (0, 4, 0), (0, 8, 0), (0, 12, 0)]), long=True)[0]
cmds.select(c)
r = gen.create_spiral(loops=4, sides=8, radius=2)
helix = cmds.listRelatives(r.changed[0], children=True, fullPath=True)[0]
cvs = cmds.getAttr(helix + '.cv[*]')
check('spiral-radius', len(cvs) == 33 and all(abs(math.hypot(p[0], p[2]) - 2) < 1e-3 for p in cvs))
cmds.undo()
check('spiral-undo', not cmds.objExists(r.changed[0]))
rejects('spiral-two-sides-rejected', lambda: gen.create_spiral(curve=c, sides=2))

# cable
new()
c = cmds.ls(cmds.curve(p=[(0, 0, 0), (3, 0, 0), (6, 0, 0), (9, 0, 0)]), long=True)[0]
r = gen.create_cable(radius=.5, sides=6, strands=3, strand_scale=.4, nodes=[c])
mesh = r.details[0]
box = cmds.exactWorldBoundingBox(mesh)
check('cable-on-curve', faces(mesh) > 0 and box[3] - box[0] > 8.9 and .5 < box[4] < .75)
cmds.undo()
check('cable-undo', not cmds.objExists(r.changed[0]))
a = cmds.spaceLocator()[0]; b = cmds.spaceLocator()[0]
cmds.move(10, 0, 0, b)
r = gen.create_cable(radius=.1, sag=2, nodes=[a, b])
box = cmds.exactWorldBoundingBox(r.details[-1])
check('cable-sag-between-objects', len(r.details) == 2 and -2.15 < box[1] < -2.0)
rejects('cable-one-anchor-rejected', lambda: gen.create_cable(nodes=[a]))

# hair cards
new()
scalp = cmds.polySphere(r=5)[0]
c1 = cmds.curve(p=[(0, 5, 0), (0, 7, 1), (0, 9, 3), (0, 10, 6)])
c2 = cmds.curve(p=[(5, 0, 0), (7, 0, 1), (9, 0, 3), (10, 0, 6)])
cmds.select(c1, c2, scalp)
r = gen.create_hair_cards(width=1, taper=.2, width_segments=2, length_segments=8, curvature=.2)
cards = r.details
uv = cmds.polyEditUV(cards[0] + '.map[*]', query=True)
check('hair-cards-segments', len(cards) == 2 and all(faces(x) == 16 for x in cards))
check('hair-cards-uv-0-1', abs(min(uv) - 0) < 1e-6 and abs(max(uv) - 1) < 1e-6)
box = cmds.exactWorldBoundingBox(cards[1])
check('hair-card-faces-scalp', box[1] < -.4 and box[4] > .4 and abs(box[0] - 5) < .15 and box[3] > 9.5)   # width runs across world Y at +X root
cmds.undo()
check('hair-cards-undo', not cmds.objExists(r.changed[0]))
rejects('hair-cards-zero-width-rejected', lambda: gen.create_hair_cards(width=0, nodes=[c1]))

# curve array
new()
circle = cmds.ls(cmds.circle(radius=10, normal=(0, 1, 0), sections=16)[0], long=True)[0]
piece = cmds.polyCube(w=2, h=.5, d=1)[0]
piece2 = cmds.polyCube(w=2, h=1, d=1)[0]
cmds.select(piece, piece2)
r = gen.array_on_curve(curve=circle, spacing=.1, change_after=2)
items = r.details
cmds.dgdirty(allPlugs=True)
positions = [cmds.xform(i, q=True, ws=True, t=True) for i in items]
check('array-auto-count', len(items) == int(2 * math.pi * 10 // 2.1))
check('array-on-curve', all(abs(math.hypot(p[0], p[2]) - 10) < .2 for p in positions))
sources = [cmds.listRelatives(cmds.listRelatives(i, children=True, fullPath=True)[0], shapes=True)[0] for i in items[:3]]
check('array-pattern-order', sources[0] == sources[1] and sources[2] != sources[0])
cmds.setAttr(r.changed[0] + '.pieceScale', 2)
geo = cmds.listRelatives(items[0], children=True, fullPath=True)[0]
check('array-scale-control', abs(cmds.getAttr(geo + '.scaleX') - 2) < 1e-6)
cmds.undo(); cmds.undo()
check('array-undo', not cmds.objExists(r.changed[0]))
cmds.select(circle)
rejects('array-no-piece-rejected', lambda: gen.array_on_curve())

# place on components
new()
plane = cmds.polyPlane(w=10, h=10, sx=4, sy=4)[0]
cmds.rotate(90, 0, 0, plane)
screw = cmds.polyCylinder(r=.2, h=1)[0]
cmds.select(plane + '.vtx[0]', plane + '.vtx[4]')
r = parts.place_on_components(source=screw, between=3, depth=-.2, rotate=30)
wrappers = r.details
up = cmds.xform(wrappers[2], q=True, ws=True, matrix=True)[4:7]
check('place-count-and-between', len(wrappers) == 5)
check('place-normal-aligned', abs(abs(up[2]) - 1) < 1e-4)
inner = cmds.listRelatives(wrappers[0], children=True, fullPath=True)[0]
check('place-inner-controls', abs(cmds.getAttr(inner + '.ty') + .2) < 1e-6 and abs(cmds.getAttr(inner + '.ry') - 30) < 1e-6)
cmds.undo()
check('place-undo', not cmds.objExists(r.changed[0]))
cmds.select(plane)
rejects('place-without-components-rejected', lambda: parts.place_on_components(source=screw))

# parts
new()
ok = True
for kind in parts.PART_KINDS:
    r = parts.create_part(kind=kind, size=1, length=3, recess='cross', nodes=[])
    ok = ok and faces(r.details[0]) > 0
check('parts-all-kinds', ok)
sphere = cmds.polySphere(r=5)[0]
cmds.select(sphere + '.f[100]', sphere + '.f[300]')
r = parts.create_part(kind='pan_screw', size=.5, length=2, recess='cross')
center = cmds.xform(r.changed[0].split('|')[-1] + '|pan_screw1', q=True, ws=True, t=True)
box = cmds.exactWorldBoundingBox(r.details[0])
mid = [(box[i] + box[i + 3]) / 2 for i in range(3)]
check('part-placed-on-face', len(r.details) == 2 and math.dist(center, mid) < 1.5 and abs(math.dist(center, (0, 0, 0)) - 5) < .3)
cylinder = cmds.ls(cmds.listHistory(r.details[0]), type='polyCylinder')
check('part-keeps-history', len(cylinder) >= 2)
cmds.undo()
check('part-undo', not cmds.objExists(r.changed[0]))
rejects('part-bad-size-rejected', lambda: parts.create_part(size=0, nodes=[]))

(ROOT/'reports/validation/batch031-model-generators.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
