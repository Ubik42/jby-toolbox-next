import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import hard_surface as hs
from ubik_maya_tools.features import hard_surface_cutters as hc
from ubik_maya_tools.features import hard_surface_loops as hl
from ubik_maya_tools.features import hard_surface_slit as sl

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, error, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except error:
        passed.append(name)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def cube(name='box', size=4.0, **kwargs):
    node = cmds.polyCube(width=size, height=size, depth=size, name=name, **kwargs)[0]
    cmds.polySoftEdge(node, angle=30, constructionHistory=False)
    return cmds.ls(node, long=True)[0]


def faces(node):
    return cmds.polyEvaluate(node, face=True)


def bbox(node):
    return cmds.exactWorldBoundingBox(node, calculateExactly=True)


# ---------------------------------------------------------------- hard_bevel / copy_bevel_settings
new()
a = cube('a')
b = cube('b')
hs.hard_bevel(offset=0.2, segments=2, nodes=[a])
check('bevel-adds-faces', faces(a) > 6)
check('bevel-live-attribute', cmds.getAttr(a + '.hDivisions') == 2)
cmds.setAttr(a + '.hDivisions', 3)
check('bevel-attribute-drives-node', cmds.getAttr(cmds.ls(cmds.listHistory(a), type='polyBevel3')[0] + '.segments') == 3)
cmds.undo(); cmds.undo()
check('bevel-undo', faces(a) == 6 and not cmds.attributeQuery('hOffset', node=a, exists=True))
hs.hard_bevel(offset=0.1, nodes=[a + '.f[1]'])
check('bevel-face-hard-edges', 6 < faces(a) < 26)
cmds.undo()
hs.hard_bevel(offset=0.3, nodes=[a])
hs.hard_bevel(offset=0.1, nodes=[b])
hs.copy_bevel_settings(nodes=[a, b])
check('copy-bevel-settings', abs(cmds.getAttr(b + '.hOffset') - 0.3) < 1e-6)
cmds.undo()
check('copy-bevel-undo', abs(cmds.getAttr(b + '.hOffset') - 0.1) < 1e-6)
rejects('copy-bevel-needs-attrs', ValueError, hs.copy_bevel_settings, nodes=[cube('c'), b])
smooth = cmds.polySphere(name='ball')[0]
rejects('bevel-no-hard-edges', ValueError, hs.hard_bevel, nodes=[smooth])

# ---------------------------------------------------------------- crease_edges / subd_smooth
new()
a = cube('a')
hs.crease_edges(action='set', preset='heavy', nodes=[a])
check('crease-set', max(cmds.polyCrease(a + '.e[*]', query=True, value=True)) == 4.0)
check('crease-smooth-level', cmds.getAttr(cmds.listRelatives(a, shapes=True, fullPath=True)[0] + '.smoothLevel') == 5)
hs.crease_edges(action='lower', nodes=[a + '.e[0]'])
check('crease-lower', abs(cmds.polyCrease(a + '.e[0]', query=True, value=True)[0] - 3.0) < 1e-6)
cmds.undo()
check('crease-lower-undo', abs(cmds.polyCrease(a + '.e[0]', query=True, value=True)[0] - 4.0) < 1e-6)
hs.crease_edges(action='clear', nodes=[a])
check('crease-clear', max(cmds.polyCrease(a + '.e[*]', query=True, value=True)) <= 0)
cmds.undo()
rejects('crease-bad-action', ValueError, hs.crease_edges, action='bogus', nodes=[a])
hs.subd_smooth(mode='crease', nodes=[a])
check('subd-crease-faces', faces(a) > 6 and cmds.getAttr(a + '.hsSmoothDivisions') == 5)
cmds.undo()
check('subd-undo', faces(a) == 6)
b = cube('b')
hs.subd_smooth(mode='smoothing_groups', base_divisions=1, divisions=1, nodes=[b])
check('subd-groups-two-smooths', len(cmds.ls(cmds.listHistory(b), type='polySmoothFace')) == 2)
rejects('subd-bad-divisions', ValueError, hs.subd_smooth, base_divisions=9, nodes=[b])

# ---------------------------------------------------------------- live_mirror
new()
a = cube('a')
cmds.move(3, 0, 0, a)
cmds.makeIdentity(a, apply=True, translate=True)
hs.live_mirror(axis='x', center='world', cut=True, nodes=[a])
box = bbox(a)
check('mirror-symmetric', abs(box[0] + box[3]) < 1e-4 and abs(box[0] + 5) < 1e-4)
check('mirror-attrs', cmds.getAttr(a + '.mAxis') == 0)
hs.live_mirror(action='remove', nodes=[a])
check('mirror-remove', abs(bbox(a)[0] - 1) < 1e-4)
cmds.undo()
cmds.undo()
check('mirror-undo', abs(bbox(a)[0] - 1) < 1e-4 and not cmds.attributeQuery('mAxis', node=a, exists=True))
rejects('mirror-remove-without-node', ValueError, hs.live_mirror, action='remove', nodes=[a])

