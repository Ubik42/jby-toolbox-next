"""Ari UV tools: edge ratio, gridding, fit, shell transforms, pixel scale, flipped faces, edge texel
density and seam snapping.

Sources (read only; Ari, cgjishu.net, MEL headers state only "Author : Ari" and no license, so all
operations are independent implementations):
AriTools/MST_DATA/scripts/
- AriUVRatio.mel (580 lines): L112-180 AriUVRatioMove keeps the chain's total UV length and gives each
  segment the share of its 3D edge length; L127-134 straight mode snaps the start->end vector to U/V;
  L182-337 chains from many UVs or edges; L359-427 UV loop walk; L429-470 two-UV loop segment;
  L492-558 one UV: both loops, perpendicular axes, then lengths balanced by 3D ratio.
- AriUVGridding.mel (792 lines): L446-530 complete quad faces into axis aligned rectangles,
  L579-723 propagation from one UV and optional bounding-box restore (L713-718).
- AriUVFit.mel (987 lines): L50-97 fit a shell's bounding box to a stored box (U, V or both, uniform,
  offset); L264-342 random choice among stored boxes; L602-671 rotate +-90 keeping the box, flips and
  random rotate/flip per shell.
- AriUVPixelScale.mel (274 lines): L69-158 grow/shrink each shell by N texture pixels with a
  9-position pivot, whole shell or border UVs only.
- AriUVReversSelector.mel (252 lines): L51-198 per face corner turn test; flipped faces have all but
  one corner reversed, twisted faces two or more, "depression" one or more.
- AriUVScaleChecker.mel (1013 lines): L321-512 texel density of the selected edges
  (texture size * UV length / 3D length), L144-319 scale every touched shell to the target density.
- AriUVAdsorption.mel (105 lines) L10-104 and AriUVAdsorptionMove.mel (161 lines) L14-160: move the
  partner UVs (or the whole partner shell, with rotation and scale) onto the selected seam UVs, then
  polyMergeUV -d 0.001.
Batch 035 additions:
- AriUVGridding.mel L446-578, L774-785: "selected UVs only" mode, completing the free corner of quads whose
  other three corners already form a right angle.
- AriUVScaleChecker.mel L144-312 verMode 2-4: scale the mesh piece, the whole mesh or the transform by
  1 / UV factor; L351-369 Invalid Border; L576-588 live SelectionChanged refresh is a one-shot run here.
- AriUVFit.mel L580-601 move shells by a value or fraction; L673-708 SavePlane reference plane export.
- AriSymmetryChecker.mel (1042 lines) UV mode: L490-800 check, centre snap and distance move,
  L330-479 topology walk, L236-328 UV from vertex symmetry.
"""
import math
import random
from collections import defaultdict

from ..host.scene import commands, atomic_undo_group
from .uv_tools import UvResult, _shape, _check_writable, _ranges

EPS = 1e-9


def _fn(shape):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shape)
    return om.MFnMesh(selection.getDagPath(0))


class _UvMesh:
    """Face-vertex UV topology of the current UV set, read once with OpenMaya."""

    def __init__(self, transform, space='world'):
        from maya.api import OpenMaya as om
        self.transform = transform
        self.shape = _shape(transform)
        fn = self.fn = _fn(self.shape)
        self.uv_set = fn.currentUVSetName()
        us, vs = fn.getUVs(self.uv_set)
        self.pos = [(us[i], vs[i]) for i in range(len(us))]
        counts, ids = fn.getAssignedUVs(self.uv_set)
        vcounts, vids = fn.getVertices()
        self.face_uvs, self.face_vtx = [], []
        self.uv_vtx, self.vtx_uvs = {}, defaultdict(set)
        self.uv_faces, self.nbrs = defaultdict(set), defaultdict(set)
        self.edge_faces = defaultdict(list)  # frozenset(uv a, uv b) -> faces
        i = j = 0
        for face, n in enumerate(vcounts):
            verts = list(vids[j:j + n])
            uvs = list(ids[i:i + counts[face]]) if counts[face] == n else None
            j += n
            i += counts[face]
            self.face_vtx.append(verts)
            self.face_uvs.append(uvs)
            if not uvs:
                continue
            for k in range(n):
                a, b = uvs[k], uvs[(k + 1) % n]
                self.uv_vtx[a] = verts[k]
                self.vtx_uvs[verts[k]].add(a)
                self.uv_faces[a].add(face)
                self.nbrs[a].add(b)
                self.nbrs[b].add(a)
                self.edge_faces[frozenset((a, b))].append(face)
        _, shell_ids = fn.getUvShellsIds(self.uv_set)
        self.shell = list(shell_ids)
        self.points = fn.getPoints(om.MSpace.kWorld if space == 'world' else om.MSpace.kObject)

    def shells(self, uvs):
        """{shell id: [uv ids]} for the shells that contain any of uvs."""
        wanted = {self.shell[u] for u in uvs if u in self.uv_vtx}
        result = defaultdict(list)
        for uv in self.uv_vtx:
            if self.shell[uv] in wanted:
                result[self.shell[uv]].append(uv)
        return dict(result)

    def length3d(self, a, b):
        return (self.points[self.uv_vtx[a]] - self.points[self.uv_vtx[b]]).length()

    def border(self, uvs):
        uvs = set(uvs)
        return {u for key, faces in self.edge_faces.items() if len(faces) == 1 for u in key if u in uvs}

    def write(self, positions):
        """Write {uv: (u, v)} with undoable absolute polyEditUV (one polyTweakUV per mesh)."""
        cmds = commands()
        for uv, (u, v) in positions.items():
            old = self.pos[uv]
            if abs(old[0] - u) > 1e-9 or abs(old[1] - v) > 1e-9:
                cmds.polyEditUV(f'{self.shape}.map[{uv}]', u=u, v=v, relative=False, uvSetName=self.uv_set)
                self.pos[uv] = (u, v)


def _uv_components(nodes, masks=None):
    """{transform: set(uv ids)} from components or meshes; masks limits the accepted component types."""
    cmds = commands()
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    if masks:
        items = cmds.filterExpand(items, selectionMask=masks, expand=False, fullPath=True) or []
    if not items:
        return {}
    uvs = cmds.filterExpand(cmds.polyListComponentConversion(items, toUV=True) or [], selectionMask=35,
                            expand=True, fullPath=True) or []
    result = {}
    for item in uvs:
        node, index = item.rsplit('.map[', 1)
        node = cmds.ls(node, long=True)[0]
        if cmds.nodeType(node) == 'mesh':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        result.setdefault(node, set()).add(int(index[:-1]))
    return result


def _meshes(selection, space='world'):
    if not selection:
        raise ValueError('请选择多边形模型的 UV、边或面。')
    meshes = []
    for transform, uvs in selection.items():
        _check_writable(transform)
        _check_writable(_shape(transform))
        meshes.append((_UvMesh(transform, space), uvs))
    return meshes


def _bbox(points):
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return min(us), min(vs), max(us), max(vs)


def _snap_axis(vector):
    """AriUVVecChokkaku (AriUVRatio L23-33): nearest of +U, -U, +V, -V."""
    if abs(vector[0]) < abs(vector[1]):
        return (0.0, 1.0) if vector[1] > 0 else (0.0, -1.0)
    return (1.0, 0.0) if vector[0] > 0 else (-1.0, 0.0)


# ---------------------------------------------------------------- UV loops (AriUVRatio L338-470)

def _next_on_loop(m, base, before):
    around = m.nbrs[base]
    if before not in around or len(around) not in (3, 4):
        return None
    if len(around) == 4 and len(m.uv_faces[base]) != 4:
        return None
    rest = set(around)
    for face in m.uv_faces[base]:
        if before in m.face_uvs[face]:
            rest -= set(m.face_uvs[face])
    return next(iter(rest)) if len(rest) == 1 else None


def _walk(m, start, step):
    """UVs after start in direction start->step, stopping at poles, borders or closure."""
    path, before, base = [step], start, step
    for _ in range(len(m.pos)):
        after = _next_on_loop(m, base, before)
        if after is None or after == start or after in path:
            return path, after == start
        path.append(after)
        before, base = base, after
    return path, False


