import sys,json,traceback,random
from pathlib import Path
from maya import cmds,OpenMayaUI
from maya.api import OpenMaya as om
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_smoothing import smooth_skin_weights
scene_report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None

def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def read(k,s):
 fn,path,comp,j,weights=skin_data(k,s);return weights,list(fn.getBlendWeights(path,comp))
def contexts():return set(cmds.lsUI(contexts=True) or [])
def ids():return set(cmds.ls(long=True,uuid=True))
def scene(method=2,raw=False):
 cmds.setToolTo('selectSuperContext')
 if cmds.artAttrSkinPaintCtx('userSkinPaint',exists=True):cmds.deleteUI('userSkinPaint')
 cmds.file(new=True,force=True);cmds.selectMode(object=True);j=[]
 for i,p in enumerate(((-2,0,0),(2,0,0),(0,-2,0),(0,2,0))):cmds.select(clear=True);j.append(cmds.joint(name='bone'+str(i),p=p))
 m=cmds.polyPlane(name='body',sx=4,sy=4,w=4,h=4,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=method,mi=4,omi=False)[0];rng=random.Random(153);weights=[]
 for v in range(25):
  row=[rng.random() for i in j];total=sum(row);weights.extend(a/total*(1.5 if raw else 1) for a in row)
 write_weights(k,s,weights,blend_weights=[v%5/4 for v in range(25)]);j=skin_data(k,s)[3];cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');cmds.flushUndo();return m,s,k,j

def reference(k,s,j,vertices,active=None,iterations=1,strength=1.,respect=False):
 before=read(k,s);previous=cmds.currentCtx();ctx='referenceSkinSmooth';oldlocks=[cmds.getAttr(n+'.liw') for n in j];active=list(range(len(j))) if active is None else active
 if respect:active=[i for i in active if not oldlocks[i]]
 cmds.undoInfo(openChunk=True,chunkName='nativeReference')
 try:
  cmds.setAttr(k+'.normalizeWeights',1)
  for i,n in enumerate(j):cmds.setAttr(n+'.liw',i not in active)
  cmds.select([s+f'.vtx[{v}]' for v in vertices]);cmds.artAttrSkinPaintCtx(ctx,whichTool='skinWeights');cmds.setToolTo(ctx)
  for _ in range(iterations):
   for i in active:
    cmds.connectAttr(j[i]+'.message',k+'.paintTrans',force=True);cmds.artAttrSkinPaintCtx(ctx,e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[i],selectedattroper='smooth',opacity=strength);cmds.artAttrSkinPaintCtx(ctx,e=True,clear=True)
  for i,n in enumerate(j):cmds.setAttr(n+'.liw',bool(respect and oldlocks[i]))
  cmds.skinPercent(k,[s+f'.vtx[{v}]' for v in vertices],normalize=True);expected=read(k,s)
 finally:cmds.setToolTo(previous);cmds.deleteUI(ctx);cmds.undoInfo(closeChunk=True)
 cmds.undo();equal(read(k,s)[0],before[0]);return expected

def snapshot(k,s,j):
 return dict(weights=read(k,s)[0],blend=read(k,s)[1],nodes=ids(),contexts=contexts(),ctx=cmds.currentCtx(),selection=cmds.ls(sl=True,long=True,flatten=True),hilite=sorted(cmds.ls(hilite=True,long=True) or []),modes=[cmds.selectMode(q=True,**{f:True}) for f in ('object','component','hierarchical')],locks=[cmds.getAttr(n+'.liw') for n in j],settings=[cmds.getAttr(k+'.'+a) for a in ('normalizeWeights','skinningMethod','maxInfluences','maintainMaxInfluences')],time=cmds.currentTime(q=True),namespace=cmds.namespaceInfo(currentNamespace=True,absoluteName=True),namespaces=set(cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []),paint=cmds.listConnections(k+'.paintTrans',s=True,d=False,plugs=True) or [])
