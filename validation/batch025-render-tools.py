import json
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
from ubik_maya_tools.features import render_tools as rt, texture_paths as tp, light_array as la, scene_diagnosis as sd

passed = []
TMP = Path(tempfile.mkdtemp(prefix='ubik025_'))


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        check(name, True)
        return
    raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


def material(name, kind='lambert'):
    mat = cmds.shadingNode(kind, asShader=True, name=name)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + 'SG')
    cmds.connectAttr(mat + '.outColor', sg + '.surfaceShader')
    return mat, sg


def image(path):
    path.write_bytes(b'test')
    return str(path).replace('\\', '/')


# ---------------------------------------------------------------- lights and texture switch
new()
l1 = cmds.listRelatives(cmds.pointLight(), parent=True, fullPath=True)[0]
l2 = cmds.listRelatives(cmds.pointLight(), parent=True, fullPath=True)[0]
rt.solo_lights(nodes=[l1])
check('solo-hides-other-lights', cmds.getAttr(l1+'.v') == 1 and cmds.getAttr(l2+'.v') == 0)
cmds.undo()
check('solo-undo', cmds.getAttr(l2+'.v') == 1)
rejects('solo-needs-light', rt.solo_lights, nodes=[cmds.createNode('transform')])
rejects('render-window-batch-rejected', rt.solo_lights, render='window', nodes=[l1])

mat, sg = material('texMat')
tex = cmds.shadingNode('checker', asTexture=True)
cmds.connectAttr(tex+'.outColor', mat+'.color')
rt.switch_texture_connections(enabled=False)
check('texture-connection-off', not cmds.shadingConnection(mat+'.color', query=True, connectionState=True))
rt.switch_texture_connections(enabled=True)  # shadingConnection is not recorded by Maya undo
check('texture-connection-restore', cmds.shadingConnection(mat+'.color', query=True, connectionState=True))

# ---------------------------------------------------------------- material replace
new()
old, sg = material('oldMat')
cmds.setAttr(old+'.color', .2, .3, .4, type='double3')
tex = cmds.shadingNode('checker', asTexture=True)
cmds.connectAttr(tex+'.outColor', old+'.transparency')
ball = cmds.polySphere()[0]
cmds.sets(ball, edit=True, forceElement=sg)
cmds.loadPlugin('mtoa', quiet=True)
template = cmds.shadingNode('aiStandardSurface', asShader=True, name='tpl')
res = rt.replace_material_type('tpl', delete_old=True, nodes=['oldMat'])
new_mat = res.changed[0]
check('replace-takes-over-sg', cmds.listConnections(sg+'.surfaceShader')[0] == new_mat.split('|')[-1])
check('replace-color-to-basecolor', abs(cmds.getAttr(new_mat+'.baseColorG') - .3) < 1e-6 and not cmds.objExists('oldMat'))
cmds.undo()
check('replace-undo', cmds.objExists('oldMat') and cmds.listConnections(sg+'.surfaceShader')[0] == 'oldMat')
rejects('replace-missing-template', rt.replace_material_type, 'nope', nodes=['oldMat'])

# ---------------------------------------------------------------- AOVs
new()
rt.edit_aovs('create', 'diffuse_direct specular')
check('aov-create', set(rt._aov_nodes_by_name()) >= {'diffuse_direct', 'specular'})
cmds.undo()
check('aov-create-undo', not rt._aov_nodes_by_name())
rt.edit_aovs('create', 'diffuse_direct specular')
rt.edit_aovs('disable', 'specular')
check('aov-disable', not cmds.getAttr('aiAOV_specular.enabled') and len(rt.list_aovs().details) == 2)
cmds.undo()
check('aov-disable-undo', cmds.getAttr('aiAOV_specular.enabled'))
import maya.app.renderSetup.model.renderSetup as renderSetup
rs_layer = renderSetup.instance().createRenderLayer('lyr')
renderSetup.instance().switchToLayer(rs_layer)
rt.edit_aovs('disable', 'specular', layer_override=True)
names = [c.name() for c in rs_layer.getCollections()]
off = rs_layer.getCollectionByName('lyr_Aov_overrides_Off').getSelector().staticSelection.asList()
check('aov-rs_layer-override', 'lyr_Aov_overrides_On' in names and 'aiAOV_specular' in off)
rejects('aov-unknown-name', rt.edit_aovs, 'enable', 'nothing')
rt.edit_aovs('delete', 'diffuse_direct')
check('aov-delete', 'diffuse_direct' not in rt._aov_nodes_by_name())