def _full_loop(m, a, b):
    forward, closed = _walk(m, a, b)
    if closed:
        return [a] + forward, True
    backward, _ = _walk(m, b, a)
    return list(reversed(backward[1:])) + [a] + forward, False


def _loop_segment(m, a, b):
    best = None
    for step in m.nbrs[a]:
        path, _ = _walk(m, a, step)
        if b in path:
            segment = [a] + path[:path.index(b) + 1]
            if best is None or len(segment) < len(best):
                best = segment
    return best


def _chains(m, uvs):
    """Order a set of selected UVs into open chains (AriUVRatio L182-336)."""
    uvs = set(uvs)
    links = {u: m.nbrs[u] & uvs for u in uvs}
    if any(len(v) > 2 for v in links.values()):
        raise ValueError(f'{m.transform}：所选 UV 有分叉，请只选择一条或多条不分叉的 UV 线。')
    chains, seen = [], set()
    for start in sorted(u for u in uvs if len(links[u]) == 1):
        if start in seen:
            continue
        chain, previous = [start], None
        while True:
            seen.add(chain[-1])
            following = [u for u in links[chain[-1]] if u != previous and u not in seen]
            if not following:
                break
            previous = chain[-1]
            chain.append(following[0])
        chains.append(chain)
    if seen != uvs:
        raise ValueError(f'{m.transform}：所选 UV 中有闭合环或孤立 UV，无法确定起点。')
    return chains


def _ratio_chain(m, chain, straight, fixed, axis=None):
    """New positions for a chain; segment lengths follow 3D lengths, total UV length is kept."""
    d3 = [m.length3d(chain[i], chain[i + 1]) for i in range(len(chain) - 1)]
    duv = [math.dist(m.pos[chain[i]], m.pos[chain[i + 1]]) for i in range(len(chain) - 1)]
    total3d, total_uv = sum(d3), sum(duv)
    if total3d < EPS or total_uv < EPS:
        raise ValueError(f'{m.transform}：UV 线或模型边长度为零。')
    start, end = m.pos[chain[0]], m.pos[chain[-1]]
    overall = (end[0] - start[0], end[1] - start[1])
    if straight:
        axis = axis or _snap_axis(overall)
    new = [start]
    for i in range(len(chain) - 1):
        if straight:
            direction = axis
        else:
            a, b = m.pos[chain[i]], m.pos[chain[i + 1]]
            direction = (b[0] - a[0], b[1] - a[1]) if duv[i] > EPS else overall
            norm = math.hypot(*direction) or 1.0
            direction = (direction[0] / norm, direction[1] / norm)
        length = total_uv * d3[i] / total3d
        new.append((new[-1][0] + direction[0] * length, new[-1][1] + direction[1] * length))
    anchor = m.pos[chain[fixed]]
    du, dv = anchor[0] - new[fixed][0], anchor[1] - new[fixed][1]
    return {uv: (p[0] + du, p[1] + dv) for uv, p in zip(chain, new)}, total3d, total_uv


def uv_ratio(nodes=None, straight=True):
    """Space UVs along a line by the ratio of the 3D edge lengths (AriUVRatio)."""
    cmds = commands()
    meshes = _meshes(_uv_components(nodes, masks=[32, 35]))
    plans = []
    for m, uvs in meshes:
        uvs = {u for u in uvs if u in m.uv_vtx}
        if len(uvs) == 1:
            plans.append((m, _cross_plan(m, next(iter(uvs)))))
            continue
        if len(uvs) == 2:
            a, b = sorted(uvs)
            if b in m.nbrs[a]:
                chain, closed = _full_loop(m, a, b)
                if closed:
                    raise ValueError(f'{m.transform}：这条 UV 循环是闭合的，请选择线段两端的 UV。')
            else:
                chain = _loop_segment(m, a, b)
                if not chain:
                    raise ValueError(f'{m.transform}：两个 UV 不在同一条 UV 循环上。')
            chains = [(chain, chain.index(a))]
        else:
            chains = [(chain, 0) for chain in _chains(m, uvs)]
        positions = {}
        for chain, fixed in chains:
            positions.update(_ratio_chain(m, chain, straight, fixed)[0])
        plans.append((m, positions))
    result = UvResult()
    with atomic_undo_group('Ari UV 比例', restore_selection=False):
        for m, positions in plans:
            m.write(positions)
            result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'uvs': len(positions)})
        selected = [f'{m.shape}.map[{a}:{b}]' for m, positions in plans for a, b in _ranges(positions)]
        cmds.select(selected, replace=True)
    result.message = f'已按模型边长比例调整 {sum(d["uvs"] for d in result.details)} 个 UV。'
    return result


def _cross_plan(m, uv):
    """One UV: straighten both loops through it on perpendicular axes (AriUVRatio L492-558)."""
    loops = []
    for step in sorted(m.nbrs[uv]):
        chain, closed = _full_loop(m, uv, step)
        if not closed and len(chain) > 1 and not any(set(chain) == set(c) for c in loops):
            loops.append(chain)
    if not loops:
        raise ValueError(f'{m.transform}：所选 UV 周围没有可用的 UV 循环。')
    loops = loops[:2]
    axes = []
    for chain in loops:
        start, end = m.pos[chain[0]], m.pos[chain[-1]]
        axis = _snap_axis((end[0] - start[0], end[1] - start[1]))
        if axes and abs(axis[0]) == abs(axes[0][0]):
            # 原 L534-537：两条循环吸附到同一轴向时，第二条改用垂直轴。
            vector = (end[0] - start[0], end[1] - start[1])
            axis = (0.0, 1.0 if vector[1] >= 0 else -1.0) if axis[0] else (1.0 if vector[0] >= 0 else -1.0, 0.0)
        axes.append(axis)
    results = [_ratio_chain(m, chain, True, chain.index(uv), axis) for chain, axis in zip(loops, axes)]
    positions = {}
    if len(results) == 2:
        # 原 L550-556：两条循环的 UV 总长按模型长度重新分配。
        total_uv = results[0][2] + results[1][2]
        total3d = results[0][1] + results[1][1]
        centre = m.pos[uv]
        for new, length3d, length_uv in results:
            scale = total_uv * length3d / total3d / length_uv
            positions.update({k: (centre[0] + (p[0] - centre[0]) * scale, centre[1] + (p[1] - centre[1]) * scale)
                              for k, p in new.items()})
    else:
        positions.update(results[0][0])
    return positions


# ---------------------------------------------------------------- gridding (AriUVGridding)

def _grid_coords(m, faces):
    """Integer grid coordinate for each UV of a quad shell, or a reason string."""
    seed = min(faces)
    corners = m.face_uvs[seed]
    coords = dict(zip(corners, ((0, 0), (1, 0), (1, 1), (0, 1))))
    done, queue = {seed}, [seed]
    while queue:
        face = queue.pop()
        fu = m.face_uvs[face]
        for k in range(4):
            a, b, far = fu[k], fu[(k + 1) % 4], fu[(k + 2) % 4]
            step = (coords[b][0] - coords[far][0], coords[b][1] - coords[far][1])
            for other in m.edge_faces[frozenset((a, b))]:
                if other in done:
                    continue
                gu = m.face_uvs[other]
                ia, ib = gu.index(a), gu.index(b)
                c = gu[(ib + 1) % 4] if gu[(ib - 1) % 4] == a else gu[(ib - 1) % 4]
                d = gu[(ia + 1) % 4] if gu[(ia - 1) % 4] == b else gu[(ia - 1) % 4]
                for uv, base in ((c, b), (d, a)):
                    value = (coords[base][0] + step[0], coords[base][1] + step[1])
                    if coords.setdefault(uv, value) != value:
                        return '拓扑不是规则网格（有极点或环绕）'
                done.add(other)
                queue.append(other)
    if done != set(faces):
        return 'UV 壳中的面没有通过边连成一片'
    if len(set(coords.values())) != len(coords):
        return '拓扑不是规则网格（UV 环绕重叠）'
    return coords