# ---------------------------------------------------------------- boolean_operation (with mesh.boolean live)
from ubik_maya_tools.features import mesh_modeling
new()
a = cube('a')
c = cube('c', size=1.0)
cmds.move(0, 2, 0, c)
res = mesh_modeling.boolean(operation='difference', live=True, nodes=[a, c]).changed[0]
diff_faces = faces(res)
hs.boolean_operation(operation='union', nodes=[res])
check('bool-op-switched', cmds.getAttr(cmds.ls(cmds.listHistory(res), type='polyCBoolOp')[0] + '.operation') == 1)
cmds.undo()
check('bool-op-undo', cmds.getAttr(cmds.ls(cmds.listHistory(res), type='polyCBoolOp')[0] + '.operation') == 2
      and faces(res) == diff_faces)
rejects('bool-op-no-history', ValueError, hs.boolean_operation, nodes=[cube('plain')])

# ---------------------------------------------------------------- hard_edge_uv
new()
a = cube('a')
hs.hard_edge_uv(nodes=[a])
check('uv-shells', cmds.polyEvaluate(a, uvShell=True) == 6)
cmds.undo()
check('uv-undo', cmds.polyEvaluate(a, uvShell=True) == 1)
rejects('uv-no-hard-edges', ValueError, hs.hard_edge_uv, nodes=[cmds.polySphere()[0]])

