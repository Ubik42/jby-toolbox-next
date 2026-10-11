import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.scene_preparation import clean_unused_materials,_shading_types
report=dict(status='running',passed=[],legacy_executed=False)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def fresh():cmds.file(new=True,f=True);cmds.select(clear=True)
def attr(node):
 for a in ('outFloat','outValue','output','outColor','out'):
  if cmds.attributeQuery(a,node=node,exists=True):return node+'.'+a
 raise AssertionError(cmds.listAttr(node))
try:
 cmds.loadPlugin('lookdevKit',quiet=True);types=cmds.pluginInfo('lookdevKit',q=True,dependNode=True);assert len(types)==18;recognized=_shading_types();assert all(t in recognized for t in types);report['plugin_types']={t:cmds.getClassification(t) for t in types}
 fresh();nodes=[cmds.createNode(t,n='unused_'+t) for t in types];before=ids();cmds.flushUndo();r=clean_unused_materials();assert all(n in r.changed and not cmds.objExists(n) for n in nodes);cmds.undo();assert ids()==before;cmds.redo();assert all(not cmds.objExists(n) for n in nodes)
 report['passed'].append('all-eighteen-installed-lookdevKit-orphan-utility-and-texture-types-full-uuid-undo-redo')
 fresh();value=cmds.createNode('floatConstant',n='usedValue');shader=cmds.shadingNode('lambert',asShader=True,n='usedShader');sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,n='usedSG');cmds.connectAttr(attr(value),shader+'.diffuse');cmds.connectAttr(shader+'.outColor',sg+'.surfaceShader');mesh=cmds.polyPlane(ch=False)[0];cmds.sets(mesh,e=True,forceElement=sg);clean_unused_materials();assert all(cmds.objExists(n) for n in (value,shader,sg));cmds.sets(mesh,e=True,forceElement='initialShadingGroup');before=ids();cmds.flushUndo();clean_unused_materials();assert all(not cmds.objExists(n) for n in (value,shader,sg));cmds.undo();assert ids()==before and cmds.isConnected(attr(value),shader+'.diffuse')
 report['passed'].append('assigned-plugin-upstream-chain-retained-then-unassigned-network-deleted-and-connected-undo')
 fresh();value=cmds.createNode('floatConstant',n='controllerDriver');target=cmds.createNode('transform',n='driven');cmds.connectAttr(attr(value),target+'.translateX');clean_unused_materials();assert cmds.objExists(value) and cmds.isConnected(attr(value),target+'.translateX')
 report['passed'].append('plugin-utility-driving-nonshading-scene-object-retained')
 fresh();locked=cmds.createNode('colorMath',n='lockedPlugin');cmds.lockNode(locked,lock=True);unlocked=cmds.createNode('colorMath',n='unusedPlugin');before=ids();cmds.flushUndo();clean_unused_materials();assert cmds.objExists(locked) and not cmds.objExists(unlocked);cmds.undo();assert ids()==before and cmds.lockNode(locked,q=True,lock=True)[0]
 report['passed'].append('locked-plugin-node-retained-and-unlocked-orphan-deletion-undo')
 fresh();camera=cmds.camera()[0];light=cmds.directionalLight();globals_before=cmds.ls(type='renderGlobals');clean_unused_materials();assert cmds.objExists(camera) and cmds.objExists(light) and cmds.ls(type='renderGlobals')==globals_before
 report['passed'].append('camera-light-render-globals-and-default-networks-preserved')
 fresh();u=cmds.createNode('multiplyDivide',n='builtinOrphan');p=cmds.createNode('colorCorrect',n='pluginOrphan');before=ids();cmds.flushUndo();clean_unused_materials();assert not cmds.objExists(u) and not cmds.objExists(p);cmds.undo();assert ids()==before
 report['passed'].append('builtin-shader-math-operation-and-plugin-utility-color-classifications-both-cleaned')
 from ubik_maya_tools.features.workbench_shelf import manage_workbench_shelf
 try:manage_workbench_shelf()
 except ValueError:pass
 else:raise AssertionError('Expected batch GUI requirement')
 report['passed'].append('shelf-operation-requires-real-Maya-interface')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-shelf-render.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