def _axis_positions(m, coords, axis, spacing):
    lines = sorted({c[axis] for c in coords.values()})
    lookup = {c: uv for uv, c in coords.items()}
    gaps = {}
    for uv, c in coords.items():
        nxt = (c[0] + 1, c[1]) if axis == 0 else (c[0], c[1] + 1)
        other = lookup.get(nxt)
        if other is None or other not in m.nbrs[uv]:
            continue
        length = m.length3d(uv, other) if spacing == 'world' else math.dist(m.pos[uv], m.pos[other])
        gaps.setdefault(c[axis], []).append(length)
    mean = [sum(v) / len(v) for v in gaps.values()]
    default = sum(mean) / len(mean) if mean else 1.0
    position, result = 0.0, {}
    for line in lines:
        result[line] = position
        values = gaps.get(line)
        position += 1.0 if spacing == 'uniform' else (sum(values) / len(values) if values else default)
    return result


ORIENTATIONS = ((1, 0, 0, 1), (-1, 0, 0, 1), (1, 0, 0, -1), (-1, 0, 0, -1),
                (0, 1, 1, 0), (0, -1, 1, 0), (0, 1, -1, 0), (0, -1, -1, 0))


def _grid_shell(m, uvs, spacing, fit):
    faces = sorted({f for uv in uvs for f in m.uv_faces[uv]})
    if any(len(m.face_uvs[f]) != 4 for f in faces):
        return None, '包含非四边面'
    coords = _grid_coords(m, faces)
    if isinstance(coords, str):
        return None, coords
    xs, ys = _axis_positions(m, coords, 0, spacing), _axis_positions(m, coords, 1, spacing)
    grid = {uv: (xs[c[0]], ys[c[1]]) for uv, c in coords.items()}
    original = {uv: m.pos[uv] for uv in grid}
    oc = (sum(p[0] for p in original.values()) / len(grid), sum(p[1] for p in original.values()) / len(grid))
    gc = (sum(p[0] for p in grid.values()) / len(grid), sum(p[1] for p in grid.values()) / len(grid))
    best = None
    for a, b, c, d in ORIENTATIONS:
        moved = {uv: (a * (p[0] - gc[0]) + b * (p[1] - gc[1]), c * (p[0] - gc[0]) + d * (p[1] - gc[1]))
                 for uv, p in grid.items()}
        dot = sum(moved[uv][0] * (original[uv][0] - oc[0]) + moved[uv][1] * (original[uv][1] - oc[1]) for uv in grid)
        if best is None or dot > best[0]:
            best = (dot, moved)
    moved = best[1]
    u0, v0, u1, v1 = _bbox(list(original.values()))
    g0, h0, g1, h1 = _bbox(list(moved.values()))
    if fit == 'bounds':
        su = (u1 - u0) / (g1 - g0) if g1 - g0 > EPS else 1.0
        sv = (v1 - v0) / (h1 - h0) if h1 - h0 > EPS else 1.0
        return {uv: (u0 + (p[0] - g0) * su, v0 + (p[1] - h0) * sv) for uv, p in moved.items()}, None
    # density：均匀缩放，使网格边的 UV 总长与原来相同。
    edges = [tuple(k) for k in m.edge_faces if all(u in grid for u in k)]
    before = sum(math.dist(original[a], original[b]) for a, b in edges)
    after = sum(math.dist(moved[a], moved[b]) for a, b in edges) or 1.0
    scale = before / after
    centre = ((u0 + u1) / 2, (v0 + v1) / 2)
    return {uv: (centre[0] + (p[0] - (g0 + g1) / 2) * scale, centre[1] + (p[1] - (h0 + h1) / 2) * scale)
            for uv, p in moved.items()}, None


def _complete_selected(m, selected, near=1e-5):
    """Move only the selected UVs: each one that is the last free corner of a quad whose other three
    corners form a right angle goes to the fourth rectangle corner, repeated until nothing changes
    (AriUVGridding L446-530 FaceAlignment, L531-578 loop, L774-785 driver)."""
    free, moved = set(selected), {}
    faces = sorted({f for u in selected for f in m.uv_faces[u] if m.face_uvs[f] and len(m.face_uvs[f]) == 4})
    changed = True
    while changed:
        changed = False
        for face in faces:
            fu = m.face_uvs[face]
            unknown = [u for u in fu if u in free]
            if len(unknown) != 1:
                continue
            k = fu.index(unknown[0])
            prev, this, nxt = (m.pos[fu[(k + i) % 4]] for i in (1, 2, 3))
            target = None
            # 原 L500-511：前一角与本角 U 相同且本角与后一角 V 相同（或反之）时，补全对角。
            if abs(prev[0] - this[0]) <= near and abs(this[1] - nxt[1]) <= near:
                target = (nxt[0], prev[1])
            if abs(prev[1] - this[1]) <= near and abs(this[0] - nxt[0]) <= near:
                target = (prev[0], nxt[1])
            if target is None:
                continue
            moved[unknown[0]] = target
            m.pos[unknown[0]] = target  # 后续面以补全后的位置为准；写入前恢复。
            free.discard(unknown[0])
            changed = True
    return moved, free


def _uv_gridding_selected(nodes):
    cmds = commands()
    meshes = _meshes(_uv_components(nodes, masks=[35]))
    plans, left = [], []
    for m, uvs in meshes:
        uvs = {u for u in uvs if u in m.uv_vtx}
        original = {u: m.pos[u] for u in uvs}
        moved, free = _complete_selected(m, uvs)
        for u, p in original.items():
            m.pos[u] = p
        if moved:
            plans.append((m, moved))
        left += [f'{m.shape}.map[{a}:{b}]' for a, b in _ranges(free)]
    if not plans:
        raise ValueError('所选 UV 所在的四边面中，没有其余三个角已经对齐成直角的面。')
    result = UvResult()
    with atomic_undo_group('Ari UV 网格化（只移动所选 UV）', restore_selection=False):
        for m, positions in plans:
            m.write(positions)
            result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'uvs': len(positions)})
        # 原 L787：最后选中没有移动的 UV。
        cmds.select(left, replace=True) if left else cmds.select(clear=True)
    result.skipped = {'unmoved_uvs': len(cmds.ls(left, flatten=True))} if left else {}
    moved = sum(d['uvs'] for d in result.details)
    result.message = f'已补全 {moved} 个 UV' + (f'，{result.skipped["unmoved_uvs"]} 个无法补全的 UV 已选中。' if left else '。')
    return result


def uv_gridding(nodes=None, spacing='world', fit='density', scope='shell'):
    """Lay out each selected quad UV shell as an axis aligned grid (AriUVGridding)."""
    if spacing not in ('world', 'keep', 'uniform') or fit not in ('density', 'bounds') or \
            scope not in ('shell', 'selected'):
        raise ValueError('请选择有效的间距、尺寸和范围。')
    if scope == 'selected':
        return _uv_gridding_selected(nodes)
    meshes = _meshes(_uv_components(nodes))
    plans, skipped = [], {}
    for m, uvs in meshes:
        for shell, shell_uvs in m.shells(uvs).items():
            positions, reason = _grid_shell(m, shell_uvs, spacing, fit)
            if reason:
                skipped[f'{m.transform} 壳 {shell}'] = reason
            else:
                plans.append((m, shell, positions))
    if not plans:
        raise ValueError('没有可网格化的 UV 壳：' + '；'.join(f'{k} {v}' for k, v in skipped.items()))
    result = UvResult(skipped=skipped)
    with atomic_undo_group('Ari UV 网格化'):
        for m, shell, positions in plans:
            m.write(positions)
            result.details.append({'mesh': m.transform, 'shell': shell, 'uvs': len(positions)})
            if m.transform not in result.changed:
                result.changed.append(m.transform)
    result.message = f'已网格化 {len(plans)} 个 UV 壳，跳过 {len(skipped)} 个。'
    return result


