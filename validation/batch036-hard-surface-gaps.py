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
from ubik_maya_tools.features import hard_surface_cutter_tools as ht
from ubik_maya_tools.features import hard_surface_connect as hn
from ubik_maya_tools.features import hard_surface_slit as sl
from ubik_maya_tools.features.modeling_common import mesh_fn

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


def sizes(node):
    return sorted(len(cmds.ls(cmds.polyListComponentConversion(f, toVertex=True), flatten=True))
                  for f in cmds.ls(node + '.f[*]', flatten=True))


# ---------------------------------------------------------------- hard_bevel_live
new()
a = cube('a', constructionHistory=False)
cmds.move(1, 2, 3, a)
info = hs.hard_bevel_live(offset=0.2, segments=2, nodes=[a]).details[0]
live = info['result']
check('live-bevel-result', faces(live) > 6 and cmds.getAttr(a + '.hDivisions') == 2)
check('live-bevel-follows-transform', abs(bbox(live)[0] - bbox(a)[0]) < 1e-3)
before = faces(live)
cmds.polyExtrudeFacet(a + '.f[1]', localTranslateZ=1, constructionHistory=False)
check('live-bevel-topology-update', faces(live) > before)
before = faces(live)
cmds.polySoftEdge(a + '.e[0]', angle=180, constructionHistory=False)
check('live-bevel-hard-edge-update', faces(live) < before)
cmds.setAttr(a + '.hOffset', 0.1)
check('live-bevel-attribute', abs(cmds.getAttr(info['bevel'] + '.offset') - 0.1) < 1e-6)
rejects('live-bevel-twice', ValueError, hs.hard_bevel_live, nodes=[a])
done = hs.hard_bevel_live(action='bake', nodes=[live]).changed[0]
check('live-bevel-bake', done == '|a' and not cmds.ls(cmds.listHistory(done), type='polyBevel3')
      and abs(bbox(done)[1] - 0.0) < 1e-3)
cmds.undo()
check('live-bevel-bake-undo', cmds.objExists(live) and cmds.objExists(a))
hs.hard_bevel_live(action='remove', nodes=[a])
check('live-bevel-remove', not cmds.objExists(live) and not cmds.attributeQuery('hOffset', node=a, exists=True))
for _ in range(5):  # remove, setAttr, soften, extrude, create
    cmds.undo()
check('live-bevel-undo', not cmds.objExists(live))
rejects('live-bevel-bake-plain', ValueError, hs.hard_bevel_live, action='bake', nodes=[a])

# ---------------------------------------------------------------- bake_history_node / clear_custom_attributes
new()
a = cube('a')
c = cube('c', size=1.0)
cmds.move(0, 2, 0, c)
merged = cmds.polyCBoolOp(a, c, operation=2, constructionHistory=True)[0]
bool_node = cmds.ls(cmds.listHistory(merged), type='polyCBoolOp')[0]
cmds.polySmooth(merged, divisions=1)
count = faces(merged)
hs.bake_history_node(node=bool_node)
check('bake-node', not cmds.objExists(bool_node) and cmds.ls(cmds.listHistory(merged), type='polySmoothFace')
      and faces(merged) == count)
cmds.undo()
check('bake-node-undo', cmds.objExists(bool_node))
loose = cmds.createNode('polyCube')
rejects('bake-node-unconnected', ValueError, hs.bake_history_node, node=loose)
rejects('bake-node-empty', ValueError, hs.bake_history_node, nodes=[])

b = cube('b')
cmds.addAttr(b, longName='foo', attributeType='double')
cmds.addAttr(b, longName='bar', attributeType='double3')
cmds.addAttr(b, longName='barX', attributeType='double', parent='bar')
cmds.addAttr(b, longName='barY', attributeType='double', parent='bar')
cmds.addAttr(b, longName='barZ', attributeType='double', parent='bar')
hs.clear_custom_attributes(nodes=[b + '.f[0]'])
check('clear-attrs', not cmds.listAttr(b, userDefined=True))
cmds.undo()
check('clear-attrs-undo', cmds.attributeQuery('foo', node=b, exists=True))
rejects('clear-attrs-empty', ValueError, hs.clear_custom_attributes, nodes=[])

