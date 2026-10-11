import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.scene_preparation import *
from ubik_maya_tools.host.skin_weights import skin_data
report=dict(status='running',passed=[],legacy_executed=False)
def fresh():cmds.file(new=True,f=True);cmds.select(clear=True);cmds.currentTime(7)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def points(n):return cmds.xform(n+'.vtx[*]',q=True,ws=True,t=True)
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-6 for x,y in zip(a,b)),(a,b)
def all_soft(n):
 from maya.api import OpenMaya as om
 selection=om.MSelectionList();selection.add(surface_shape(n,('mesh',)));fn=om.MFnMesh(selection.getDagPath(0));edges=om.MItMeshEdge(selection.getDagPath(0));smooth=True
 while not edges.isDone():
  if not edges.onBoundary() and not fn.isEdgeSmooth(edges.index()):smooth=False
  edges.next()
 return smooth
def failed(call):
 before=ids();selection=cmds.ls(sl=True,long=True);time=cmds.currentTime(q=True)
 try:call()
 except (ValueError,RuntimeError):assert ids()==before and cmds.ls(sl=True,long=True)==selection and cmds.currentTime(q=True)==time
 else:raise AssertionError('Expected failure')
def skinned():
 fresh();a=cmds.joint(n='root',p=(-1,0,0));b=cmds.joint(n='end',p=(1,0,0));m,h=cmds.polyPlane(n='mesh',sx=3,sy=3);k=cmds.skinCluster([a,b],m,tsb=True)[0];shape=cmds.listRelatives(m,s=True,ni=True,f=True)[0];return m,shape,k,[a,b],h
