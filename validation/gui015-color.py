import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_rebinding import hold_rebind_joints,rebind_selected_weights,clear_rebind_joints,TAG
from ubik_maya_tools.features.weight_selection import _node
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
 fn,path,comp,j,weights=skin_data(k,s);return j,weights,list(fn.getBlendWeights(path,comp))
def scene(missing=False):
 cmds.setToolTo('selectSuperContext')
 if cmds.artAttrSkinPaintCtx('userSkinPaint',exists=True):cmds.deleteUI('userSkinPaint')
 cmds.file(new=True,force=True);cmds.selectMode(object=True);cmds.select(clear=True);root=cmds.joint(n='root',p=(-2,0,0));a=cmds.joint(n='boneA',p=(0,0,0));b=cmds.joint(n='boneB',p=(2,0,0));cmds.select(root);c=cmds.joint(n='boneC',p=(-1,2,0));cmds.select(b);end=cmds.joint(n='end',p=(2,1.5,0));j=cmds.ls([root,a,b,c,end],long=True);m=cmds.polyPlane(n='body',sx=4,sy=4,w=5,h=5,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j[:3] if missing else j,m,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];ordered=skin_data(k,s)[3];rng=random.Random(573);weights=[]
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

from maya import OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance

def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext')
 report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-color-gui.json',report),('ui015-color.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)

def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in (cmds.optionVar(q='SafeModeAllowedlistPaths') or [])
  m,s,k,j=scene();proxy=create_weight_color_proxy(j[1]).changed[0];match_colors(proxy,expected_colors(k,s,j[1]));cmds.connectAttr(j[1]+'.message',k+'.paintTrans',force=True);write_weights(k,s,read(k,s)[1]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[1],opacity=1.,selectedattroper='absolute',value=.7);cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,clear=True);match_colors(proxy,expected_colors(k,s,j[1]));after=colors(proxy);cmds.undo();match_colors(proxy,expected_colors(k,s,j[1]));cmds.redo();assert colors(proxy)==after;cmds.setToolTo('selectSuperContext');clear_weight_color_proxy()
  report['passed'].append('real-native-skin-paint-flood-live-proxy-color-and-undo-redo')
  m,s,k,j=scene();proxy=create_weight_color_proxy(j[3]).changed[0];cmds.setKeyframe(j[1],at='rotateZ',t=1,v=0);cmds.setKeyframe(j[1],at='rotateZ',t=10,v=35);cmds.currentTime(6);p=mesh_fn(s).getPoints();n=mesh_fn(s).getVertexNormals(True);a=mesh_fn(proxy).getPoints()
  for pp,nn,aa in zip(p,n,a):equal(tuple(aa)[:3],tuple(pp+om.MVector(nn)*-.03)[:3],1e-6)
  match_colors(proxy,expected_colors(k,s,j[3]));cmds.select(m);clear_weight_color_proxy();report['passed'].append('gui-animated-current-shape-offset-and-original-display-restoration')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())>=140
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all140-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  def bone(joint):cmds.select(joint);window.source_loaders['influence'].click();assert window.parameters()['influence']==joint
  m,s,k,j=scene();tool('weight.color_create');bone(j[1]);cmds.select(m+'.vtx[6]');apply();proxy=cmds.ls(type='ubikWeightColorProxy')[0];proxy=cmds.listConnections(proxy+'.outputMesh',s=False,d=True)[0];match_colors(proxy,expected_colors(k,s,j[1]));window.undo();assert not _records();cmds.redo();match_colors(proxy,expected_colors(k,s,j[1]))
  ui_report['passed'].append('native-create-button-influence-loader-selected-model-undo-redo')
  tool('weight.color_update');bone(j[3]);window.widgets['normal_offset'][1].setValue(.05);cmds.select(m+'.vtx[6]');apply();match_colors(proxy,expected_colors(k,s,j[3]));window.undo();match_colors(proxy,expected_colors(k,s,j[1]));cmds.redo();match_colors(proxy,expected_colors(k,s,j[3]))
  ui_report['passed'].append('native-update-button-bone-and-offset-controls-undo-redo')
  tool('weight.color_clear');apply();assert not _records();window.undo();assert _records();window.widgets['all_proxies'][1].setChecked(True);cmds.select(clear=True);apply();assert not _records()
  ui_report['passed'].append('selected-and-all-proxy-clear-buttons-original-display-and-undo')
  tool('weight.color_create');cmds.select(m);window.apply.click();assert window.status.text().startswith('工具未完成');bone(j[1]);cmds.select(m);apply();window.apply.click();assert window.status.text().startswith('工具未完成');tool('weight.color_update');bone(j[1]);cmds.select(m);apply();app.processEvents();window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-color.png'));clear_weight_color_proxy(all_proxies=True)
  ui_report['passed'].append('missing-bone-duplicate-proxy-feedback-narrow-layout-and-hidden-native-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