# ---------------------------------------------------------------- fit and shell transforms (AriUVFit)

def _reference_boxes(reference, rect):
    if reference:
        boxes = []
        for transform, uvs in _uv_components(reference).items():
            m = _UvMesh(transform)
            boxes += [_bbox([m.pos[u] for u in shell]) for shell in m.shells(uvs).values()]
        if not boxes:
            raise ValueError('参考 UV 中没有可用的 UV 壳。')
        return boxes
    try:
        values = [float(x) for x in (rect or '').replace(',', ' ').split()]
    except ValueError:
        values = []
    if len(values) != 4 or values[2] <= values[0] or values[3] <= values[1]:
        raise ValueError('参考范围应为 4 个数：U最小 V最小 U最大 V最大，且最大值大于最小值。')
    return [tuple(values)]


def uv_fit(nodes=None, reference=None, rect='0 0 1 1', axis='both', uniform=False, offset_u=0.0,
           offset_v=0.0, pick='order', seed=0):
    """Fit each selected UV shell's bounding box onto a reference box (AriUVFit_Fit L50-97)."""
    if axis not in ('both', 'u', 'v') or pick not in ('order', 'random'):
        raise ValueError('请选择有效的适配轴向和参考选择方式。')
    boxes = _reference_boxes(reference, rect)
    excluded = _uv_components(reference) if reference else {}
    meshes = _meshes(_uv_components(nodes))
    rng = random.Random(seed or None)
    plans, skipped, index = [], {}, 0
    for m, uvs in meshes:
        ref_shells = {m.shell[u] for u in excluded.get(m.transform, ())}
        for shell, shell_uvs in m.shells(uvs).items():
            if shell in ref_shells:
                continue
            box = rng.choice(boxes) if pick == 'random' else boxes[index % len(boxes)]
            index += 1
            t0, s0, t1, s1 = _bbox([m.pos[u] for u in shell_uvs])
            width, height = t1 - t0, s1 - s0
            if axis != 'v' and width < 1e-5 or axis != 'u' and height < 1e-5:
                skipped[f'{m.transform} 壳 {shell}'] = 'UV 壳宽度或高度为零'
                continue
            su = (box[2] - box[0]) / width if axis != 'v' else 1.0
            sv = (box[3] - box[1]) / height if axis != 'u' else 1.0
            if uniform and axis == 'u':
                sv = su
            if uniform and axis == 'v':
                su = sv
            # 原 L76-95：以目标壳最小角为轴心缩放，再把最小角移到参考最小角；单轴时另一轴不移动。
            mu = box[0] - t0 if axis != 'v' else 0.0
            mv = box[1] - s0 if axis != 'u' else 0.0
            plans.append((m, {u: (t0 + (m.pos[u][0] - t0) * su + mu + offset_u,
                                  s0 + (m.pos[u][1] - s0) * sv + mv + offset_v) for u in shell_uvs}))
    if not plans:
        raise ValueError('没有需要适配的 UV 壳。' + '；'.join(f'{k} {v}' for k, v in skipped.items()))
    result = UvResult(skipped=skipped)
    with atomic_undo_group('Ari UV 适配'):
        for m, positions in plans:
            m.write(positions)
            if m.transform not in result.changed:
                result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'uvs': len(positions)})
    result.message = f'已把 {len(plans)} 个 UV 壳适配到参考范围。'
    return result


SHELL_OPS = ('rotate_ccw', 'rotate_cw', 'flip_u', 'flip_v', 'random_rotate_90', 'random_rotate_180',
             'random_flip_u', 'random_flip_v')


def uv_shell_transform(nodes=None, operation='rotate_ccw', keep_bounds=True, seed=0):
    """Rotate or flip every selected UV shell about its own box centre (AriUVFit_Rotate L602-671)."""
    if operation not in SHELL_OPS:
        raise ValueError('请选择有效的操作。')
    meshes = _meshes(_uv_components(nodes))
    rng = random.Random(seed or None)
    plans = []
    for m, uvs in meshes:
        for shell, shell_uvs in m.shells(uvs).items():
            u0, v0, u1, v1 = _bbox([m.pos[u] for u in shell_uvs])
            cu, cv, w, h = (u0 + u1) / 2, (v0 + v1) / 2, u1 - u0, v1 - v0
            angle, su, sv = 0, 1.0, 1.0
            if operation == 'rotate_ccw':
                angle = 90
            elif operation == 'rotate_cw':
                angle = -90
            elif operation == 'random_rotate_90':
                angle = 90 * rng.randint(-1, 2)
            elif operation == 'random_rotate_180':
                angle = 180 * rng.randint(0, 1)
            elif operation == 'flip_u' or operation == 'random_flip_u' and rng.randint(0, 1):
                su = -1.0
            elif operation == 'flip_v' or operation == 'random_flip_v' and rng.randint(0, 1):
                sv = -1.0
            if angle % 180 and keep_bounds and w > EPS and h > EPS:
                # 原 L640-643：旋转 90 度后按比例缩放，使壳仍占原来的矩形范围。
                su, sv = h / w, w / h
            cos, sin = round(math.cos(math.radians(angle))), round(math.sin(math.radians(angle)))
            positions = {}
            for u in shell_uvs:
                x, y = (m.pos[u][0] - cu) * su, (m.pos[u][1] - cv) * sv
                positions[u] = (cu + x * cos - y * sin, cv + x * sin + y * cos)
            plans.append((m, positions))
    result = UvResult()
    with atomic_undo_group('Ari UV 壳旋转翻转'):
        for m, positions in plans:
            m.write(positions)
            if m.transform not in result.changed:
                result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'uvs': len(positions)})
    result.message = f'已处理 {len(plans)} 个 UV 壳。'
    return result


def _amount(text):
    """'0.25' or a fraction '1/3' (AriUVFit_Move L586-587: value or fractions1 / fractions2)."""
    try:
        if '/' in str(text):
            a, b = str(text).split('/')
            value = float(a) / float(b)
        else:
            value = float(text)
    except (ValueError, ZeroDivisionError):
        value = float('nan')
    if not math.isfinite(value) or abs(value) < EPS:
        raise ValueError('移动距离应为不为 0 的数字或分数，例如 0.25 或 1/3。')
    return value


def uv_shell_move(nodes=None, direction='up', amount='1'):
    """Move every UV shell that holds the selection by a fixed distance (AriUVFit_Move L580-601)."""
    steps = {'up': (0, 1), 'down': (0, -1), 'left': (-1, 0), 'right': (1, 0)}
    if direction not in steps:
        raise ValueError('请选择有效的移动方向。')
    value = _amount(amount)
    du, dv = steps[direction][0] * value, steps[direction][1] * value
    meshes = _meshes(_uv_components(nodes))
    result = UvResult()
    with atomic_undo_group('Ari UV 壳定距移动'):
        for m, uvs in meshes:
            shells = m.shells(uvs)
            m.write({u: (m.pos[u][0] + du, m.pos[u][1] + dv) for shell in shells.values() for u in shell})
            result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'shells': len(shells)})
    result.message = f'已把 {sum(d["shells"] for d in result.details)} 个 UV 壳移动 {value:g}（U {du:g}，V {dv:g}）。'
    return result


def _boxes_from_text(text):
    values = (text or '').replace(',', ' ').replace(';', ' ').split()
    try:
        values = [float(x) for x in values]
    except ValueError:
        values = [0.0]
    if len(values) % 4:
        raise ValueError('参考范围应为 4 的倍数个数：每组 U最小 V最小 U最大 V最大。')
    boxes = [tuple(values[i:i + 4]) for i in range(0, len(values), 4)]
    if any(b[2] <= b[0] or b[3] <= b[1] for b in boxes):
        raise ValueError('参考范围的最大值应大于最小值。')
    return boxes