try:
 fresh();a=cmds.joint(n='root',p=(1,2,3));b=cmds.joint(n='child',p=(3,5,7));cmds.setAttr(b+'.scale',2,3,4);before=cmds.getAttr(b+'.translate')[0];scale_joint_positions(-2,nodes=[a,b]);equal(cmds.getAttr(b+'.translate')[0],[v*-2 for v in before]);equal(cmds.getAttr(b+'.scale')[0],(2,3,4));cmds.undo();equal(cmds.getAttr(b+'.translate')[0],before);cmds.redo();scale_joint_positions(0,nodes=[b]);equal(cmds.getAttr(b+'.translate')[0],(0,0,0))
 report['passed'].append('local-joint-position-multiplier-negative-zero-scale-retention-and-undo-redo')
 cmds.setAttr(a+'.tx',lock=True);failed(lambda:scale_joint_positions(2,nodes=[a,b]));cmds.setAttr(a+'.tx',lock=False);cmds.setKeyframe(a+'.tx',t=1,v=4);failed(lambda:scale_joint_positions(2,nodes=[a,b]));failed(lambda:scale_joint_positions(float('nan'),nodes=[b]))
 report['passed'].append('joint-locked-connected-and-non-finite-position-preflight')
 fresh();j=cmds.joint(n='joint');cmds.addAttr(j,ln='free',at='double');cmds.setAttr(j+'.free',2.3);cmds.addAttr(j,ln='text',dt='string');cmds.setAttr(j+'.text','Chinese text',type='string');cmds.addAttr(j,ln='locked',at='double');cmds.setAttr(j+'.locked',lock=True);cmds.addAttr(j,ln='driven',at='double');n=cmds.createNode('network');cmds.addAttr(n,ln='out',at='double');cmds.connectAttr(n+'.out',j+'.driven');cmds.addAttr(j,ln='triple',at='double3')
 for a in ('x','y','z'):cmds.addAttr(j,ln='triple'+a,at='double',p='triple')
 cmds.addAttr(j,ln='array',at='double',multi=True);cmds.setAttr(j+'.array[3]',4);cmds.setAttr(j+'.array[3]',lock=True);result=inspect_joint_attributes([j]);assert set(result.changed)=={'|'+j+'.free','|'+j+'.text','|'+j+'.triple'} and len(result.skipped)==3;before=ids();result=clear_joint_attributes([j]);assert not cmds.objExists(j+'.triple') and cmds.objExists(j+'.locked') and cmds.isConnected(n+'.out',j+'.driven');cmds.undo();assert ids()==before;assert cmds.getAttr(j+'.text')=='Chinese text' and cmds.getAttr(j+'.free')==2.3;cmds.redo();assert not cmds.objExists(j+'.free')
 report['passed'].append('custom-double-string-compound-array-lock-connection-inspection-delete-and-full-undo-redo')
 fresh();u=cmds.createNode('unknown',n='missingPlugin');n=cmds.createNode('network',n='known');cmds.addAttr(u,ln='out',at='message');cmds.addAttr(n,ln='source',at='message');cmds.lockNode(u,lock=False);cmds.connectAttr(u+'.out',n+'.source');cmds.lockNode(u,lock=True);before=ids();assert inspect_unknown_nodes().changed==[u];remove_unknown_nodes();assert not cmds.objExists(u) and cmds.objExists(n),(u,n,cmds.ls(type='unknown'),ids());cmds.undo();assert ids()==before and cmds.lockNode(u,q=True,lock=True)==[True] and cmds.isConnected(u+'.out',n+'.source');cmds.redo();assert not cmds.objExists(u)
 report['passed'].append('unknown-node-scene-query-delete-locked-node-and-connected-undo-redo')
 fresh();m,h=cmds.polyCube(n='mesh');cmds.setAttr(m+'.tx',3);cmds.setAttr(m+'.rz',20);cmds.setAttr(m+'.sx',1.3);cmds.setAttr(m+'.tx',lock=True);before=ids();wanted=points(m);oldmatrix=cmds.xform(m,q=True,m=True);cmds.select(m);result=prepare_meshes();assert all_soft(m);equal(points(m),wanted);assert cmds.getAttr(m+'.tx')==0 and cmds.getAttr(m+'.tx',lock=True) and not cmds.objExists(h);after=ids();cmds.undo();assert ids()==before;equal(cmds.xform(m,q=True,m=True),oldmatrix);cmds.redo();assert ids()==after,(ids()-after,after-ids(),cmds.ls(list(ids()-after),long=True),cmds.listHistory(m))
 report['passed'].append('mesh-history-freeze-world-geometry-original-channel-lock-and-undo-redo')
 m,s,k,j,h=skinned();cmds.setAttr(j[1]+'.rz',20);before=ids();wanted=points(m);oldweights=skin_data(k,s)[4];cmds.select(m);prepare_meshes();assert cmds.objExists(k) and not cmds.objExists(h);equal(points(m),wanted);equal(skin_data(k,s)[4],oldweights);after=ids();cmds.undo();assert ids()==before and cmds.objExists(h);equal(skin_data(k,s)[4],oldweights);cmds.redo();assert ids()==after and cmds.objExists(k) and not cmds.objExists(h),(cmds.ls(list(ids()-after),long=True),cmds.listHistory(m))
 report['passed'].append('non-deformer-history-cleanup-retains-skin-actual-deformation-weights-undo-redo')
 m,s,k,j,h=skinned();cmds.polyTriangulate(m);cmds.select(m);cmds.undoInfo(openChunk=True);cmds.polySoftEdge(s,a=180,ch=True);cmds.bakePartialHistory(m,prePostDeformers=True);wanted=points(m);nativeweights=skin_data(k,s)[4];cmds.undoInfo(closeChunk=True);cmds.undo();prepare_meshes();equal(points(m),wanted);equal(skin_data(k,s)[4],nativeweights)
 report['passed'].append('post-deformer-modeling-history-native-bake-and-weight-parity')
 m,s,k,j,h=skinned();cmds.setAttr(m+'.tx',lock=False);cmds.setAttr(m+'.ry',lock=False);cmds.setAttr(m+'.tx',4);cmds.setKeyframe(m+'.ry',t=1,v=20);cmds.select(m);old=cmds.xform(m,q=True,m=True);result=prepare_meshes();assert result.details;equal(cmds.xform(m,q=True,m=True),old);assert cmds.objExists(k)
 report['passed'].append('input-driven-skinned-transform-retained-while-normals-history-cleaned')
 m,s,k,j,h=skinned();cmds.setAttr(j[1]+'.ry',30);cmds.select(m);before=ids();wanted=points(m);prepare_meshes(remove_deformers=True);assert all_soft(m);assert not cmds.objExists(k);equal(points(m),wanted);cmds.undo();assert ids()==before and cmds.objExists(k);equal(points(m),wanted);cmds.redo();assert not cmds.objExists(k)
 report['passed'].append('explicit-remove-all-history-skin-snapshot-world-shape-and-complete-undo-redo')
 fresh();a,ah=cmds.polyCube(n='multipleUV');cmds.polyUVSet(a,create=True,uvSet='extra');b,bh=cmds.polyCube(n='normal');n=cmds.createNode('transform',n='empty');result=inspect_mesh_preparation(nodes=[a,b,n]);assert result.changed==['|normal'] and len(result.skipped)==2;result=prepare_meshes(nodes=[a,b,n]);assert cmds.objExists(ah) and not cmds.objExists(bh) and len(result.skipped)==2
 report['passed'].append('multiple-uv-and-non-mesh-skip-with-selected-mesh-only-cleanup')
 fresh();a,ah=cmds.polyCube(n='first');b,bh=cmds.polyCube(n='second');cmds.lockNode(bh,lock=True);failed(lambda:prepare_meshes(nodes=[a,b]));assert cmds.objExists(ah)
 report['passed'].append('later-target-history-lock-preflight-retains-all-earlier-meshes')
 fresh();a,ah=cmds.polyCube(n='first');b,bh=cmds.polyCube(n='second');original=cmds.bakePartialHistory;calls=[0]
 def fail(*args,**kwargs):
  calls[0]+=1
  if calls[0]==2:raise RuntimeError('Injected second native history bake failure')
  return original(*args,**kwargs)
 cmds.bakePartialHistory=fail
 try:failed(lambda:prepare_meshes(nodes=[a,b]))
 finally:cmds.bakePartialHistory=original
 assert cmds.objExists(ah) and cmds.objExists(bh);report['passed'].append('second-real-history-write-failure-rolls-back-entire-batch')
 fresh();m=cmds.polyCube(n='mesh',ch=False)[0];used=cmds.shadingNode('lambert',asShader=True,n='used');sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,n='usedSG');cmds.connectAttr(used+'.outColor',sg+'.surfaceShader');cmds.sets(m,e=True,forceElement=sg);file=cmds.shadingNode('file',asTexture=True,n='usedTexture');place=cmds.shadingNode('place2dTexture',asUtility=True,n='usedPlace');cmds.connectAttr(file+'.outColor',used+'.color');cmds.connectAttr(place+'.outUV',file+'.uvCoord');unused=cmds.shadingNode('lambert',asShader=True,n='unused');unusedsg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,n='unusedSG');cmds.connectAttr(unused+'.outColor',unusedsg+'.surfaceShader');dead=cmds.shadingNode('file',asTexture=True,n='unusedTexture');cmds.connectAttr(dead+'.outColor',unused+'.color');locked=cmds.shadingNode('lambert',asShader=True,n='protected');cmds.lockNode(locked,lock=True);before=ids();result=clean_unused_materials();assert {unused,unusedsg,dead}<=set(result.changed),(result.changed,[(n,cmds.listConnections(n,s=False,d=True)) for n in (unused,unusedsg,dead) if cmds.objExists(n)]);assert all(cmds.objExists(n) for n in (used,sg,file,place,locked,'lambert1','initialShadingGroup'));cmds.undo();assert ids()==before and cmds.isConnected(dead+'.outColor',unused+'.color');cmds.redo();assert not cmds.objExists(unused)
 report['passed'].append('unused-material-texture-shading-group-graph-deletion-assigned-shared-default-locked-retention-undo-redo')
 fresh();util=cmds.shadingNode('multiplyDivide',asUtility=True,n='sceneUtility');n=cmds.createNode('transform',n='driver');cmds.connectAttr(util+'.outputX',n+'.tx');a=cmds.shadingNode('lambert',asShader=True,n='namespaceShader');cmds.namespace(add='caller');cmds.namespace(set='caller');clean_unused_materials();assert cmds.objExists(util) and cmds.isConnected(util+'.outputX',n+'.tx');assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':caller';assert not cmds.objExists(':'+a);cmds.namespace(set=':')
 report['passed'].append('render-utility-used-by-non-shading-node-and-caller-namespace-retention')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-preparation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