# ---------------------------------------------------------------- curve_edit / curve_bevel / curve_slice
new()
square = cmds.curve(degree=1, point=[(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], name='sq')
hs.curve_edit(mode='close', nodes=[square])
check('curve-close', cmds.getAttr(cmds.listRelatives(square, shapes=True, fullPath=True)[0] + '.form') != 0)
hs.curve_edit(mode='to_polygon', nodes=[square])
check('curve-to-polygon', cmds.objExists('sq_poly') and faces('sq_poly') == 1)
cmds.undo()
check('curve-to-polygon-undo', not cmds.objExists('sq_poly'))
line = cmds.curve(degree=1, point=[(0, 0, 0), (2, 0, 0), (2, 0, 2)], name='ln')
hs.curve_bevel(offset=0.5, segments=4, nodes=[line])
check('curve-bevel-cvs', len(cmds.ls(line + '.cv[*]', flatten=True)) == 7)
cmds.undo()
check('curve-bevel-undo', len(cmds.ls(line + '.cv[*]', flatten=True)) == 3)
hs.curve_edit(mode='double_cvs', nodes=[cmds.circle(name='ci')[0]])
check('curve-double-spans', cmds.getAttr('ciShape.spans') == 16)
rejects('curve-attach-needs-two', ValueError, hs.curve_edit, mode='attach', nodes=[line])
c1 = cmds.curve(degree=1, point=[(-2, 0, 0), (2, 0, 0)])
c2 = cmds.curve(degree=1, point=[(0, 0, -2), (0, 0, 2)])
hs.curve_edit(mode='intersect', nodes=[c1, c2])
check('curve-intersect-pieces', len(cmds.ls(type='nurbsCurve')) >= 6)
new()
a = cube('a')
ring = cmds.circle(normal=(0, 1, 0), radius=1, name='ring')[0]
hs.curve_slice(axis='y', nodes=[a, ring])
check('curve-slice-pieces', cmds.objExists('a_outside') and cmds.objExists('a_inside'))
cmds.undo()
check('curve-slice-undo', cmds.objExists('a') and not cmds.objExists('a_inside'))
open_curve = cmds.curve(degree=1, point=[(-3, 0, 0), (3, 0, 0)])
rejects('curve-slice-open-curve', ValueError, hs.curve_slice, nodes=[a, open_curve])

# ---------------------------------------------------------------- cutter stack
new()
base = cube('base')
stack = hc.setup_cutter_stack(nodes=[base])
result = stack.details[0]['result']
check('stack-result-matches-base', faces(result) == 6 and not cmds.getAttr(base + '.visibility'))
rejects('stack-twice-rejected', ValueError, hc.setup_cutter_stack, nodes=[base])
pole = cube('pole', size=1.0)
cmds.scale(1, 6, 1, pole)
hc.add_cutters(operation='subtract', nodes=[result, pole])
cut_faces = faces(result)
check('stack-subtract', cut_faces > 6)
cmds.undo()
check('stack-subtract-undo', faces(result) == 6)
pole = cmds.ls('pole', long=True)[0]
hc.add_cutters(operation='subtract', nodes=[result, pole])
pole = cmds.ls('pole', long=True)[0]
cmds.move(1, 0, 0, pole, relative=True)
check('stack-live-after-move', faces(result) > 6)
bump = cube('bump', size=1.0)
cmds.move(0, 2.4, 0, bump)
hc.add_cutters(operation='union', nodes=[result, bump])
check('stack-union-grows', bbox(result)[4] > 2.5)
hc.add_cutters(operation='cut', nodes=[result])
check('stack-box-cutter-created', len(hc.stack_cutters(base)) == 3)
box_cutter = [c for c, op, _, _ in hc.stack_cutters(base) if op == 'cut'][0]
hc.add_cutters(operation='detach', nodes=[result, box_cutter])
check('stack-detach', len(hc.stack_cutters(base)) == 2)
hc.add_cutters(operation='union', nodes=[result, cmds.ls('pole', long=True)[0]])
check('stack-change-operation', sorted(op for _, op, _, _ in hc.stack_cutters(base)) == ['union', 'union'])
cmds.undo()
check('stack-change-undo', sorted(op for _, op, _, _ in hc.stack_cutters(base)) == ['subtract', 'union'])
rejects('stack-add-without-stack', ValueError, hc.add_cutters, nodes=[cube('lonely'), cube('other')])

hc.cutter_display(mode='hide', nodes=[result])
check('display-hide', not any(cmds.getAttr(c + '.visibility') for c, _, _, _ in hc.stack_cutters(base)))
cmds.undo()
check('display-undo', all(cmds.getAttr(c + '.visibility') for c, _, _, _ in hc.stack_cutters(base)))
hc.cutter_display(mode='box', nodes=[result])
rejects('display-no-cutters', ValueError, hc.cutter_display, nodes=[cube('free')])

pole = cmds.ls('pole', long=True)[0]
before = faces(result)
hc.cutter_array(mode='linear', count=3, axis='z', spacing=1.5, nodes=[pole])
check('array-linear-connected', len(hc.stack_cutters(base)) == 4 and faces(result) > before)
cmds.undo()
check('array-undo', len(hc.stack_cutters(base)) == 2 and faces(result) == before)
hc.cutter_array(mode='radial', count=4, axis='y', instance=False, nodes=[pole])
check('array-radial', len(hc.stack_cutters(base)) == 5 and len({tuple(round(v, 3) for v in cmds.xform(c, query=True, worldSpace=True, translation=True)) for c, _, _, _ in hc.stack_cutters(base) if 'pole' in c}) == 4)
cmds.undo()
rejects('array-bad-count', ValueError, hc.cutter_array, count=1, nodes=[pole])

bump = cmds.ls('bump', long=True)[0]
cmds.move(1, 0, 0, bump, relative=True)
hc.mirror_cutters(axis='x', nodes=[bump])
mirrored = [c for c, op, _, _ in hc.stack_cutters(base) if c != bump and op == 'union' and 'bump' in c]
check('mirror-cutter-copy', len(mirrored) == 1 and abs(bbox(mirrored[0])[0] + bbox(bump)[3]) < 1e-4)
cmds.undo()
rejects('mirror-cutter-not-in-stack', ValueError, hc.mirror_cutters, nodes=[cube('loose')])

shape_faces = faces(result)
hc.bake_cutters(mode='all', nodes=[result])
check('bake-base-has-result', faces(base) == shape_faces and not hc.stack_cutters(base))
check('bake-result-unchanged', faces(result) == shape_faces)
cmds.undo()
check('bake-undo', faces(base) == 6 and len(hc.stack_cutters(base)) == 2)
hc.bake_cutters(mode='except_selected', nodes=[result, cmds.ls('pole', long=True)[0]])
check('bake-keeps-selected-live', [op for _, op, _, _ in hc.stack_cutters(base)] == ['subtract'])
cmds.undo()
hc.bake_cutters(mode='finalize', nodes=[result])
check('bake-finalize', cmds.objExists('base_done') and faces('base_done') == shape_faces)
rejects('bake-except-needs-cutters', ValueError, hc.bake_cutters, mode='except_selected', nodes=[result])

# ---------------------------------------------------------------- loops
new()
plane = cmds.polyPlane(width=10, height=10, subdivisionsX=10, subdivisionsY=10, name='pl', constructionHistory=False)[0]
plane = cmds.ls(plane, long=True)[0]
row = [e for e in cmds.ls(cmds.polySelect(plane, edgeLoop=10, asSelectString=True, noSelection=True), flatten=True)]
cmds.xform(plane + '.vtx[13]', relative=True, translation=(0.3, 0.5, 0))
hl.shape_edge_loops(mode='straight', nodes=row)
ys = [cmds.xform(v, query=True, worldSpace=True, translation=True)[1] for v in cmds.ls(cmds.polyListComponentConversion(row, toVertex=True), flatten=True)]
check('loop-straight', max(abs(y) for y in ys) < 1e-5)
cmds.undo()
check('loop-straight-undo', abs(cmds.xform(plane + '.vtx[13]', query=True, translation=True, worldSpace=True)[1] - 0.5) < 1e-6)
hl.shape_edge_loops(mode='space', nodes=row)
xs = sorted(cmds.xform(v, query=True, worldSpace=True, translation=True)[0] for v in cmds.ls(cmds.polyListComponentConversion(row, toVertex=True), flatten=True))
gaps = [b - a for a, b in zip(xs, xs[1:])]
check('loop-space-even', max(gaps) - min(gaps) < 0.05)
cmds.undo()
rejects('loop-needs-edges', ValueError, hl.shape_edge_loops, mode='space', nodes=[plane])
ring_faces = [f'{plane}.f[{i}]' for i in (44, 45, 54, 55)]
hl.shape_edge_loops(mode='disc', nodes=ring_faces)
border_v = cmds.ls(cmds.polyListComponentConversion(cmds.polyListComponentConversion(ring_faces, toEdge=True, border=True), toVertex=True), flatten=True)
bp = [cmds.xform(v, query=True, worldSpace=True, translation=True) for v in border_v]
bx, bz = sum(p[0] for p in bp) / len(bp), sum(p[2] for p in bp) / len(bp)
br = [((p[0] - bx) ** 2 + (p[2] - bz) ** 2) ** .5 for p in bp]
check('loop-disc', len(bp) == 8 and max(br) - min(br) < 1e-4)
cmds.undo()
cmds.xform(plane + '.vtx[60]', relative=True, translation=(0, 0.5, 0))
hl.shape_edge_loops(mode='planar', nodes=ring_faces)
check('loop-planar', cmds.xform(plane + '.vtx[60]', query=True, translation=True, worldSpace=True)[1] < 0.45)
cyl = cmds.polyCylinder(subdivisionsAxis=12, name='cyl', constructionHistory=False)[0]
cmds.xform(cyl + '.vtx[0]', relative=True, translation=(0.4, 0, 0))
loop = cmds.ls(cmds.polySelect(cyl, edgeLoop=0, asSelectString=True, noSelection=True), flatten=True)
hl.shape_edge_loops(mode='circle', nodes=loop)
pts = [cmds.xform(v, query=True, worldSpace=True, translation=True) for v in cmds.ls(cmds.polyListComponentConversion(loop, toVertex=True), flatten=True)]
cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[2] for p in pts) / len(pts)
radii = [((p[0] - cx) ** 2 + (p[2] - cz) ** 2) ** .5 for p in pts]
check('loop-circle', max(radii) - min(radii) < 1e-4)