def retained(before,k,s,j):
 after=snapshot(k,s,j)
 for key in before:
  if key!='weights':assert after[key]==before[key],(key,after[key],before[key])
def fails(call,k,s,j):
 before=snapshot(k,s,j)
 try:call()
 except (ValueError,RuntimeError):equal(read(k,s)[0],before['weights']);retained(before,k,s,j);assert cmds.undoInfo(q=True,state=True)
 else:raise AssertionError('Expected rejection')

def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 if cmds.currentCtx().startswith('userSkinPaint'):cmds.setToolTo('selectSuperContext')
 scene_report['status']='failed' if error else 'passed';ui_report['status']='failed' if error else 'passed'
 if error:scene_report['error']=error;ui_report['error']=error
 for name,data in [('batch015-smooth.json',scene_report),('ui015-smooth.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)

def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();trusted=cmds.optionVar(q='SafeModeAllowedlistPaths') or [];assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in trusted
  m,s,k,j=scene();native=reference(k,s,j,[6,7,12]);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j);after=read(k,s)[0];assert any(abs(a-b)>1e-5 for a,b in zip(after,before['weights']));cmds.undo();equal(read(k,s)[0],before['weights']);cmds.redo();equal(read(k,s)[0],after);retained(before,k,s,j)
  scene_report['passed'].append('selected-native-flood-parity-unselected-rows-retained-owned-context-node-cleanup-undo-redo')
  for method in (0,1,2):
   m,s,k,j=scene(method);native=reference(k,s,j,list(range(25)));cmds.select(m);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  scene_report['passed'].append('whole-mesh-three-skinning-methods-native-parity-blend-and-settings-retained')
  m,s,k,j=scene();native=reference(k,s,j,[6,7,12],[3,1],3,.35);before=snapshot(k,s,j);smooth_skin_weights([j[3],j[1]],3,.35);equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  scene_report['passed'].append('explicit-influence-order-three-iterations-fractional-strength-native-parity')
  m,s,k,j=scene(raw=True);native=reference(k,s,j,[6,7,12]);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j);cmds.undo();equal(read(k,s)[0],before['weights'])
  scene_report['passed'].append('raw-source-selected-normalization-native-parity-original-normalize-setting-and-undo')
  m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);native=reference(k,s,j,[6,7,12]);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j);cmds.undo();equal(read(k,s)[0],before['weights']);assert cmds.getAttr(j[0]+'.liw');cmds.redo();equal(read(k,s)[0],native[0]);assert cmds.getAttr(j[0]+'.liw')
  scene_report['passed'].append('source-compatible-temporary-unlock-original-lock-restored-undo-redo')
  m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);native=reference(k,s,j,[6,7,12],respect=True);before=snapshot(k,s,j);smooth_skin_weights(respect_locks=True);equal(read(k,s)[0],native[0]);equal(read(k,s)[0][::4],before['weights'][::4]);retained(before,k,s,j)
  scene_report['passed'].append('respect-lock-option-preserves-locked-influence-native-parity')
  m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);cmds.setAttr(j[0]+'.liw',lock=True);before=snapshot(k,s,j);smooth_skin_weights(respect_locks=True);retained(before,k,s,j);fails(lambda:smooth_skin_weights(),k,s,j)
  scene_report['passed'].append('unchanged-locked-lock-attribute-respect-mode-allowed-default-override-preflight-reject')
  m,s,k,j=scene();native=reference(k,s,j,[6,7,12]);driver=cmds.group(empty=True,name='driver');cmds.parent(j,driver);j=skin_data(k,s)[3];cmds.setKeyframe(driver,at='rotateZ',t=1,v=0);cmds.setKeyframe(driver,at='rotateZ',t=9,v=40);cmds.currentTime(5);cmds.setAttr(j[0]+'.translateY',2);matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in j];point=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  for n,matrix in zip(j,matrices):equal(cmds.xform(n,q=True,ws=True,m=True),matrix)
  after=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);assert any(abs(a-b)>1e-5 for a,b in zip(point,after));cmds.undo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),point,1e-6);cmds.redo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),after,1e-6)
  scene_report['passed'].append('animated-parent-posed-joints-current-time-preserved-real-deformation-undo-redo')
  m,s,k,j=scene();cmds.connectAttr(j[2]+'.message',k+'.paintTrans',force=True);write_weights(k,s,read(k,s)[0]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[2],opacity=.27,selectedattroper='additive',radius=.63);cmds.selectMode(component=True);cmds.hilite(m);before=snapshot(k,s,j);properties={p:cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,**{p:True}) for p in ('opacity','radius','selectedattroper','influence')};smooth_skin_weights();retained(before,k,s,j)
  for p,v in properties.items():
   actual=cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,**{p:True})
   if p=='influence':assert cmds.ls(actual,long=True)==cmds.ls(v,long=True)
   else:assert actual==v,(p,actual,v)
  equal(list(om.MFnDoubleArrayData(skin_data(k,s)[0].findPlug('paintWeights',False).asMObject()).array()),read(k,s)[0][2::4]);cmds.undo();equal(read(k,s)[0],before['weights']);cmds.redo();retained(before,k,s,j)
  scene_report['passed'].append('existing-user-paint-context-properties-target-live-cache-component-mode-hilite-and-undo-redo')
  m,s,k,j=scene();cmds.skinCluster(k,e=True,removeInfluence=j[1]);j=skin_data(k,s)[3];native=reference(k,s,j,[6,7,12]);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  scene_report['passed'].append('sparse-logical-influence-indices-native-order-parity')
  m,s,k,j=scene();removed=j[0];cmds.skinCluster(k,e=True,removeInfluence=removed);cmds.skinCluster(k,e=True,addInfluence=removed,weight=0,lockWeights=False);j=skin_data(k,s)[3];initial=read(k,s)[0];values=[]
  for v in range(25):
   row=initial[v*4:(v+1)*4];mass=sum(row[:3]);last=.1+(v%5)*.12;values.extend([a/mass*(1-last) for a in row[:3]]+[last])
  write_weights(k,s,values);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');active=sorted(range(len(j)),key=lambda i:j[i].rsplit('|',1)[-1]);native=reference(k,s,j,[6,7,12],active);physical=reference(k,s,j,[6,7,12],list(range(len(j))));assert any(abs(a-b)>1e-6 for a,b in zip(native[0],physical[0]));before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  scene_report['passed'].append('source-alphabetical-default-influence-order-differs-from-physical-order-native-parity')
  m,s,k,j=scene();cmds.setAttr(k+'.maxInfluences',2);cmds.setAttr(k+'.maintainMaxInfluences',True);native=reference(k,s,j,[6,7,12]);before=snapshot(k,s,j);smooth_skin_weights();equal(read(k,s)[0],native[0]);retained(before,k,s,j)
  scene_report['passed'].append('native-maintain-maximum-influences-setting-parity')
  m,s,k,j=scene();cmds.namespace(add='user');cmds.namespace(setNamespace=':user');before=snapshot(k,s,j);smooth_skin_weights(nodes=[m+'.vtx[6]']);retained(before,k,s,j);cmds.namespace(setNamespace=':')
  scene_report['passed'].append('user-namespace-retained-unique-computation-namespace-cleaned')
  m,s,k,j=scene();cmds.setAttr(k+'.weightList[6].weights[0]',lock=True);fails(lambda:smooth_skin_weights(),k,s,j);cmds.setAttr(k+'.weightList[6].weights[0]',lock=False);cmds.setAttr(k+'.paintWeights',lock=True);fails(lambda:smooth_skin_weights(),k,s,j);cmds.setAttr(k+'.paintWeights',lock=False);cmds.lockNode(k,lock=True);fails(lambda:smooth_skin_weights(),k,s,j);cmds.lockNode(k,lock=False);instance=cmds.instance(m)[0];fails(lambda:smooth_skin_weights(nodes=[instance]),k,s,j);cmds.delete(instance)
  scene_report['passed'].append('weight-cache-node-lock-and-instance-preflight-no-scene-change')
  m,s,k,j=scene();original=cmds.artAttrSkinPaintCtx;calls=[0]
  def injected(*args,**kwargs):
   if kwargs.get('clear'):
    calls[0]+=1
    if calls[0]==2:raise RuntimeError('Injected after first real native flood')
   return original(*args,**kwargs)
  marker=cmds.createNode('transform',name='undoMarker',skipSelect=True);cmds.file(modified=False);cmds.artAttrSkinPaintCtx=injected
  try:fails(lambda:smooth_skin_weights(),k,s,j)
  finally:cmds.artAttrSkinPaintCtx=original
  assert calls[0]==2 and not cmds.file(q=True,modified=True)
  cmds.undo();assert not cmds.objExists(marker);cmds.redo();assert cmds.objExists(marker)
  scene_report['passed'].append('after-first-native-flood-failure-cleanup-original-weights-and-existing-undo-history-retained')
  m,s,k,j=scene();import ubik_maya_tools.features.skin_editing as editing;original=editing.write_weights
  def injected(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('Injected after real original write')
  cmds.setAttr(j[0]+'.liw',True);editing.write_weights=injected
  try:fails(lambda:smooth_skin_weights(),k,s,j)
  finally:editing.write_weights=original
  scene_report['passed'].append('after-original-commit-failure-atomic-weight-lock-and-cache-rollback')
  m,s,k,j=scene()
  for call in (lambda:smooth_skin_weights(strength=0),lambda:smooth_skin_weights(iterations=0),lambda:smooth_skin_weights(influences=[j[0],j[0]]),lambda:smooth_skin_weights(influences=['missingJoint'])):fails(call,k,s,j)
  cmds.setAttr(k+'.weightList[24].weights[0]',lock=True);before=snapshot(k,s,j);smooth_skin_weights(nodes=[m+'.vtx[6]']);retained(before,k,s,j)
  scene_report['passed'].append('invalid-arguments-reject-unselected-locked-weight-row-allowed')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())==134
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all134-native-form-parameter-help-source-registration')
  def tool():window.choose_tool('kk.slider');window.choose_tool('weight.smooth')
  m,s,k,j=scene();native=reference(k,s,j,[6,7,12]);before=read(k,s)[0];tool();window.apply.click();assert not window.status.text().startswith('工具未完成');equal(read(k,s)[0],native[0]);assert window.result.topLevelItemCount()==6;window.undo();equal(read(k,s)[0],before);cmds.redo();equal(read(k,s)[0],native[0])
  ui_report['passed'].append('native-workbench-default-smooth-button-selected-result-rows-and-undo-redo')
  m,s,k,j=scene();native=reference(k,s,j,[6,7,12],[3,1],2,.4);tool();cmds.select(j[3],j[1]);window.source_loaders['influences'].click();assert window.parameters()['influences']==[j[3],j[1]];cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');window.widgets['iterations'][1].setValue(2);window.widgets['strength'][1].setValue(.4);window.apply.click();assert not window.status.text().startswith('工具未完成');equal(read(k,s)[0],native[0])
  ui_report['passed'].append('influence-list-loader-order-repeat-strength-widgets-native-result')
  m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);before=read(k,s)[0];tool();window.widgets['respect_locks'][1].setChecked(True);window.apply.click();assert not window.status.text().startswith('工具未完成');equal(read(k,s)[0][::4],before[::4]);assert cmds.getAttr(j[0]+'.liw');window.undo();equal(read(k,s)[0],before);cmds.select(clear=True);window.apply.click();assert window.status.text().startswith('工具未完成')
  ui_report['passed'].append('respect-lock-checkbox-native-feedback-and-empty-selection-error')
  cmds.select(m+'.vtx[6]');tool();window.apply.click();app.processEvents();window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-smooth.png'))
  ui_report['passed'].append('narrow-layout-and-hidden-native-smooth-numeric-result-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
