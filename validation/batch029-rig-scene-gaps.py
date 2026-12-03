import gzip
import json
import math
import sys
import tempfile
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import surface_chain_rigs as surface, scene_diagnosis as sd, proxy_textures as pt

passed = []
TMP = Path(tempfile.mkdtemp(prefix='ubik029_'))


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        return True
    return False


def scene():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def pos(node):
    return cmds.xform(node, q=True, ws=True, t=True)


def close(a, b, tol=1e-3):
    return all(abs(x-y) < tol for x, y in zip(a, b))


# rig.ribbonize: open surface with skin keeps the jt.ribbon path (batch019 checks)
scene()
plane = cmds.nurbsPlane(width=1, lengthRatio=8, patchesU=1, patchesV=8, axis=(0, 1, 0), name='band', constructionHistory=False)[0]
before = set(cmds.ls(uuid=True))
r = surface.ribbonize(prefix='band', control_count=4, joint_count=9, add_fk=True, nodes=[plane])
d = r.details[0]
check('open-skin-uses-jt-path', d['swapped_uv'] and len(d['joints']) == 9 and len(d['fk']) == 3 and 'deformer' not in d)
cmds.undo()
check('open-skin-undo', set(cmds.ls(uuid=True)) == before)

# periodic ring (circumference longer than height): U becomes periodic, samples spaced by 1/n
scene()
ring = cmds.cylinder(radius=2, heightRatio=.25, axis=(0, 1, 0), sections=8, spans=1, name='ring', constructionHistory=False)[0]
before = set(cmds.ls(uuid=True))
r = surface.ribbonize(prefix='ring', control_count=4, joint_count=8, add_fk=True, nodes=[ring])
d = r.details[0]
pts = [pos(j) for j in d['joints']]
gaps = [math.dist(pts[i], pts[(i+1) % 8]) for i in range(8)]
check('periodic-ring-built', d['periodic'] and d['deformer'] == 'skin' and len(d['joints']) == 8 and len(d['controls']) == 4)
check('periodic-joints-on-circle', all(abs(math.hypot(p[0], p[2])-2) < .05 for p in pts))
check('periodic-even-spacing-no-seam-duplicate', max(gaps)-min(gaps) < .05 and min(gaps) > .5)
check('periodic-fk-skipped', d['fk'] == [] and 'FK' in r.message)
old = pos(d['joints'][0])
cmds.move(0, 1, 0, d['controls'][0], relative=True, worldSpace=True)
check('periodic-control-deforms', pos(d['joints'][0])[1]-old[1] > .5)
cmds.setAttr(d['main']+'.translateX', 3)
check('periodic-main-moves-rig', abs(pos(d['joints'][4])[0]-(pts[4][0]+3)) < .05)
cmds.undo(); cmds.undo(); cmds.undo()
check('periodic-undo', set(cmds.ls(uuid=True)) == before)

# long tube: V periodic, U open -> native builder with open spacing
scene()
tube = cmds.cylinder(radius=.3, heightRatio=20, axis=(1, 0, 0), sections=8, spans=6, name='tube', constructionHistory=False)[0]
r = surface.ribbonize(prefix='tube', control_count=3, joint_count=7, nodes=[tube])
d = r.details[0]
xs = sorted(pos(j)[0] for j in d['joints'])
check('tube-open-direction-spans-length', not d['periodic'] and abs((xs[-1]-xs[0])-6) < .1)

# wire mode on an open band with FK
scene()
plane = cmds.nurbsPlane(width=10, lengthRatio=.1, patchesU=10, patchesV=1, axis=(0, 1, 0), name='strip', constructionHistory=False)[0]
before = set(cmds.ls(uuid=True))
r = surface.ribbonize(prefix='strip', control_count=5, joint_count=11, add_fk=True, deformer='wire', nodes=[plane])
d = r.details[0]
check('wire-built', cmds.nodeType(d['wire']) == 'wire' and len(d['fk']) == 4 and len(d['joints']) == 11)
check('wire-twist-connected', cmds.listConnections(d['wire']+'.wireLocatorTwist[2]', source=True) is not None)
mid = d['joints'][5]; old = pos(mid)
cmds.move(0, 2, 0, d['controls'][2], relative=True, worldSpace=True)
check('wire-control-deforms-surface', pos(mid)[1]-old[1] > 1.)
cmds.move(0, -2, 0, d['controls'][2], relative=True, worldSpace=True)
tip = pos(d['joints'][-1])
cmds.setAttr(d['fk'][0]+'.rotateZ', 30)
check('wire-fk-drives', not close(pos(d['joints'][-1]), tip, .3))
cmds.undo(); cmds.undo(); cmds.undo(); cmds.undo()
check('wire-undo', set(cmds.ls(uuid=True)) == before)