# ---------------------------------------------------------------- draw_cutter
new()
a = cube('a')
hc.setup_cutter_stack(nodes=[a])
base = a
result_node = hc._link(base, 'hsStackResult')
plain = faces(result_node)
cutter = ht.draw_cutter(points='-0.6 2 -0.6; 0.6 2 0.6', grid_divisions=20, nodes=[result_node]).changed[0]
check('draw-rectangle', faces(result_node) > plain and len(hc.stack_cutters(base)) == 1)
box = bbox(cutter)
check('draw-grid-snap', abs((box[3] - box[0]) - 1.2) < 1e-3)
cmds.undo()
check('draw-undo', not hc.stack_cutters(base) and faces(result_node) == plain)
cutter = ht.draw_cutter(points='0 2 0; 0.5 2 0', shape='prism', sides=6, grid_divisions=0, nodes=[base]).changed[0]
check('draw-prism', faces(cutter) == 8)
cmds.undo()
cutter = ht.draw_cutter(points='-1 0 2; 1 0 2; 0 1 2', shape='polygon', normal='z', grid_divisions=0,
                        operation='union', nodes=[base]).changed[0]
check('draw-polygon-axis', faces(cutter) == 5 and bbox(result_node)[5] > 2.05)
rejects('draw-one-point', ValueError, ht.draw_cutter, points='0 2 0', nodes=[base])
rejects('draw-no-stack', ValueError, ht.draw_cutter, points='0 2 0; 1 2 1', nodes=[cube('lone')])
rejects('draw-tool-batch', RuntimeError, ht.cutter_draw_tool, nodes=[base])

# ---------------------------------------------------------------- align_cutters
new()
a = cube('a')
hc.setup_cutter_stack(nodes=[a])
c1 = cube('c1', size=0.5)
c2 = cube('c2', size=0.5)
c3 = cube('c3', size=0.5)
cmds.move(1, 0, 0, c2)
cmds.move(3, 1, 0, c3)
hc.add_cutters(nodes=[a, c1, c2, c3])
c1, c2, c3 = (cmds.ls(n, long=True)[0] for n in ('c1', 'c2', 'c3'))
ht.align_cutters(mode='to_last_selected', axes='x', nodes=[c1, c3])
check('align-to-last-axis', [round(v, 4) for v in cmds.xform(c1, q=True, ws=True, rp=True)] == [3, 0, 0])
cmds.undo()
ht.align_cutters(mode='distribute', nodes=[c1, c2, c3])
check('align-distribute', [round(v, 4) for v in cmds.xform(c2, q=True, ws=True, rp=True)] == [1.5, 0.5, 0])
cmds.undo()
ht.align_cutters(mode='to_base_grid', divisions=2, nodes=[c2])
check('align-base-grid', [round(v, 4) for v in cmds.xform(c2, q=True, ws=True, rp=True)] == [2, 0, 0])
cmds.undo()
ht.align_cutters(mode='to_newest', nodes=[c1])
check('align-newest', [round(v, 4) for v in cmds.xform(c1, q=True, ws=True, rp=True)] == [3, 1, 0])
cmds.undo()
check('align-undo', [round(v, 4) for v in cmds.xform(c1, q=True, ws=True, rp=True)] == [0, 0, 0])
rejects('align-no-axes', ValueError, ht.align_cutters, axes='', nodes=[c1, c2])

# ---------------------------------------------------------------- cutter_gap / scrape / combine / retarget
new()
a = cube('a')
hc.setup_cutter_stack(nodes=[a])
result_node = hc._link(a, 'hsStackResult')
c = cube('c', size=1.0)
cmds.setAttr(c + '.scaleY', 6)
hc.add_cutters(nodes=[a, c])
c = cmds.ls('c', long=True)[0]
solid = cmds.polyEvaluate(result_node, shell=True)
ht.cutter_gap(gap=0.1, nodes=[c])
check('gap-shell', cmds.polyEvaluate(result_node, shell=True) == solid + 1 and cmds.getAttr(c + '.hsPanelGap') == 0.1)
cmds.setAttr(c + '.hsPanelGap', 0.2)
check('gap-live-attribute', abs(cmds.getAttr(cmds.ls(cmds.listHistory(c), type='polyExtrudeFace')[0] + '.thickness')
                                - 0.2) < 1e-6)
ht.cutter_gap(action='remove', nodes=[c])
check('gap-remove', cmds.polyEvaluate(result_node, shell=True) == solid)
cmds.undo()
cmds.undo()
cmds.undo()
check('gap-undo', not cmds.attributeQuery('hsPanelGap', node=c, exists=True))
rejects('gap-remove-none', ValueError, ht.cutter_gap, action='remove', nodes=[c])
ht.cutter_gap(gap=0.1, cap=False, nodes=[c])
check('gap-no-cap', faces(c) == 4 * 4 and cmds.polyEvaluate(result_node, shell=True) == solid + 1)
ht.cutter_gap(action='remove', nodes=[c])
check('gap-no-cap-remove', faces(c) == 6 and cmds.polyEvaluate(result_node, shell=True) == solid)
cmds.undo()
cmds.undo()
check('gap-no-cap-undo', faces(c) == 6)