def uv_export_reference_plane(nodes=None, rect='', name='AriUVFitSavePlane'):
    """Save reference boxes as a mesh: one quad per box, laid out at (u, 0, -v) with the box as its UVs
    (AriUVFit_SavePlane L673-708; box list from AriUVFit_Get L409-474 with its 0.00001 duplicate test)."""
    cmds = commands()
    boxes = []
    for transform, uvs in _uv_components(nodes).items():
        m = _UvMesh(transform)
        for shell in m.shells(uvs).values():
            box = _bbox([m.pos[u] for u in shell])
            if not any(all(abs(a - b) < 1e-5 for a, b in zip(box, old)) for old in boxes):
                boxes.append(box)
    boxes += _boxes_from_text(rect)
    if not boxes:
        raise ValueError('请选择参考 UV（或面），或填写参考范围。')
    if any(b[2] - b[0] < EPS or b[3] - b[1] < EPS for b in boxes):
        raise ValueError('有宽度或高度为零的参考范围，无法生成平面。')
    if not (name or '').strip():
        raise ValueError('请填写平面名称。')
    result = UvResult()
    with atomic_undo_group('Ari UV 导出参考平面', restore_selection=False):
        planes = []
        for u0, v0, u1, v1 in boxes:
            plane = cmds.polyPlane(width=1, height=1, subdivisionsX=1, subdivisionsY=1, axis=(0, 1, 0),
                                   createUVs=2, constructionHistory=False, name='ariUVFitSavePlaneWork')[0]
            for vertex in range(4):
                x, _, z = cmds.pointPosition(f'{plane}.vtx[{vertex}]', local=True)
                u, v = (u0 if x < 0 else u1), (v0 if z > 0 else v1)
                uv = cmds.polyListComponentConversion(f'{plane}.vtx[{vertex}]', toUV=True)
                cmds.polyEditUV(uv, u=u, v=v, relative=False)
                cmds.xform(f'{plane}.vtx[{vertex}]', objectSpace=True, translation=(u, 0, -v))
            planes.append(plane)
        if len(planes) > 1:
            merged = cmds.polyUnite(planes, constructionHistory=False, mergeUVSets=1)[0]
        else:
            merged = planes[0]
        merged = cmds.rename(merged, name.strip())
        cmds.delete(merged, constructionHistory=True)
        merged = cmds.ls(merged, long=True)[0]
        cmds.select(merged, replace=True)
    result.changed.append(merged)
    result.details = [{'box': list(b)} for b in boxes]
    result.message = f'已生成参考平面 {merged}，包含 {len(boxes)} 个范围。选择它的面即可作为“UV 壳适配到参考范围”的参考。'
    return result


# ---------------------------------------------------------------- pixel scale (AriUVPixelScale)

def uv_pixel_scale(nodes=None, pixels=1.0, direction='grow', axis='both', pivot_u='center', pivot_v='center',
                   width=1024, height=1024, border_only=False):
    """Grow or shrink each UV shell by a number of texture pixels (AriUVPixelScaleGO L69-158)."""
    if direction not in ('grow', 'shrink') or axis not in ('both', 'u', 'v') or \
            pivot_u not in ('min', 'center', 'max') or pivot_v not in ('min', 'center', 'max'):
        raise ValueError('请选择有效的方向、轴向和轴心。')
    if pixels <= 0 or width < 1 or height < 1:
        raise ValueError('像素数和贴图尺寸必须大于 0。')
    meshes = _meshes(_uv_components(nodes))
    sign = 1 if direction == 'grow' else -1
    plans, skipped = [], {}
    for m, uvs in meshes:
        for shell, shell_uvs in m.shells(uvs).items():
            u0, v0, u1, v1 = _bbox([m.pos[u] for u in shell_uvs])
            pu = {'min': u0, 'center': (u0 + u1) / 2, 'max': u1}[pivot_u]
            pv = {'min': v0, 'center': (v0 + v1) / 2, 'max': v1}[pivot_v]
            # 原 L128-133：轴心在中间时两侧各变化 N 像素，所以总量加倍。
            du = pixels * (2 if pivot_u == 'center' else 1) / width
            dv = pixels * (2 if pivot_v == 'center' else 1) / height
            su = (u1 - u0 + sign * du) / (u1 - u0) if axis != 'v' and u1 - u0 > EPS else 1.0
            sv = (v1 - v0 + sign * dv) / (v1 - v0) if axis != 'u' and v1 - v0 > EPS else 1.0
            if su <= 0 or sv <= 0:
                skipped[f'{m.transform} 壳 {shell}'] = 'UV 壳小于要缩小的像素数'
                continue
            targets = m.border(shell_uvs) if border_only else shell_uvs
            plans.append((m, {u: (pu + (m.pos[u][0] - pu) * su, pv + (m.pos[u][1] - pv) * sv) for u in targets}))
    if not plans:
        raise ValueError('没有可缩放的 UV 壳。' + '；'.join(f'{k} {v}' for k, v in skipped.items()))
    result = UvResult(skipped=skipped)
    with atomic_undo_group('Ari UV 像素缩放'):
        for m, positions in plans:
            m.write(positions)
            if m.transform not in result.changed:
                result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'uvs': len(positions)})
    word = '扩大' if direction == 'grow' else '缩小'
    result.message = f'已把 {len(plans)} 个 UV 壳{word} {pixels:g} 像素（{width}×{height}）。'
    return result


# ---------------------------------------------------------------- flipped faces (AriUVReversSelector)

def _reversed_corners(points):
    count = 0
    n = len(points)
    for k in range(n):
        p, c, q = points[k - 1], points[k], points[(k + 1) % n]
        cross = (p[0] - c[0]) * (q[1] - c[1]) - (p[1] - c[1]) * (q[0] - c[0])
        if cross > 1e-12:
            count += 1
    return count