# ---------------------------------------------------------------- set masks and ID masks
new()
ball = cmds.polySphere()[0]
cube = cmds.polyCube()[0]
mask_set = cmds.sets(ball, name='heroSet')
rt.set_mask_aovs('create', nodes=[mask_set])
check('set-mask-created', 'heroSet' in rt._aov_nodes_by_name() and cmds.objExists('heroSet_TripleSwitch.input[0].inShape'))
cmds.undo()
check('set-mask-undo', not cmds.objExists('heroSet_Utility'))
rt.set_mask_aovs('create', nodes=[mask_set])
rejects('set-mask-duplicate', rt.set_mask_aovs, 'create', nodes=[mask_set])
rt.set_mask_aovs('delete', nodes=[mask_set])
check('set-mask-delete', not cmds.objExists('heroSet_Utility') and 'heroSet' not in rt._aov_nodes_by_name())
rejects('set-mask-needs-set', rt.set_mask_aovs, nodes=[ball])

shape = cmds.listRelatives(ball, shapes=True, fullPath=True)[0]
rt.id_masks('assign', id_number=5, nodes=[ball])
check('id-assign-group-channel', cmds.getAttr(shape+'.mtoa_constant_ID4_6')[0] == (0.0, 1.0, 0.0))
cmds.undo()
check('id-assign-undo', not cmds.attributeQuery('mtoa_constant_ID4_6', node=shape, exists=True))
rt.id_masks('assign', id_number=2, nodes=[ball])
rt.id_masks('remove', nodes=[ball])
check('id-remove', not cmds.attributeQuery('mtoa_constant_ID1_3', node=shape, exists=True))
rt.id_masks('create_aov', start_id=1, max_id=6)
check('id-create-aov', {'ID1_3', 'ID4_6'} <= set(rt._aov_nodes_by_name()) and cmds.getAttr('aiUserDataColor_ID4_6.attribute') == 'ID4_6')
rt.id_masks('clear')
check('id-clear', not cmds.ls('aiUserDataColor_ID*') and not rt._aov_nodes_by_name())
rejects('id-zero-rejected', rt.id_masks, 'assign', id_number=0, nodes=[ball])

mat, sg = material('maskMat')
tex = cmds.shadingNode('checker', asTexture=True)
cmds.connectAttr(tex+'.outColor', mat+'.color')
rt.shader_masks('green', nodes=['maskMat'])
check('shader-mask-insert', cmds.listConnections('maskMat.color')[0] == 'maskMat_Mask' and
      cmds.listConnections('maskMat_Mask.beauty')[0] == tex and cmds.getAttr('maskMat_Mask.aovName') == 'maskMat_mask')
cmds.undo()
check('shader-mask-undo', cmds.listConnections('maskMat.color')[0] == tex)
rejects('shader-mask-bad-channel', rt.shader_masks, 'alpha', nodes=['maskMat'])

# ---------------------------------------------------------------- render attributes
group = cmds.group(ball, cube, name='grp')
shape = cmds.ls('pSphereShape1', long=True)[0]
rt.render_shape_attributes('primaryVisibility', '0', nodes=[group])
check('attr-set-descendants', cmds.getAttr(shape+'.primaryVisibility') == 0 and
      cmds.getAttr(cmds.listRelatives(cube, shapes=True, fullPath=True)[0]+'.primaryVisibility') == 0)
