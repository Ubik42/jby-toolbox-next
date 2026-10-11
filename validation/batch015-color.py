import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_rebinding import hold_rebind_joints,rebind_selected_weights,clear_rebind_joints,TAG
from ubik_maya_tools.features.weight_selection import _node
report=dict(status='running',passed=[],legacy_executed=False)
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
 fn,path,comp,j,weights=skin_data(k,s);return j,weights,list(fn.getBlendWeights(path,comp))
def scene(missing=False):
 cmds.file(new=True,force=True);cmds.select(clear=True);root=cmds.joint(n='root',p=(-2,0,0));a=cmds.joint(n='boneA',p=(0,0,0));b=cmds.joint(n='boneB',p=(2,0,0));cmds.select(root);c=cmds.joint(n='boneC',p=(-1,2,0));cmds.select(b);end=cmds.joint(n='end',p=(2,1.5,0));j=cmds.ls([root,a,b,c,end],long=True);m=cmds.polyPlane(n='body',sx=4,sy=4,w=5,h=5,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j[:3] if missing else j,m,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];ordered=skin_data(k,s)[3];rng=random.Random(573);weights=[]
 for v in range(25):
  row=[rng.random() for n in ordered];total=sum(row);weights.extend(a/total for a in row)
 write_weights(k,s,weights,blend_weights=[v%7/6 for v in range(25)]);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');cmds.flushUndo();return m,s,k,j

def native(m,s,k,j,vertices,maximum=4,add=False):
 before=read(k,s);selection=cmds.ls(sl=True,long=True,flatten=True);cmds.undoInfo(openChunk=True,chunkName='referenceRebind')
 try:
  copy=cmds.duplicate(m,n='referenceCopy')[0];shape=cmds.listRelatives(copy,s=True,f=True)[0];source=cmds.skinCluster(j,copy,tsb=True,mi=maximum,nw=1,omi=True)[0];bound,weights,_=read(source,shape);count=len(bound)
  if add:
   for joint in j:
    if joint not in read(k,s)[0]:cmds.skinCluster(k,e=True,addInfluence=joint,weight=0,lockWeights=False)
  for v in vertices:cmds.skinPercent(k,s+f'.vtx[{v}]',transformValue=list(zip(bound,weights[v*count:(v+1)*count])),zeroRemainingInfluences=True)
  result=read(k,s)
 finally:cmds.undoInfo(closeChunk=True)
 cmds.undo();equal(read(k,s)[1],before[1]);cmds.select(selection);return result

def parity(actual,expected):
 ai,aw,ab=actual;ei,ew,eb=expected;count=len(aw)//len(ai)
 for v in range(count):
  try:equal([aw[v*len(ai)+ai.index(j)] for j in ei],ew[v*len(ei):(v+1)*len(ei)])
  except AssertionError:raise AssertionError((v,ai,aw[v*len(ai):(v+1)*len(ai)],ei,ew[v*len(ei):(v+1)*len(ei)]))
 equal(ab,eb)
def stable(k,s,j):return dict(nodes=ids(),weights=read(k,s),time=cmds.currentTime(q=True),selection=cmds.ls(sl=True,long=True,flatten=True),namespace=cmds.namespaceInfo(currentNamespace=True,absoluteName=True),namespaces=set(cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []),matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in j],locks=[cmds.getAttr(n+'.liw') if cmds.objExists(n+'.liw') else None for n in j],settings=[cmds.getAttr(k+'.'+a) for a in ('skinningMethod','normalizeWeights','maxInfluences','maintainMaxInfluences')])
def retained(before,k,s,j,allow_nodes=False):
 after=stable(k,s,j)
 for key in before:
  if key=='weights' or (allow_nodes and key=='nodes'):continue
  if allow_nodes and key=='locks':
   assert all(a==b if a is not None else b in (None,False) for a,b in zip(before[key],after[key]));continue
  assert before[key]==after[key],(key,before[key],after[key])
def fails(call,k,s,j):
 before=stable(k,s,j)
 try:call()
 except (ValueError,RuntimeError):parity(read(k,s),before['weights']);retained(before,k,s,j);assert cmds.undoInfo(q=True,state=True)
 else:raise AssertionError('Expected failure')
from ubik_maya_tools.features.weight_color_proxy import create_weight_color_proxy,update_weight_color_proxy,clear_weight_color_proxy,_records
from maya.api import OpenMaya as om

def mesh_fn(name):
 selection=om.MSelectionList();selection.add(name);path=selection.getDagPath(0)
 if path.node().hasFn(om.MFn.kTransform):path.extendToShape()
 return om.MFnMesh(path)

def colors(proxy):return [tuple(c)[:3] for c in mesh_fn(proxy).getVertexColors()]