new()
prof = cmds.polyPlane(width=4, height=4, subdivisionsX=4, subdivisionsY=1, name='prof', constructionHistory=False)[0]
for i, z in ((1, 0.0), (2, 0.0), (3, 0.0)):
    pass
bottom = cmds.ls(cmds.polySelect(prof, edgeBorder=0, asSelectString=True, noSelection=True), flatten=True)
edges = [e for e in cmds.ls(prof + '.e[*]', flatten=True)
         if all(abs(cmds.xform(v, query=True, worldSpace=True, translation=True)[2] - 2) < 1e-6
                for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True))]
for vtx, offset in ((1, 0.6), (2, 0.8), (3, 0.6)):
    cmds.xform(f'{prof}.vtx[{vtx}]', relative=True, translation=(0, offset, 0))
before = cmds.xform(prof + '.vtx[2]', query=True, worldSpace=True, translation=True)
check('profile-edge-count', len(edges) == 4)
hl.adjust_bevel_profile(amount=0.5, nodes=edges)
after = cmds.xform(prof + '.vtx[2]', query=True, worldSpace=True, translation=True)
check('profile-moved', any(abs(a - b) > 1e-4 for a, b in zip(before, after)))
cmds.undo()
check('profile-undo', all(abs(a - b) < 1e-6 for a, b in zip(before, cmds.xform(prof + '.vtx[2]', query=True, worldSpace=True, translation=True))))
rejects('profile-short-chain', ValueError, hl.adjust_bevel_profile, nodes=[edges[0]])

