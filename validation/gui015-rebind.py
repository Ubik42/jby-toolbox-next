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

from maya import OpenMayaUI
from maya.api import OpenMaya as om
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance

def paint_state(k):
 return dict(ctx=cmds.currentCtx(),contexts=set(cmds.lsUI(contexts=True) or []),hilite=sorted(cmds.ls(hilite=True,long=True) or []),modes=[cmds.selectMode(q=True,**{f:True}) for f in ('object','component','hierarchical')],target=cmds.listConnections(k+'.paintTrans',s=True,d=False,plugs=True) or [],properties={p:cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,**{p:True}) for p in ('opacity','radius','selectedattroper')},influence=cmds.ls(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,influence=True),long=True))

def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext')
 report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-rebind-gui.json',report),('ui015-rebind.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)

def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in (cmds.optionVar(q='SafeModeAllowedlistPaths') or [])
  m,s,k,j=scene();expected=native(m,s,k,j,[6,7,12]);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j);cmds.undo();parity(read(k,s),before['weights']);cmds.redo();parity(read(k,s),expected)
  report['passed'].append('native-gui-compute-parity-original-state-and-undo-redo')
  for missing in (False,True):
   m,s,k,j=scene(missing);ordered=skin_data(k,s)[3];active=ordered[1];cmds.connectAttr(active+'.message',k+'.paintTrans',force=True);write_weights(k,s,read(k,s)[1]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=active,opacity=.27,selectedattroper='additive',radius=.63);cmds.selectMode(component=True);cmds.hilite(m);before=paint_state(k);old=read(k,s);selection=cmds.ls(sl=True,long=True,flatten=True);rebind_selected_weights(joints=j,keep_joints=False);assert paint_state(k)==before,(missing,{key:(before[key],paint_state(k)[key]) for key in before if before[key]!=paint_state(k)[key]});assert cmds.ls(sl=True,long=True,flatten=True)==selection
   current=read(k,s);index=current[0].index(active);equal(list(om.MFnDoubleArrayData(skin_data(k,s)[0].findPlug('paintWeights',False).asMObject()).array()),current[1][index::len(current[0])]);cmds.undo();parity(read(k,s),old);assert paint_state(k)==before,(missing,{key:(before[key],paint_state(k)[key]) for key in before if before[key]!=paint_state(k)[key]});cmds.redo();parity(read(k,s),current);assert paint_state(k)==before
  report['passed'].append('existing-paint-context-properties-cache-component-hilite-selection-preserved-with-and-without-new-influences-undo-redo')
  m,s,k,j=scene();panels=cmds.getPanel(type='modelPanel');states={}
  for i,p in enumerate(panels):
   cmds.isolateSelect(p,state=bool(i%2));states[p]=cmds.isolateSelect(p,q=True,state=True)
  rebind_selected_weights(joints=j,keep_joints=False);assert states=={p:cmds.isolateSelect(p,q=True,state=True) for p in panels}
  report['passed'].append('actual-model-panel-isolation-state-retained')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())==137
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all137-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  m,s,k,j=scene();expected=native(m,s,k,j,[6,7,12]);tool('weight.hold_rebind');cmds.select(j);window.source_loaders['joints'].click();assert window.parameters()['joints']==j;apply();assert _node(TAG);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');old=read(k,s);tool('weight.rebind');assert window.parameters()['keep_joints'];apply();parity(read(k,s),expected);assert _node(TAG);window.undo();parity(read(k,s),old);cmds.redo();parity(read(k,s),expected)
  ui_report['passed'].append('joint-loader-record-default-retain-and-rebind-button-native-parity-undo-redo')
  tool('weight.rebind');window.widgets['keep_joints'][1].setChecked(False);old=read(k,s);apply();assert not _node(TAG);window.undo();assert _node(TAG);parity(read(k,s),old);tool('weight.clear_rebind');apply();assert not _node(TAG);window.undo();assert _node(TAG)
  ui_report['passed'].append('clear-after-rebind-checkbox-and-clear-record-button-undo')
  m,s,k,j=scene(True);expected=native(m,s,k,j,[6,7,12],maximum=2,add=True);tool('weight.rebind');cmds.select(j);window.source_loaders['joints'].click();window.widgets['max_influences'][1].setValue(2);window.widgets['keep_joints'][1].setChecked(False);window.widgets['add_missing'][1].setChecked(False);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');old=read(k,s);window.apply.click();assert window.status.text().startswith('工具未完成');parity(read(k,s),old);window.widgets['add_missing'][1].setChecked(True);apply();parity(read(k,s),expected);window.undo();parity(read(k,s),old)
  ui_report['passed'].append('explicit-joint-loader-maximum-widget-disabled-add-error-and-enabled-add-native-result')
  tool('weight.rebind');cmds.select(clear=True);window.apply.click();assert window.status.text().startswith('工具未完成');tool('weight.hold_rebind');window.apply.click();assert window.status.text().startswith('工具未完成');tool('weight.rebind');window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-rebind.png'))
  ui_report['passed'].append('empty-selection-feedback-and-narrow-hidden-native-layout-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