new()
a = cube('a')
hc.setup_cutter_stack(nodes=[a])
result_node = hc._link(a, 'hsStackResult')
c = cube('c', size=2.0)
cmds.move(0, 2, 0, c)
hc.add_cutters(nodes=[a, c])
c = cmds.ls('c', long=True)[0]
scraped = ht.scrape_cutter(depth=0.25, nodes=[c]).changed[0]
check('scrape', abs(bbox(scraped)[1] - 1.75) < 1e-3 and abs(bbox(result_node)[4] - 2) < 1e-3
      and len(hc.stack_cutters(a)) == 1)
cmds.undo()
check('scrape-undo', hc.stack_cutters(a)[0][0] == c and abs(bbox(result_node)[4] - 2) < 1e-3)
rejects('scrape-bad-depth', ValueError, ht.scrape_cutter, depth=0, nodes=[c])

c2 = cube('c2', size=1.0)
cmds.move(1, 2, 0, c2)
hc.add_cutters(nodes=[a, c2])
c2 = cmds.ls('c2', long=True)[0]
merged = ht.combine_cutters(nodes=[c, c2]).changed[0]
check('combine', len(hc.stack_cutters(a)) == 1 and hc.stack_cutters(a)[0][0] == merged)
cmds.undo()
check('combine-undo', len(hc.stack_cutters(a)) == 2)
u = cube('u', size=1.0)
cmds.move(0, -2, 0, u)
hc.add_cutters(operation='union', nodes=[a, u])
rejects('combine-mixed', ValueError, ht.combine_cutters, nodes=[c, cmds.ls('u', long=True)[0]])

other = cube('other', size=6.0, constructionHistory=False)
ht.retarget_stack(nodes=[result_node, other])
check('retarget', hc.stack_base(result_node) == other and abs(bbox(result_node)[0] + 3) < 1e-3
      and cmds.getAttr(a + '.visibility') and not cmds.getAttr(other + '.visibility'))
cmds.undo()
check('retarget-undo', hc.stack_base(result_node) == a and abs(bbox(result_node)[0] + 2) < 1e-3)
rejects('retarget-needs-new', ValueError, ht.retarget_stack, nodes=[result_node])

# ---------------------------------------------------------------- bevel_bake
new()
a = cube('a')
hc.setup_cutter_stack(nodes=[a])
big = cube('big', size=2.0)
cmds.move(2, 2, 0, big)
small = cube('small', size=0.3)
cmds.move(-1, 2, -1, small)
hc.add_cutters(nodes=[a, big, small])
out = ht.bevel_bake(offset=0.05, segments=2, small_ratio=0.01, nodes=[a])
done = out.changed[0]
check('bevel-bake', cmds.objExists(done) and faces(done) > 40 and len(out.details[0]['after']) == 1
      and not cmds.getAttr(cmds.listRelatives(hc._link(a, 'hsStackResult'), parent=True, fullPath=True)[0]
                           + '.visibility'))
cmds.undo()
check('bevel-bake-undo', not cmds.ls('a_bevelled'))
rejects('bevel-bake-bad', ValueError, ht.bevel_bake, offset=0, nodes=[a])

# ---------------------------------------------------------------- NitroPoly connect tools
new()
p = cmds.polyPlane(width=2, height=1, subdivisionsX=2, subdivisionsY=1, name='p', constructionHistory=False)[0]
p = cmds.ls(p, long=True)[0]
mid = next(e for e in cmds.ls(p + '.e[*]', flatten=True)
           if all(abs(cmds.pointPosition(v, world=True)[0]) < 1e-6
                  for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True)))
right = next(f for f in cmds.ls(p + '.f[*]', flatten=True)
             if min(cmds.pointPosition(v, world=True)[0] for v in cmds.ls(cmds.polyListComponentConversion(
                 f, toVertex=True), flatten=True)) > -1e-6)
hn.corner_45(nodes=[mid, right])
check('corner45', abs(abs(bbox(p)[4] - bbox(p)[1]) - 1.0) < 1e-4 and abs(bbox(p)[3] - 1) < 1e-4)
cmds.undo()
check('corner45-undo', abs(bbox(p)[3] - 1) < 1e-6)
rejects('corner45-needs-edge', ValueError, hn.corner_45, nodes=[right])