# periodic + wire
scene()
ring = cmds.cylinder(radius=2, heightRatio=.25, axis=(0, 1, 0), sections=8, spans=1, name='ring', constructionHistory=False)[0]
r = surface.ribbonize(prefix='wring', control_count=4, joint_count=12, deformer='wire', nodes=[ring])
d = r.details[0]
crv = cmds.listConnections(d['wire']+'.deformedWire[0]', source=True, shapes=True)[0]
check('periodic-wire-closed-curve', d['periodic'] and cmds.getAttr(crv+'.form') == 2)
old = pos(d['joints'][0])
cmds.move(0, 1, 0, d['controls'][0], relative=True, worldSpace=True)
check('periodic-wire-deforms', pos(d['joints'][0])[1]-old[1] > .5)
check('bad-deformer-rejected', rejects(surface.ribbonize, deformer='lattice', nodes=[d['surface']]))
check('deformed-surface-rejected', rejects(surface.ribbonize, prefix='again', nodes=[d['surface']]))

# .ass text reader
ass = TMP/'scene.ass'
tex = TMP/'present.png'; tex.write_bytes(b'x')
ass.write_text('''### exported: test
options
{
 AA_samples 3
 texture_searchpath ""
}

image
{
 name file1
 filename "%s"
 color_space "sRGB"
}

MayaFile
{
 name oldFile
 filename "C:/missing/gone.tx" # comment
}

standard_surface
{
 name mtl
 base_color file1
}

image
{
 name rel
 filename "present.png"
}

image
{
 name tiles
 filename "C:/missing/tex.<udim>.exr"
}
''' % tex.as_posix(), encoding='utf-8')
pairs, reader = pt.ass_texture_paths(str(ass))
check('ass-text-reads-image-nodes', reader == 'text' and [n for n, _ in pairs] == ['file1', 'oldFile', 'rel', 'tiles']
      and pairs[1][1] == 'C:/missing/gone.tx')
gz = TMP/'scene.ass.gz'
gz.write_bytes(gzip.compress(ass.read_bytes()))
check('ass-gz-reads', pt.ass_texture_paths(str(gz))[0] == pairs)
api_pairs, api_reader = pt.ass_texture_paths(str(ass), use_arnold_api=True)
check('ass-api-reads-image-nodes', api_reader == 'text' and api_pairs == pairs or {p for _, p in api_pairs} >= {pairs[0][1], pairs[3][1]})
plain = TMP/'plain.ass'
plain.write_text('image\n{\n name only\n filename "C:/missing/only.tx"\n}\n', encoding='utf-8')
api_pairs, api_reader = pt.ass_texture_paths(str(plain), use_arnold_api=True)
check('ass-api-option', api_pairs == [('only', 'C:/missing/only.tx')] and api_reader in ('arnold', 'text'))
ARNOLD_READER = api_reader

# .rs byte scan
rs = TMP/'proxy.rs'
rs.write_bytes(b'RS\x01\x02' + b'\x00\x00\x00C:/tex/wood.png\x00' + b'\x07\x00\x00\x00D:/cache/a_map_auto.png\x00'
               + b'\x00\x00\x00//10.0.0.1/share/b.png\x00' + b'\x00\x00\x00E:\\win\\c.png\x00'
               + '\x00\x00\x00C:/贴图/d.png\x00'.encode('utf-8'))
check('rs-byte-scan', pt.rs_texture_paths(str(rs)) == ['C:/tex/wood.png', 'C:/贴图/d.png', '//10.0.0.1/share/b.png'])

# star rating
score, stars, label = sd.rate_issues([])
check('rating-clean-six-stars', (score, stars) == (0, 6))
issues = [{'check': '丢失贴图'}]*3 + [{'check': '中文工程目录'}] + [{'check': '大纲顶层过多'}]
check('rating-multiplier-order', sd.rate_issues(issues) == ((6*3+359)+10, 2, '略差'))
check('rating-zero-stars', sd.rate_issues([{'check': '引用中的渲染层'}]*200)[1] == 0)

# diagnose_scene with an aiStandIn when mtoa is available
scene()
try:
    cmds.loadPlugin('mtoa', quiet=True)
except RuntimeError:
    pass
f = cmds.shadingNode('file', asTexture=True)
cmds.setAttr(f+'.fileTextureName', 'C:/missing/tex.png', type='string')
if 'aiStandIn' in (cmds.allNodeTypes() or []):
    stand = cmds.createNode('aiStandIn')
    cmds.setAttr(stand+'.dso', str(ass), type='string')
    res = sd.diagnose_scene()
    inner = [i['message'] for i in res.details if i['check'] == '代理内丢失贴图']
    check('diagnose-reads-ass-textures', any('gone.tx' in m for m in inner) and not any('present.png' in m for m in inner)
          and any('<udim>' in m for m in inner))
    res = sd.diagnose_scene(read_proxy_textures=False)
    check('diagnose-proxy-reading-optional', not any(i['check'] == '代理内丢失贴图' for i in res.details))
res = sd.diagnose_scene()
check('diagnose-has-rating', isinstance(res.score, int) and res.score > 0 and '星' in res.message
      and {'丢失贴图'} <= {d['check'] for d in res.details})

(ROOT/'reports/validation/batch029-rig-scene-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'arnold_reader': ARNOLD_READER, 'mtoa': 'aiStandIn' in (cmds.allNodeTypes() or []), 'passed': passed},
               ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