new()
a = cube('a', size=2.0)
edges_before = cmds.polyEvaluate(a, edge=True)
hl.smart_connect(nodes=[a + '.vtx[0]', a + '.vtx[3]'])
check('connect-vertices', cmds.polyEvaluate(a, edge=True) == edges_before + 1)
cmds.undo()
check('connect-undo', cmds.polyEvaluate(a, edge=True) == edges_before)
hl.smart_connect(nodes=[a + '.e[0]', a + '.e[1]'])
check('connect-edges', cmds.polyEvaluate(a, edge=True) > edges_before)
cmds.undo()
hl.smart_connect(nodes=[a + '.e[0]'])
check('connect-split-edge', cmds.polyEvaluate(a, vertex=True) == 9)
cmds.undo()
rejects('connect-one-vertex', ValueError, hl.smart_connect, nodes=[a + '.vtx[0]'])
hl.smart_remove(nodes=[a + '.e[0]'])
check('remove-collapse', cmds.polyEvaluate(a, vertex=True) == 7)
cmds.undo()
hl.smart_remove(nodes=[a + '.f[0]'])
check('remove-face-merge', cmds.polyEvaluate(a, vertex=True) == 5)
cmds.undo()
check('remove-undo', cmds.polyEvaluate(a, vertex=True) == 8)
rejects('remove-object-rejected', ValueError, hl.smart_remove, nodes=[a])

new()
a = cube('a')
b = cube('b')
cmds.move(5, 0, 0, b)
grp = cmds.group(a, name='grp')
a = cmds.ls('a', long=True)[0]
hl.combine_detach(mode='combine', nodes=[a, b])
merged = cmds.ls('a', long=True)
check('combine-name-parent', merged == ['|grp|a'] and faces('|grp|a') == 12 and not cmds.objExists('b'))
cmds.undo()
check('combine-undo', cmds.objExists('b'))
copy = hl.combine_detach(mode='detach', nodes=['|grp|a.f[0]', '|grp|a.f[1]']).changed[1]
check('detach', faces('|grp|a') == 4 and faces(copy) == 2)
cmds.undo()
rejects('detach-all-faces', ValueError, hl.combine_detach, mode='detach', nodes=['|grp|a.f[0:5]'])

new()
a = cube('a', size=2.0)
cmds.move(3, 4, 5, a)
hl.quick_pivot(mode='bottom', nodes=[a])
check('pivot-bottom', [round(v, 5) for v in cmds.xform(a, query=True, worldSpace=True, rotatePivot=True)] == [3, 3, 5])
cmds.undo()
hl.quick_pivot(mode='unfreeze', nodes=[a])
check('pivot-unfreeze', [round(v, 5) for v in cmds.getAttr(a + '.translate')[0]] == [3, 4, 5])
cmds.undo()
check('pivot-undo', [round(v, 5) for v in cmds.getAttr(a + '.translate')[0]] == [3, 4, 5])
hl.quick_pivot(mode='origin', nodes=[a])
check('pivot-origin', [round(v, 5) for v in cmds.xform(a, query=True, worldSpace=True, rotatePivot=True)] == [0, 0, 0])
rejects('pivot-bad-mode', ValueError, hl.quick_pivot, mode='bogus', nodes=[a])

# ---------------------------------------------------------------- slit
new()
plane = cmds.polyPlane(width=10, height=10, subdivisionsX=10, subdivisionsY=10, name='pl', constructionHistory=False)[0]
v0, e0 = cmds.polyEvaluate(plane, vertex=True), cmds.polyEvaluate(plane, edge=True)
sl.slit_edges(points='-3.3 0 0.3; 3.3 0 0.3', nodes=[plane])
check('slit-split', cmds.polyEvaluate(plane, vertex=True) > v0)
cmds.undo()
check('slit-undo', cmds.polyEvaluate(plane, vertex=True) == v0)
sl.slit_edges(points='-3.3 0 0.3; 0 0 1.3; 3.3 0 0.3', gap=0.2, nodes=[plane])
border = cmds.ls(cmds.polyListComponentConversion(plane + '.e[*]', toEdge=True, border=True), flatten=True)
check('slit-gap-opens', len(border) > 40)
rejects('slit-one-point', ValueError, sl.slit_edges, points='0 0 0', nodes=[plane])
rejects('slit-tool-batch', RuntimeError, sl.slit_draw_tool, nodes=[plane])
check('slit-parse', sl.parse_points('1 2 3; 4,5,6') == [(1.0, 2.0, 3.0), (4.0, 5.0, 6.0)])

(ROOT/'reports/validation/batch032-hard-surface.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