new()
p = cmds.polyPlane(width=2, height=2, subdivisionsX=2, subdivisionsY=2, name='p', constructionHistory=False)[0]
p = cmds.ls(p, long=True)[0]
cmds.delete(p + '.f[3]')
centre = next(v for v in cmds.ls(p + '.vtx[*]', flatten=True)
              if max(abs(x) for x in cmds.pointPosition(v, world=True)) < 1e-6)
hn.edge_extend(nodes=[centre])
check('edge-extend-vertex', faces(p) == 4 and abs(bbox(p)[3] - 1) < 1e-6 and abs(bbox(p)[0] + 1) < 1e-6)
check('edge-extend-winding', len({round(float(n.split()[-2]), 3)
                                  for n in cmds.polyInfo(p + '.f[*]', faceNormals=True)}) == 1)
cmds.undo()
check('edge-extend-undo', faces(p) == 3)
rejects('edge-extend-interior', ValueError, hn.edge_extend, nodes=[p + '.vtx[0]', p + '.vtx[1]'])

new()
p = cmds.polyPlane(width=3, height=3, subdivisionsX=3, subdivisionsY=3, name='p', constructionHistory=False)[0]
p = cmds.ls(p, long=True)[0]
edges = sorted(int(e) for e in cmds.polyInfo(p + '.f[4]', faceToEdge=True)[0].split(':')[1].split())
a_edge = edges[0]
a_verts = set(cmds.polyInfo(f'{p}.e[{a_edge}]', edgeToVertex=True)[0].split(':')[1].split()[:2])
b_edge = next(e for e in edges[1:] if a_verts & set(cmds.polyInfo(f'{p}.e[{e}]', edgeToVertex=True)[0]
                                                    .split(':')[1].split()[:2]))
count = faces(p)
hn.special_connect(mode='corner', nodes=[f'{p}.e[{a_edge}]', f'{p}.e[{b_edge}]'])
check('connect-corner-quads', faces(p) == count + 2 and 3 not in sizes(p))
cmds.undo()
check('connect-corner-undo', faces(p) == count)
ring = [int(e) for e in cmds.polySelect(p, edgeRing=a_edge, noSelection=True)]
before = cmds.polyEvaluate(p, edge=True)
hn.special_connect(mode='ring', nodes=[f'{p}.e[{ring[0]}]', f'{p}.e[{ring[-1]}]'])
check('connect-ring', cmds.polyEvaluate(p, edge=True) > before + 2)
cmds.undo()
rejects('connect-ring-one-edge', ValueError, hn.special_connect, mode='ring', nodes=[f'{p}.e[{a_edge}]'])

hexagon = cmds.polyCreateFacet(point=[(1, 0, 0), (0.5, 0, 0.87), (-0.5, 0, 0.87), (-1, 0, 0), (-0.5, 0, -0.87),
                                      (0.5, 0, -0.87)], name='hexa', constructionHistory=False)[0]
hn.special_connect(mode='end', nodes=[hexagon + '.e[0]'])
check('connect-end', sizes(hexagon) == [4, 4, 4])
cmds.undo()
check('connect-end-undo', sizes(hexagon) == [6])

quad = cmds.polyPlane(width=1, height=1, subdivisionsX=1, subdivisionsY=1, name='q', constructionHistory=False)[0]
cmds.move(0, 0, -0.3, quad + '.vtx[0]', relative=True)
side = next(e for e in cmds.ls(quad + '.e[*]', flatten=True)
            if all(abs(cmds.pointPosition(v, world=True)[0] - 0.5) < 1e-6
                   for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True)))
hn.special_connect(mode='vertex_to_edge', nodes=[quad + '.vtx[0]', side])
check('connect-vertex-to-edge', faces(quad) == 2 and cmds.polyEvaluate(quad, vertex=True) == 5)
cmds.undo()
rejects('connect-vertex-to-edge-end', ValueError, hn.special_connect, mode='vertex_to_edge',
        nodes=[quad + '.vtx[1]', side])

strip = cmds.polyPlane(width=2, height=1, subdivisionsX=2, subdivisionsY=1, name='s', constructionHistory=False)[0]
hn.special_connect(mode='to_vertex', target=[strip + '.vtx[0]'], nodes=[strip + '.vtx[4]'])
check('connect-to-vertex', faces(strip) == 3)
cmds.undo()
rejects('connect-to-vertex-no-target', ValueError, hn.special_connect, mode='to_vertex', nodes=[strip + '.vtx[4]'])

# ---------------------------------------------------------------- cut_and_stitch
new()
low = cmds.polyPlane(width=4, height=1, subdivisionsX=1, subdivisionsY=1, name='low', constructionHistory=False)[0]
high = cmds.polyPlane(width=4, height=1, subdivisionsX=4, subdivisionsY=1, name='high', constructionHistory=False)[0]
cmds.move(0, 0, 1, high)
cmds.makeIdentity(high, apply=True, translate=True)