cmds.undo()
check('attr-set-undo', cmds.getAttr(shape+'.primaryVisibility') == 1)
cmds.setAttr(shape+'.aiSubdivIterations', 3)
res = rt.render_shape_attributes('aiSubdivIterations', action='select_max', nodes=[group])
check('attr-select-max', res.changed == [shape] and cmds.ls(selection=True, long=True) == [shape])
rejects('attr-missing', rt.render_shape_attributes, 'noSuchAttr', '1', nodes=[group])

# ---------------------------------------------------------------- proxies
new()
cmds.loadPlugin('gpuCache', quiet=True)
holder = cmds.createNode('transform', name='proxy')
standin = cmds.createNode('aiStandIn', parent=holder)
gpu = cmds.createNode('gpuCache', parent=cmds.createNode('transform', name='gpuHolder'))
rt.edit_standins(mode=0, draw_override=2, path='C:/missing/a.ass', nodes=[holder])
check('standin-edit', cmds.getAttr(standin+'.mode') == 0 and cmds.getAttr(standin+'.dso') == 'C:/missing/a.ass')
cmds.undo()
check('standin-edit-undo', cmds.getAttr(standin+'.dso') in ('', None))
rejects('standin-needs-setting', rt.edit_standins, nodes=[holder])
rt.proxy_render_flags('render_off', scope='all')
check('proxy-render-off', cmds.getAttr(standin+'.primaryVisibility') == 0 and cmds.getAttr(gpu+'.castsShadows') == 0)
cmds.undo()
check('proxy-render-off-undo', cmds.getAttr(gpu+'.castsShadows') == 1)
cmds.file(rename=str(TMP/'proxy.ma'))
check('proxy-stats', any(d['item'] == 'aiStandIn 形状' and d['value'] == 1 for d in rt.proxy_statistics().details))

# ---------------------------------------------------------------- texture paths
new()
src = TMP/'src'
dst = TMP/'dst'
src.mkdir()
dst.mkdir()
f1 = cmds.shadingNode('file', asTexture=True, name='f1')
f2 = cmds.shadingNode('file', asTexture=True, name='f2')
cmds.setAttr(f1+'.fileTextureName', image(src/'wood.png'), type='string')
cmds.setAttr(f2+'.fileTextureName', str(src/'missing.png').replace('\\', '/'), type='string')
res = tp.analyse_textures(select_missing=True)
check('analyse-missing', [n.split('|')[-1] for n in res.changed] == ['f2'] and len(res.details) == 1)
res = tp.relocate_textures('copy', str(dst), prefix='p_', nodes=[f1])
check('relocate-copy-and-repath', (dst/'p_wood.png').exists() and cmds.getAttr(f1+'.fileTextureName').endswith('/dst/p_wood.png'))
cmds.undo()
check('relocate-undo-path', cmds.getAttr(f1+'.fileTextureName').endswith('/src/wood.png'))
rejects('relocate-missing-target', tp.relocate_textures, 'copy', str(TMP/'none'), nodes=[f1])
tp.substitute_texture_root(str(src).replace('\\', '/'), str(dst).replace('\\', '/'), scope='all')
check('substitute-root', cmds.getAttr(f2+'.fileTextureName').endswith('/dst/missing.png'))
cmds.undo()
check('substitute-undo', cmds.getAttr(f2+'.fileTextureName').endswith('/src/missing.png'))
tp.set_texture_filter(0, scope='all')
check('filter-type', cmds.getAttr(f1+'.filterType') == 0)
rejects('substitute-needs-roots', tp.substitute_texture_root, '', 'x')