def expected_colors(k,s,joint):
 from ubik_maya_tools.host.weight_color_node import weight_color
 ordered,weights,_=read(k,s);i=ordered.index(joint);return [weight_color(v) for v in weights[i::len(ordered)]]

def match_colors(proxy,expected):
 actual=colors(proxy)
 for a,b in zip(actual,expected):equal(a,b,1e-6)
 assert len(actual)==len(expected)

try:
 m,s,k,j=scene();before=stable(k,s,j);proxy=create_weight_color_proxy(j[1]).changed[0];match_colors(proxy,expected_colors(k,s,j[1]));assert cmds.getAttr(s+'.overrideEnabled') and not cmds.getAttr(s+'.overrideShading');assert cmds.getAttr(proxy+'|weightColorShape.overrideDisplayType')==2
 points=mesh_fn(s).getPoints();normals=mesh_fn(s).getVertexNormals(True);actual=mesh_fn(proxy).getPoints()
 for p,n,a in zip(points,normals,actual):equal(tuple(a)[:3],tuple(p+om.MVector(n)*-.03)[:3],1e-6)
 after=ids();cmds.undo();assert ids()==before['nodes'];parity(read(k,s),before['weights']);assert not cmds.getAttr(s+'.overrideEnabled');cmds.redo();assert ids()==after;match_colors(proxy,expected_colors(k,s,j[1]))
 report['passed'].append('source-gradient-normal-offset-reference-display-unchanged-weights-create-undo-redo')
 previous=colors(proxy);values=read(k,s)[1];values[6*5+1]=.91;write_weights(k,s,values);match_colors(proxy,expected_colors(k,s,j[1]));assert colors(proxy)!=previous;cmds.undo();assert colors(proxy)==previous;cmds.redo();match_colors(proxy,expected_colors(k,s,j[1]))
 report['passed'].append('live-direct-original-weight-edit-and-undo-redo-color-updates')
 cmds.setAttr(j[1]+'.rotateZ',25);a=mesh_fn(proxy).getPoints();p=mesh_fn(s).getPoints();n=mesh_fn(s).getVertexNormals(True)
 for pp,nn,aa in zip(p,n,a):equal(tuple(aa)[:3],tuple(pp+om.MVector(nn)*-.03)[:3],1e-6)
 driver=cmds.createNode('transform',n='meshDriver',skipSelect=True);cmds.parent(m,driver);cmds.setAttr(driver+'.translateX',3);cmds.setAttr(driver+'.rotateY',25);cmds.setAttr(driver+'.scaleZ',1.2);m=cmds.ls('body',long=True)[0];s=cmds.listRelatives(m,s=True,f=True)[0];equal(cmds.xform(proxy,q=True,ws=True,m=True),cmds.xform(m,q=True,ws=True,m=True));cmds.select(m+'.vtx[6]');update_weight_color_proxy(j[3],normal_offset=.1);match_colors(proxy,expected_colors(k,s,j[3]));cmds.undo();match_colors(proxy,expected_colors(k,s,j[1]));cmds.redo();match_colors(proxy,expected_colors(k,s,j[3]))
 report['passed'].append('live-joint-deformation-mesh-parent-transform-and-update-influence-offset-undo-redo')
 clear_weight_color_proxy();assert not cmds.objExists(proxy) and not _records();assert not cmds.getAttr(s+'.overrideEnabled') and cmds.getAttr(s+'.overrideShading');cmds.undo();assert cmds.objExists(proxy);match_colors(proxy,expected_colors(k,s,j[3]));cmds.redo();assert not _records()
 report['passed'].append('owned-proxy-clear-restore-original-display-undo-redo')
 m,s,k,j=scene();fn=mesh_fn(s);fn.setVertexColors(om.MColorArray([om.MColor((.2,.3,.4,1.))]*25),om.MIntArray(range(25)));oldcolors=colors(s);cmds.setAttr(s+'.overrideEnabled',True);cmds.setAttr(s+'.overrideShading',False);cmds.setAttr(s+'.overrideColor',13);proxy=create_weight_color_proxy(j[1],normal_offset=0).changed[0];assert colors(s)==oldcolors;match_colors(proxy,expected_colors(k,s,j[1]));clear_weight_color_proxy();assert colors(s)==oldcolors and cmds.getAttr(s+'.overrideEnabled') and not cmds.getAttr(s+'.overrideShading') and cmds.getAttr(s+'.overrideColor')==13
 report['passed'].append('preexisting-original-color-set-and-display-overrides-preserved')
 m,s,k,j=scene();cmds.skinCluster(k,e=True,removeInfluence=j[2]);cmds.select(m);proxy=create_weight_color_proxy(j[3]).changed[0];match_colors(proxy,expected_colors(k,s,j[3]));cmds.rename(j[3],'renamedBone');renamed=skin_data(k,s)[3][-2];update_weight_color_proxy(renamed);match_colors(proxy,expected_colors(k,s,renamed));cmds.rename(m,'renamedBody');cmds.select('renamedBody');clear_weight_color_proxy();assert not _records()
 report['passed'].append('sparse-logical-influence-identity-and-renamed-mesh-joint-cleanup')
 m,s,k,j=scene();proxy=create_weight_color_proxy(j[1]).changed[0];saved=ROOT/'local/color-proxy.ma';cmds.file(rename=str(saved));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(saved),open=True,force=True);s=cmds.listRelatives('body',s=True,f=True)[0];k=cmds.ls(type='skinCluster')[0];j=skin_data(k,s)[3];match_colors(proxy,expected_colors(k,s,j[1]));cmds.select('body');clear_weight_color_proxy();assert not _records()
 report['passed'].append('live-custom-node-and-owned-record-scene-save-reopen')
 m,s,k,j=scene();cmds.namespace(add='user');cmds.namespace(setNamespace=':user');proxy=create_weight_color_proxy(j[1]).changed[0];assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':user';clear_weight_color_proxy();assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':user';cmds.namespace(setNamespace=':')
 report['passed'].append('user-namespace-retained-and-world-root-owned-transform')
 m,s,k,j=scene();before=stable(k,s,j)
 for call in (lambda:create_weight_color_proxy('missing'),lambda:create_weight_color_proxy(j[1],float('nan')),lambda:update_weight_color_proxy(j[1])):fails(call,k,s,j)
 cmds.setAttr(s+'.overrideEnabled',lock=True);fails(lambda:create_weight_color_proxy(j[1]),k,s,j);cmds.setAttr(s+'.overrideEnabled',lock=False);instance=cmds.instance(m)[0];fails(lambda:create_weight_color_proxy(j[1],nodes=[instance]),k,s,j);cmds.delete(instance);cmds.select(m)
 report['passed'].append('invalid-influence-offset-missing-proxy-lock-and-instance-preflight')
 proxy=create_weight_color_proxy(j[1]).changed[0];fails(lambda:create_weight_color_proxy(j[1]),k,s,j);record,data=_records()[0];child=cmds.createNode('transform',parent=proxy,n='userChild',skipSelect=True);fails(lambda:clear_weight_color_proxy(),k,s,j);assert cmds.objExists(child);cmds.delete(child);cmds.select(m);cmds.setAttr(record+'.data',lock=True);fails(lambda:clear_weight_color_proxy(),k,s,j);cmds.setAttr(record+'.data',lock=False);clear_weight_color_proxy()
 report['passed'].append('duplicate-create-and-owned-record-lock-foreign-descendant-clear-rejections')
 m,s,k,j=scene();import ubik_maya_tools.features.weight_color_proxy as feature;original=feature._connect
 def injected(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('Injected after real connection creation')
 feature._connect=injected
 try:fails(lambda:create_weight_color_proxy(j[1]),k,s,j)
 finally:feature._connect=original
 assert not _records();report['passed'].append('real-connection-create-failure-atomic-owned-node-cleanup')
 m,s,k,j=scene();proxy=create_weight_color_proxy(j[1]).changed[0];old=colors(proxy);feature._connect=injected
 try:fails(lambda:update_weight_color_proxy(j[3]),k,s,j)
 finally:feature._connect=original
 assert colors(proxy)==old;clear_weight_color_proxy();report['passed'].append('update-after-real-reconnection-failure-atomic-original-color-restoration')
 m,s,k,j=scene();proxy=create_weight_color_proxy(j[1]).changed[0];foreign=cmds.createNode('network',n='userNetwork',skipSelect=True);cmds.addAttr(foreign,ln='proxy',at='message');cmds.connectAttr(proxy+'.message',foreign+'.proxy');fails(lambda:clear_weight_color_proxy(),k,s,j);cmds.disconnectAttr(proxy+'.message',foreign+'.proxy');clear_weight_color_proxy();assert cmds.objExists(foreign)
 report['passed'].append('foreign-output-connection-cleanup-reject-and-unrelated-user-node-preserved')
 m,s,k,j=scene();proxy=create_weight_color_proxy(j[1]).changed[0];cmds.delete(m);clear_weight_color_proxy(all_proxies=True);assert not cmds.objExists(proxy) and not _records();cmds.undo();assert cmds.objExists(proxy);cmds.undo();assert cmds.objExists(m)
 report['passed'].append('all-clear-orphaned-source-proxy-and-two-step-original-delete-undo')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch015-color.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