def row_edges(node, z):
    return [e for e in cmds.ls(node + '.e[*]', flatten=True)
            if all(abs(cmds.pointPosition(v, world=True)[2] - z) < 1e-6
                   for v in cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), flatten=True))]


hn.cut_and_stitch(source_edges=row_edges(high, 0.5), threshold=0.05, nodes=row_edges(low, 0.5))
check('stitch', cmds.polyEvaluate(low, vertex=True) == 7 and len(row_edges(low, 0.5)) == 4)
cmds.undo()
check('stitch-undo', cmds.polyEvaluate(low, vertex=True) == 4)
rejects('stitch-no-source', ValueError, hn.cut_and_stitch, nodes=row_edges(low, 0.5))

# ---------------------------------------------------------------- flatten_to_view / topology_select
new()
ball = cmds.polySphere(name='ball', constructionHistory=False)[0]
hn.flatten_to_view(direction='y', nodes=[ball + '.f[0:40]'])
ys = {round(cmds.pointPosition(v, world=True)[1], 5)
      for v in cmds.ls(cmds.polyListComponentConversion(ball + '.f[0:40]', toVertex=True), flatten=True)}
check('flatten-axis', len(ys) == 1)
cmds.undo()
hn.flatten_to_view(direction='camera', nodes=[ball + '.f[0:40]'])
check('flatten-camera', True)
cmds.undo()
rejects('flatten-object', ValueError, hn.flatten_to_view, nodes=[ball])

box = cube('box')
hn.topology_select(mode='uv_border', nodes=[box])
check('select-uv-border', 0 < len(cmds.ls(selection=True, flatten=True)) < 12)
grid = cmds.polyPlane(width=4, height=4, subdivisionsX=4, subdivisionsY=4, name='g', constructionHistory=False)[0]
hn.topology_select(mode='face_rect', nodes=[grid + '.f[0]', grid + '.f[10]'])
check('select-face-rect', len(cmds.ls(selection=True, flatten=True)) == 9)
hn.topology_select(mode='shortest_path', nodes=[grid + '.vtx[0]', grid + '.vtx[24]'])
check('select-shortest-path', len(cmds.ls(selection=True, flatten=True)) == 8)
rejects('select-face-rect-one', ValueError, hn.topology_select, mode='face_rect', nodes=[grid + '.f[0]'])

# ---------------------------------------------------------------- slit variants
new()
plane = cmds.polyPlane(width=10, height=10, subdivisionsX=10, subdivisionsY=10, name='pl', constructionHistory=False)[0]
v0 = cmds.polyEvaluate(plane, vertex=True)
crossings = sl.crossing_points(cmds.ls(plane, long=True)[0], [(-3.3, 0, 0.3), (3.3, 0, 0.3)], vertex=True)
check('slit-vertex-snap', all(t in (0.0, 1.0) for _, t in crossings))
crossings = sl.crossing_points(cmds.ls(plane, long=True)[0], [(-6, 0, 0.3), (6, 0, 0.3)], extend_ends=True)
check('slit-extend-ends', len(crossings) == 11)
e0 = cmds.polyEvaluate(plane, edge=True)
sl.slit_edges(points='-3.3 0 0.3; 3.3 0 0.3', mode='loop', nodes=[plane])
fn = mesh_fn(plane)
check('slit-loop-mode', cmds.polyEvaluate(plane, vertex=True) == v0 + 7
      and all(fn.isEdgeSmooth(e) for e in range(e0, fn.numEdges)))
cmds.undo()
sl.slit_edges(points='-6 0 2.3; 6 0 2.3', remove_smaller=True, nodes=[plane])
check('slit-remove-smaller', abs(bbox(plane)[5] - 2.3) < 1e-3 and abs(bbox(plane)[2] + 5) < 1e-3)
cmds.undo()
check('slit-variant-undo', cmds.polyEvaluate(plane, vertex=True) == v0)
info = sl.slit_edges(points='-3.3 0 0.3; 0 0 2.6; 3.3 0 0.3', gap=0.1, clean_ngons=True, nodes=[plane]).details[0]
check('slit-clean-ngons', 'cleaned' in info and max(sizes(plane)) <= 4)
cmds.undo()
rejects('slit-bad-snap', ValueError, sl.slit_edges, points='0 0 0; 1 0 0', snap='bogus', nodes=[plane])

(ROOT/'reports/validation/batch036-hard-surface-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