def uv_select_flipped(nodes=None, check='flipped'):
    """Select UV faces that are flipped, folded or have a reversed corner (AriUVReversSelector_GO)."""
    cmds = commands()
    if check not in ('flipped', 'folded', 'concave'):
        raise ValueError('请选择有效的检查方式。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    faces_by_mesh = defaultdict(set)
    for item in cmds.filterExpand(cmds.polyListComponentConversion(items, toFace=True) or [], selectionMask=34,
                                  expand=True, fullPath=True) or []:
        node, index = item.rsplit('.f[', 1)
        if cmds.nodeType(node) == 'mesh':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        faces_by_mesh[cmds.ls(node, long=True)[0]].add(int(index[:-1]))
    if not faces_by_mesh:
        raise ValueError('请选择多边形模型、面或 UV。')
    result, components = UvResult(), []
    for transform, faces in faces_by_mesh.items():
        m = _UvMesh(transform)
        faces = sorted(f for f in faces if m.face_uvs[f])
        found = []
        for face in faces:
            corners = [m.pos[u] for u in m.face_uvs[face]]
            turned = _reversed_corners(corners)
            # 原 L150-176：翻转为至少 n-1 个角反向；扭曲为 2 个以上；凹陷为 1 个以上。
            limit = {'flipped': len(corners) - 1, 'folded': 2, 'concave': 1}[check]
            if turned >= limit:
                found.append(face)
        components += [f'{transform}.f[{a}:{b}]' for a, b in _ranges(found)]
        if found:
            result.changed.append(transform)
        result.details.append({'mesh': transform, 'faces': len(found)})
    with atomic_undo_group('选择翻转 UV 面', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    total = sum(d['faces'] for d in result.details)
    name = {'flipped': 'UV 翻转', 'folded': 'UV 扭曲或翻转', 'concave': 'UV 有反向角'}[check]
    result.message = f'找到 {total} 个{name}的面。' if total else f'没有{name}的面。'
    return result


# ---------------------------------------------------------------- edge texel density (AriUVScaleChecker)

def _edge_samples(m, edges):
    """[(edge, length3d, [(uv a, uv b), ...])] for selected mesh edge ids."""
    by_vertices = defaultdict(set)
    for face, verts in enumerate(m.face_vtx):
        uvs = m.face_uvs[face]
        if not uvs:
            continue
        for k in range(len(verts)):
            key = frozenset((verts[k], verts[(k + 1) % len(verts)]))
            by_vertices[key].add((uvs[k], uvs[(k + 1) % len(verts)]))
    samples = []
    for edge in edges:
        va, vb = m.fn.getEdgeVertices(edge)
        pairs = by_vertices.get(frozenset((va, vb)))
        if pairs:
            samples.append((edge, (m.points[va] - m.points[vb]).length(), sorted(pairs)))
    return samples


MESH_ACTIONS = ('scale_mesh_shell', 'scale_mesh', 'scale_transform')


def _vertex_shells(m):
    """Connected vertex piece id per vertex (polyConvertToShell in AriUVScaleChecker L185)."""
    parent = list(range(m.fn.numVertices))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for verts in m.face_vtx:
        for v in verts[1:]:
            ra, rb = find(verts[0]), find(v)
            if ra != rb:
                parent[rb] = ra
    return [find(v) for v in range(len(parent))]


def _check_scale_plugs(transform):
    cmds = commands()
    for attr in ('scaleX', 'scaleY', 'scaleZ'):
        plug = f'{transform}.{attr}'
        if cmds.getAttr(plug, lock=True) or cmds.listConnections(plug, source=True, destination=False):
            raise ValueError(f'{transform}：缩放属性已锁定或有输入连接。')


def _scale_geometry(transform, samples, action, factor_of, mesh_pivot):
    """Plans that scale the geometry so the selected edges reach the target density
    (AriUVScaleChecker shellScaleGo verMode 2-4, L184-L312: scale by 1 / UV factor)."""
    from maya.api import OpenMaya as om
    m = samples['mesh']
    if action == 'scale_transform':
        _check_writable(transform)
        _check_scale_plugs(transform)
    else:
        _check_writable(transform)
        _check_writable(m.shape)
    world = m.fn.getPoints(om.MSpace.kWorld)
    shell_of = _vertex_shells(m) if action == 'scale_mesh_shell' else None
    groups = defaultdict(lambda: [0.0, 0.0, set()])  # length3d, uv length, selected vertices
    for edge, length3d, pairs in samples['edges']:
        va, vb = m.fn.getEdgeVertices(edge)
        data = groups[shell_of[va] if shell_of else 0]
        data[0] += length3d
        data[1] += sum(math.dist(m.pos[a], m.pos[b]) for a, b in pairs) / len(pairs)
        data[2] |= {va, vb}
    plans = []
    for key, (length3d, length_uv, chosen) in groups.items():
        if length3d < EPS or length_uv < EPS:
            continue
        factor, density = factor_of(length_uv, length3d)
        scale = 1.0 / factor
        if action == 'scale_transform':
            plans.append({'mesh': transform, 'target': transform, 'scale': scale, 'density': density})
            continue
        verts = [v for v in range(len(world)) if shell_of[v] == key] if shell_of else list(range(len(world)))
        box_verts = chosen if mesh_pivot == 'selection' else verts
        if mesh_pivot == 'object':
            pivot = tuple(commands().xform(transform, query=True, worldSpace=True, scalePivot=True))
        else:
            # 原 L248-265：选择范围或壳的世界包围框中心。
            lo = [min(world[v][i] for v in box_verts) for i in range(3)]
            hi = [max(world[v][i] for v in box_verts) for i in range(3)]
            pivot = tuple((a + b) / 2 for a, b in zip(lo, hi))
        plans.append({'mesh': transform, 'target': [f'{m.shape}.vtx[{a}:{b}]' for a, b in _ranges(verts)],
                      'scale': scale, 'pivot': pivot, 'density': density, 'vertices': len(verts)})
    return plans


def uv_edge_texel_density(nodes=None, action='measure', texture_size=1024, target_pixels=512.0,
                          per_length=100.0, axis='both', pivot='selection', space='world', mesh_pivot='shell',
                          ignore_seams=False):
    """Measure the texel density of selected edges, scale the touched UV shells to a target density, or
    scale the geometry (mesh piece, whole mesh or transform) so the existing UVs reach it."""
    cmds = commands()
    if action not in ('measure', 'scale') + MESH_ACTIONS or axis not in ('both', 'u', 'v', 'edge') or \
            pivot not in ('selection', 'shell', 'shell_min', 'origin') or space not in ('world', 'local') or \
            mesh_pivot not in ('selection', 'shell', 'object'):
        raise ValueError('请选择有效的操作、轴向、轴心和空间。')
    if texture_size < 1 or target_pixels <= 0 or per_length <= 0:
        raise ValueError('贴图尺寸、目标像素和长度必须大于 0。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    edges = cmds.filterExpand(items, selectionMask=32, expand=True, fullPath=True) or []
    if not edges:
        raise ValueError('请选择模型边。')
    grouped = defaultdict(list)
    for edge in edges:
        node, index = edge.rsplit('.e[', 1)
        if cmds.nodeType(node) == 'mesh':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        grouped[cmds.ls(node, long=True)[0]].append(int(index[:-1]))
    result, plans = UvResult(), []
    total3d = total_uv = 0.0
    target = target_pixels / per_length
    mesh_plans = []

    def factor_of(length_uv, length3d):
        density = texture_size * length_uv / length3d
        return target / density, density * per_length
    for transform, ids in grouped.items():
        if action == 'scale':
            _check_writable(transform)
            _check_writable(_shape(transform))
        m = _UvMesh(transform, space)
        samples = _edge_samples(m, ids)
        if ignore_seams:
            # 原 L351-369 Invalid Border：只统计两侧 UV 相连（只有一对 UV）的边。
            samples = [s for s in samples if len(s[2]) == 1]
        for edge, length3d, pairs in samples:
            total3d += length3d
            total_uv += sum(math.dist(m.pos[a], m.pos[b]) for a, b in pairs) / len(pairs)
        if action in MESH_ACTIONS:
            mesh_plans += _scale_geometry(transform, {'mesh': m, 'edges': samples}, action, factor_of, mesh_pivot)
            continue
        shells = defaultdict(lambda: [0.0, 0.0, [], []])  # length3d, uv length, uvs, vectors
        for edge, length3d, pairs in samples:
            for a, b in pairs:
                data = shells[m.shell[a]]
                data[0] += length3d
                data[1] += math.dist(m.pos[a], m.pos[b])
                data[2] += [a, b]
                data[3].append((m.pos[b][0] - m.pos[a][0], m.pos[b][1] - m.pos[a][1]))
        for shell, (length3d, length_uv, uvs, vectors) in shells.items():
            if length3d < EPS or length_uv < EPS:
                continue
            density = texture_size * length_uv / length3d
            factor = target / density
            result.details.append({'mesh': transform, 'shell': shell, 'pixels_per_length': density * per_length,
                                   'scale': factor})
            if action == 'measure':
                continue
            shell_uvs = m.shells([uvs[0]])[shell]
            box = _bbox([m.pos[u] for u in (uvs if pivot == 'selection' else shell_uvs)])
            centre = {'selection': ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2),
                      'shell': ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2),
                      'shell_min': (box[0], box[1]), 'origin': (0.0, 0.0)}[pivot]
            if axis == 'edge':
                if len(vectors) != 1:
                    raise ValueError('沿边方向缩放时，每个 UV 壳只能选择一条边。')
                norm = math.hypot(*vectors[0])
                direction = (vectors[0][0] / norm, vectors[0][1] / norm)
            positions = {}
            for u in shell_uvs:
                x, y = m.pos[u][0] - centre[0], m.pos[u][1] - centre[1]
                if axis == 'edge':
                    along = (x * direction[0] + y * direction[1]) * (factor - 1)
                    x, y = x + along * direction[0], y + along * direction[1]
                else:
                    x *= factor if axis != 'v' else 1.0
                    y *= factor if axis != 'u' else 1.0
                positions[u] = (centre[0] + x, centre[1] + y)
            plans.append((m, positions))
    if total3d < EPS:
        raise ValueError('所选边没有 UV 或长度为零。')
    overall = texture_size * total_uv / total3d * per_length
    if action in MESH_ACTIONS:
        if not mesh_plans:
            raise ValueError('所选边没有可用的 UV 长度。')
        with atomic_undo_group('Ari 按纹素密度缩放模型'):
            for plan in mesh_plans:
                s = plan['scale']
                if action == 'scale_transform':
                    # 原 L302-307：相对缩放变换节点。
                    cmds.scale(s, s, s, plan['target'], relative=True)
                else:
                    # 原 L309-310：以轴心相对缩放顶点。
                    cmds.scale(s, s, s, plan['target'], relative=True, pivot=plan['pivot'])
                if plan['mesh'] not in result.changed:
                    result.changed.append(plan['mesh'])
        result.details = [{k: v for k, v in p.items() if k != 'target'} for p in mesh_plans]
        unit = {'scale_mesh_shell': '个模型块', 'scale_mesh': '个模型', 'scale_transform': '个变换节点'}[action]
        result.message = (f'原密度 {overall:.2f} 像素/{per_length:g} 单位；已缩放 {len(mesh_plans)} {unit}，'
                          f'使所选边达到 {target_pixels:g} 像素/{per_length:g} 单位。')
    elif action == 'scale':
        with atomic_undo_group('Ari UV 边纹素密度'):
            for m, positions in plans:
                m.write(positions)
                if m.transform not in result.changed:
                    result.changed.append(m.transform)
        result.message = (f'原密度 {overall:.2f} 像素/{per_length:g} 单位；已把 {len(plans)} 个 UV 壳缩放到 '
                          f'{target_pixels:g} 像素/{per_length:g} 单位。')
    else:
        result.message = (f'所选 {len(edges)} 条边：{overall:.2f} 像素/{per_length:g} 单位（贴图 {texture_size}），'
                          f'为目标的 {overall / target_pixels * 100:.1f}%。')
    return result


# ---------------------------------------------------------------- seam snapping (AriUVAdsorption)

def _seam_partners(m, s, selected_vertices):
    """Other UVs of s's vertex across seam edges that lead to other selected vertices."""
    va = m.uv_vtx[s]
    others = m.vtx_uvs[va] - {s}
    if len(others) == 1:
        return others  # 原 AriUVAdsorption L37-58：顶点只有两个 UV 时直接取另一个。
    partners = set()
    for face in m.uv_faces[s]:
        verts, uvs = m.face_vtx[face], m.face_uvs[face]
        k = verts.index(va)
        for vb in (verts[k - 1], verts[(k + 1) % len(verts)]):
            if vb not in selected_vertices:
                continue
            for other in m.vtx_uvs[va] - {s}:
                for g in m.uv_faces[other]:
                    if vb in m.face_vtx[g] and g != face:
                        partners.add(other)
    return partners


def uv_snap_sew(nodes=None, mode='uvs', keep='selected', offset_u=0.0, offset_v=0.0, merge=True):
    """Snap partner seam UVs (or their whole shell) onto the selected UVs, then merge."""
    cmds = commands()
    if mode not in ('uvs', 'shell') or keep not in ('selected', 'partner'):
        raise ValueError('请选择有效的方式和固定侧。')
    meshes = _meshes(_uv_components(nodes, masks=[35]))
    plans = []
    for m, selected in meshes:
        selected = {u for u in selected if u in m.uv_vtx}
        vertices = {m.uv_vtx[u] for u in selected}
        positions = {}
        if mode == 'uvs':
            for s in sorted(selected):
                for p in sorted(_seam_partners(m, s, vertices) - selected):
                    if keep == 'selected':
                        positions[p] = (m.pos[s][0] + offset_u, m.pos[s][1] + offset_v)
                    else:
                        positions.setdefault(s, (m.pos[p][0] + offset_u, m.pos[p][1] + offset_v))
        else:
            moved_shells = set()
            for s1 in sorted(selected):
                for s2 in sorted(m.nbrs[s1] & selected):
                    if s2 < s1:
                        continue
                    v1, v2 = m.uv_vtx[s1], m.uv_vtx[s2]
                    partner = None
                    for p1 in m.vtx_uvs[v1] - {s1}:
                        for p2 in m.nbrs[p1] & (m.vtx_uvs[v2] - {s2}):
                            partner = (p1, p2)
                    if not partner:
                        continue
                    fixed, moving = ((s1, s2), partner) if keep == 'selected' else (partner, (s1, s2))
                    shell = m.shell[moving[0]]
                    if shell == m.shell[fixed[0]] or shell in moved_shells:
                        continue  # 原 AdsorptionMove L84-88：同一壳不移动。
                    moved_shells.add(shell)
                    f1, f2 = m.pos[fixed[0]], m.pos[fixed[1]]
                    p1, p2 = m.pos[moving[0]], m.pos[moving[1]]
                    vf, vp = (f2[0] - f1[0], f2[1] - f1[1]), (p2[0] - p1[0], p2[1] - p1[1])
                    lp = math.hypot(*vp)
                    if lp < EPS:
                        continue
                    # 原 L89-106：平移、绕固定点旋转并按边长缩放整个壳。
                    angle = math.atan2(vp[0] * vf[1] - vp[1] * vf[0], vp[0] * vf[0] + vp[1] * vf[1])
                    scale = math.hypot(*vf) / lp
                    cos, sin = math.cos(angle) * scale, math.sin(angle) * scale
                    for u in m.shells([moving[0]])[shell]:
                        x, y = m.pos[u][0] - p1[0], m.pos[u][1] - p1[1]
                        positions[u] = (f1[0] + x * cos - y * sin + offset_u, f1[1] + x * sin + y * cos + offset_v)
        if positions:
            plans.append((m, positions, vertices))
    if not plans:
        raise ValueError('所选 UV 旁边没有可吸附的接缝 UV。')
    result = UvResult()
    with atomic_undo_group('Ari UV 吸附缝合'):
        for m, positions, vertices in plans:
            m.write(positions)
            if merge:
                seam = sorted({u for v in vertices for u in m.vtx_uvs[v]})
                cmds.polyMergeUV([f'{m.shape}.map[{a}:{b}]' for a, b in _ranges(seam)], distance=0.001,
                                 constructionHistory=True)
            result.changed.append(m.transform)
            result.details.append({'mesh': m.transform, 'moved_uvs': len(positions)})
    result.message = f'已移动 {sum(d["moved_uvs"] for d in result.details)} 个 UV' + ('并合并接缝。' if merge else '。')
    return result


# ---------------------------------------------------------------- UV symmetry (AriSymmetryChecker UV mode)

def _box_matches(points, others, tolerance):
    """{i: [j, ...]} where every coordinate of others[j] is within tolerance of points[i]
    (AriSymmetryChecker_valMuch L147-155), using a grid of cells instead of the original full scan."""
    size = max(tolerance, 1e-9)
    cells = defaultdict(list)
    for j, q in enumerate(others):
        cells[tuple(math.floor(c / size) for c in q)].append(j)
    result = {}
    for i, p in enumerate(points):
        base = [math.floor(c / size) for c in p]
        found = []
        for offset in _offsets(len(p)):
            for j in cells.get(tuple(b + o for b, o in zip(base, offset)), ()):
                if all(abs(a - b) <= tolerance for a, b in zip(p, others[j])):
                    found.append(j)
        result[i] = sorted(found)
    return result


def _offsets(n):
    if n == 0:
        return [()]
    return [(o,) + rest for o in (-1, 0, 1) for rest in _offsets(n - 1)]


def _uv_sides(m, uvs, axis, centre, tolerance):
    """Split UVs into centre / plus / minus by their distance to the centre line (L582-622)."""
    zero, plus, minus = [], [], []
    for u in sorted(uvs):
        d = m.pos[u][axis] - centre
        (zero if abs(d) <= tolerance else plus if d > 0 else minus).append(u)
    return zero, plus, minus


def _mirror(point, axis, centre):
    p = list(point)
    p[axis] = 2 * centre - p[axis]
    return tuple(p)


def _uv_check(m, uvs, axis, centre, tolerance, side_tolerance=None):
    """Match plus UVs with mirrored minus UVs; returns plus, minus, matches and counts (L642-768)."""
    _, plus, minus = _uv_sides(m, uvs, axis, centre, tolerance if side_tolerance is None else side_tolerance)
    matches = _box_matches([m.pos[u] for u in plus], [_mirror(m.pos[u], axis, centre) for u in minus], tolerance)
    minus_count = defaultdict(int)
    for found in matches.values():
        for j in found:
            minus_count[j] += 1
    asym_plus = [u for i, u in enumerate(plus) if len(matches[i]) != 1]
    asym_minus = [u for j, u in enumerate(minus) if minus_count[j] != 1]
    return plus, minus, matches, minus_count, asym_plus, asym_minus


def _neighbours(m, uvs, mode):
    """UVs around a set (AriSymmetryChecker_CircumferenceUV L183-195): by UV edge (0) or by face (1)."""
    found = set()
    for u in uvs:
        if mode == 0:
            found |= m.nbrs[u]
        else:
            for f in m.uv_faces[u]:
                found |= set(m.face_uvs[f])
    return found - set(uvs)


def _uv_topology(m, asym_plus, asym_minus, axis, centre, tolerance, keep_plus, steps):
    """Fix asymmetric UVs by walking out from already symmetric neighbours (GoSymmetryTP L330-479)."""
    plus, minus = set(asym_plus), set(asym_minus)
    moved, totals = {}, [None, None]
    for ii in range(steps * 2):
        mode = ii % 2
        if not plus or totals[0] == totals[1] == len(plus):
            break
        totals[mode] = len(plus)
        ext_plus, ext_minus = sorted(_neighbours(m, plus, mode)), sorted(_neighbours(m, minus, mode))
        found = _box_matches([_mirror(m.pos[u], axis, centre) for u in ext_plus], [m.pos[u] for u in ext_minus],
                             tolerance)
        pairs = [(ext_plus[i], ext_minus[js[0]]) for i, js in found.items() if js]
        main_set, sub_set = (plus, minus) if keep_plus else (minus, plus)
        done_main, done_sub = set(), set()
        for p, q in pairs:
            main, sub = (p, q) if keep_plus else (q, p)
            candidates = _neighbours(m, [sub], mode) & sub_set
            if len(candidates) != 1:
                continue
            sources = sorted(_neighbours(m, [main], mode) & main_set)
            if not sources:
                continue
            target = next(iter(candidates))
            m.pos[target] = _mirror(m.pos[sources[0]], axis, centre)
            moved[target] = m.pos[target]
            done_main.add(sources[0])
            done_sub.add(target)
        main_set -= done_main
        sub_set -= done_sub
    return moved


def uv_symmetry(nodes=None, action='check', uv_axis='u', centre=None, keep='plus', tolerance=0.0001,
                move_tolerance=0.001, centre_tolerance=0.001, steps=10, axis='X', vertex_tolerance=0.001):
    """Check and fix the left/right symmetry of UVs about a U or V line (AriSymmetryChecker, UV mode)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if action not in ('check', 'centre', 'distance', 'topology', 'from_vertices') or uv_axis not in ('u', 'v') \
            or keep not in ('plus', 'minus') or axis not in ('X', 'Y', 'Z'):
        raise ValueError('请选择有效的操作、UV 轴、固定侧和对称轴。')
    if min(tolerance, move_tolerance, centre_tolerance, vertex_tolerance) < 0 or type(steps) is not int or steps < 1:
        raise ValueError('容差不能为负数，步数应为不小于 1 的整数。')
    selection = _uv_components(nodes)
    meshes = _meshes(selection) if action != 'check' else [(_UvMesh(t), u) for t, u in selection.items()]
    if not meshes:
        raise ValueError('请选择模型、面或 UV。')
    k = 0 if uv_axis == 'u' else 1
    keep_plus = keep == 'plus'
    if centre is None:
        # 原 L210-234 Get：所选 UV 在该方向上的包围框中点。
        values = [m.pos[u][k] for m, uvs in meshes for u in uvs if u in m.uv_vtx]
        centre = (min(values) + max(values)) / 2
    result, plans, left = UvResult(), [], []
    for m, uvs in meshes:
        uvs = {u for u in uvs if u in m.uv_vtx}
        original = list(m.pos)
        moved = {}
        if action in ('centre', 'distance', 'topology'):
            # 原 L594-608：中心范围内的 UV 吸附到中心线。
            for u in _uv_sides(m, uvs, k, centre, centre_tolerance)[0]:
                p = list(m.pos[u])
                p[k] = centre
                m.pos[u] = moved[u] = tuple(p)
        if action == 'distance':
            # 原 L642-689 与 L690-704：移动范围内只有一个对应点的 UV 移到对侧的精确镜像位置。
            plus, minus, matches, minus_count, _, _ = _uv_check(m, uvs, k, centre, move_tolerance, centre_tolerance)
            if keep_plus:
                for i, js in matches.items():
                    for j in js:
                        if minus_count[j] == 1:
                            m.pos[minus[j]] = moved[minus[j]] = _mirror(m.pos[plus[i]], k, centre)
            else:
                for i, js in matches.items():
                    if len(js) == 1:
                        m.pos[plus[i]] = moved[plus[i]] = _mirror(m.pos[minus[js[0]]], k, centre)
        elif action == 'topology':
            _, _, _, _, asym_plus, asym_minus = _uv_check(m, uvs, k, centre, tolerance, centre_tolerance)
            moved.update(_uv_topology(m, asym_plus, asym_minus, k, centre, tolerance, keep_plus, steps))
        elif action == 'from_vertices':
            # 原 L236-328：非对称 UV 按模型顶点的左右对应关系镜像到对侧（对侧顶点只有一个 UV 时）。
            _, _, _, _, asym_plus, asym_minus = _uv_check(m, uvs, k, centre, tolerance)
            source, target = (asym_plus, asym_minus) if keep_plus else (asym_minus, asym_plus)
            index = AXES_INDEX[axis]
            pivot = cmds.getAttr(m.transform + '.scalePivot')[0][index]
            local = m.fn.getPoints(om.MSpace.kObject)
            target_vertices = sorted({m.uv_vtx[u] for u in target})
            found = _box_matches([tuple(local[m.uv_vtx[u]])[:3] for u in source],
                                 [_mirror(tuple(local[v])[:3], index, pivot) for v in target_vertices],
                                 vertex_tolerance)
            for i, js in found.items():
                if not js:
                    continue
                partner = m.vtx_uvs[target_vertices[js[0]]]
                if len(partner) == 1:
                    u = next(iter(partner))
                    m.pos[u] = moved[u] = _mirror(m.pos[source[i]], k, centre)
        _, _, _, _, asym_plus, asym_minus = _uv_check(m, uvs, k, centre, tolerance)
        asym = asym_plus + asym_minus
        left += [f'{m.shape}.map[{a}:{b}]' for a, b in _ranges(asym)]
        if moved:
            m.pos = original
            plans.append((m, moved))
        result.details.append({'mesh': m.transform, 'moved_uvs': len(moved), 'asymmetric_plus': len(asym_plus),
                               'asymmetric_minus': len(asym_minus)})
    with atomic_undo_group('Ari UV 对称', restore_selection=False):
        for m, moved in plans:
            m.write(moved)
            result.changed.append(m.transform)
        # 原 L785-786：最后选中仍然不对称的 UV。
        cmds.select(left, replace=True) if left else cmds.select(clear=True)
    asym = sum(d['asymmetric_plus'] + d['asymmetric_minus'] for d in result.details)
    moved = sum(d['moved_uvs'] for d in result.details)
    line = f'{"U" if k == 0 else "V"} = {centre:g}'
    if action == 'check':
        result.message = f'以 {line} 为中心：{asym} 个 UV 不对称（已选中）。' if asym else f'以 {line} 为中心，所选 UV 对称。'
    else:
        result.message = f'以 {line} 为中心：移动了 {moved} 个 UV，剩余 {asym} 个不对称 UV（已选中）。'
    return result


AXES_INDEX = {'X': 0, 'Y': 1, 'Z': 2}