# ---------------------------------------------------------------- normal maps
new()
hi = cmds.polySphere(subdivisionsX=40, subdivisionsY=40, name='hi')[0]
lo = cmds.polySphere(subdivisionsX=8, subdivisionsY=8, name='lo')[0]
mat, sg = material('loMat', 'blinn')
cmds.sets(lo, edit=True, forceElement=sg)
res = tp.bake_normal_map(str(TMP), name='bakeN', resolution=64, file_format='png', nodes=[lo, hi])
check('bake-normal-file', (TMP/'bakeN.png').exists() and res.details[0]['high'].endswith('hiShape'))
check('bake-normal-connected', cmds.nodeType(cmds.listConnections('loMat.normalCamera')[0]) == 'bump2d')
cmds.undo()
check('bake-normal-undo-connection', not cmds.listConnections('loMat.normalCamera'))
rejects('bake-needs-two', tp.bake_normal_map, str(TMP), nodes=[lo])
tp.connect_normal_map(str(TMP/'bakeN.png'), nodes=[lo])
rejects('connect-normal-occupied', tp.connect_normal_map, str(TMP/'bakeN.png'), nodes=[lo])
tp.remove_normal_map(nodes=[lo])
check('remove-normal', not cmds.listConnections('loMat.normalCamera') and not cmds.ls(type='bump2d') and not cmds.ls(type='file'))
cmds.undo()
check('remove-normal-undo', cmds.nodeType(cmds.listConnections('loMat.normalCamera')[0]) == 'bump2d')

# ---------------------------------------------------------------- light arrays
new()
res = la.create_light_array('sphere', 'directional', size=10, u_count=6, v_count=6, name='key')
lights = cmds.listRelatives('keySkyLights', children=True, type='transform') or []
check('light-sphere-count', len(lights) == res.details[0]['lights'] > 10)
check('light-intensity-shared', abs(cmds.getAttr('keySkyLights.intensity') - 3.0/len(lights)) < 1e-6 and
      cmds.listConnections(cmds.listRelatives(lights[0], shapes=True)[0]+'.intensity')[0] == 'keySkyLights')
cmds.undo()
check('light-undo', not cmds.objExists('keySkyLights') and not cmds.ls(lights=True))
res = la.create_light_array('sphere', 'point', size=10, bottom=False, name='half')
check('light-upper-half', all(cmds.xform(l, query=True, worldSpace=True, translation=True)[1] >= -1e-3 for l in res.changed[1:]))
res = la.create_light_array('plane', 'area', size=8, u_count=4, v_count=4, name='panel')
check('light-plane-area-scale', len(res.changed) == 17 and cmds.listConnections(res.changed[1]+'.scaleX')[0] == 'panelSkyLights')
la.create_light_array('cylinder', 'spot', size=5, height=2, name='ring')
check('light-cylinder-spot', cmds.attributeQuery('coneAngle', node='ringSkyLights', exists=True))
rejects('light-name-exists', la.create_light_array, 'plane', 'point', 10., 1., 2., 6, 6, True, 'panel')

# ---------------------------------------------------------------- diagnosis and namespaces
new()
cmds.createNode('transform', name='null1')
f = cmds.shadingNode('file', asTexture=True)
cmds.setAttr(f+'.fileTextureName', 'C:/missing/tex.png', type='string')
res = sd.diagnose_scene()
checks = {d['check'] for d in res.details}
check('diagnose-finds-issues', {'丢失贴图', '疑似临时节点'} <= checks)
ref_file = TMP/'ref.ma'
cmds.file(rename=str(ref_file))
cmds.polyCube(name='box')
cmds.file(save=True, type='mayaAscii')
new()
cmds.file(str(ref_file), reference=True, namespace='chr')
cmds.namespace(add='loose')
cmds.createNode('transform', name='loose:item')
res = sd.merge_namespaces(import_references=True)
check('namespaces-merged', cmds.objExists('|box') and cmds.objExists('|item') and not cmds.file(query=True, reference=True))
new()
rejects('namespaces-none', sd.merge_namespaces)

(ROOT/'reports/validation').mkdir(parents=True, exist_ok=True)
(ROOT/'reports/validation/batch025-render-tools.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'mtoa': cmds.pluginInfo('mtoa', query=True, version=True),
                'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
shutil.rmtree(TMP, ignore_errors=True)
print('PASSED', len(passed))
standalone.uninitialize()
