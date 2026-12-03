import sys,json,traceback,random
from pathlib import Path
from maya import cmds,OpenMayaUI
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],source_executed=False);window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui015-mirror.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(key):window.choose_tool('kk.slider');window.choose_tool(key)
def click():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
    fn,path,component,joints,values=skin_data(k,s);return values,list(fn.getBlendWeights(path,component))
def scene(method=2,raw=False,transform=False,generic=False):
    cmds.file(new=True,force=True);j=[]
    for i,p in enumerate(((-2,0,0),(2,0,0),(0,-2,0),(0,2,0),(0,0,-2),(0,0,2))):
        cmds.select(clear=True)
        if generic and i==0:
            n=cmds.createNode('transform',name='bone0');cmds.xform(n,t=p);cmds.addAttr(n,ln='type',dt='string');cmds.setAttr(n+'.type','custom',type='string');j.append(n)
        else:j.append(cmds.joint(name='bone'+str(i),position=p))
    m=cmds.polySphere(name='body',sx=8,sy=6,r=2,ch=False)[0]
    if transform:cmds.xform(m,t=(.25,-.25,.15),rotation=(10,20,30),scale=(1.2,.9,1.1))
    s=cmds.listRelatives(m,shapes=True,fullPath=True)[0];k=cmds.skinCluster(j[1:]+([] if generic else j[:1]),m,toSelectedBones=True,normalizeWeights=0,skinMethod=method)[0]
    if generic:cmds.skinCluster(k,edit=True,addInfluence=j[0],weight=0,lockWeights=False)
    count=cmds.polyEvaluate(m,v=True);rng=random.Random(87);weights=[]
    for vertex in range(count):
        row=[rng.random() for i in j];total=sum(row);weights.extend(v/total*(1.5 if raw else 1.) for v in row)
    write_weights(k,s,weights,blend_weights=[(v%7)/6 for v in range(count)]);j=skin_data(k,s)[3];cmds.select(m);cmds.flushUndo();return m,s,k,j,count
def expected(k,s,plane='YZ',inverse=False):
    cmds.copySkinWeights(sourceSkin=k,destinationSkin=k,mirrorMode=plane,mirrorInverse=inverse,influenceAssociation='oneToOne',normalize=True)
    result=read(k,s);cmds.undo();return result
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();trusted=cmds.optionVar(q='SafeModeAllowedlistPaths') or [];assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in trusted
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=133
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
        report['passed'].append('all133-native-forms-parameters-help-source-registration')
        for plane in ('YZ','XZ','XY'):
            for inverse in (False,True):
                m,s,k,j,count=scene();before=read(k,s);native=expected(k,s,plane,inverse);nodes=ids();tool('weight.mirror');w=window.widgets['plane'][1];w.setCurrentIndex(w.findData(plane));w=window.widgets['direction'][1];w.setCurrentIndex(w.findData('negative_to_positive' if inverse else 'positive_to_negative'));click();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);assert ids()==nodes;window.undo();equal(read(k,s)[0],before[0]);equal(read(k,s)[1],before[1]);cmds.redo();equal(read(k,s)[0],native[0])
        report['passed'].append('six-native-plane-direction-widget-button-results-and-workbench-undo-redo')
        m,s,k,j,count=scene();before=read(k,s);native=expected(k,s);cmds.setAttr(j[0]+'.translateY',2);pose=cmds.xform(j[0],q=True,ws=True,m=True);cmds.currentTime(13);cmds.select(m+'.vtx[3]',m+'.vtx[7]');selected=cmds.ls(sl=True,long=True,flatten=True);tool('weight.mirror');window.widgets['selected_only'][1].setChecked(True);click()
        for v in range(count):equal(read(k,s)[0][v*6:(v+1)*6],native[0][v*6:(v+1)*6] if v in (3,7) else before[0][v*6:(v+1)*6])
        assert cmds.currentTime(q=True)==13 and cmds.ls(sl=True,long=True,flatten=True)==selected;equal(cmds.xform(j[0],q=True,ws=True,m=True),pose);assert window.result.topLevelItemCount()==4;items=[window.result.topLevelItem(i) for i in range(4)];assert sum(any(item.child(i).text(0)=='双四元数混合权重' for i in range(item.childCount())) for item in items)==2;window.undo();equal(read(k,s)[0],before[0]);equal(read(k,s)[1],before[1]);equal(cmds.xform(j[0],q=True,ws=True,m=True),pose)
        report['passed'].append('partial-toggle-selected-row-tree-blend-child-pose-time-selection-and-workbench-undo')
        m,s,k,j,count=scene();before=read(k,s);native=expected(k,s);cmds.setAttr(k+'.blendWeights[0]',lock=True);tool('weight.mirror');window.widgets['mirror_blend'][1].setChecked(False);click();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],before[1]);window.undo();window.widgets['mirror_blend'][1].setChecked(True);nodes=ids();window.apply.click();assert window.status.text().startswith('工具未完成');equal(read(k,s)[0],before[0]);assert ids()==nodes
        report['passed'].append('blend-toggle-preserves-existing-values-and-locked-target-feedback-no-mutation')
        cmds.select(clear=True);window.apply.click();assert window.status.text().startswith('工具未完成');cmds.setAttr(k+'.blendWeights[0]',lock=False);cmds.select(m);tool('weight.mirror');click();window.refresh_selection();app.processEvents();window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-mirror.png'))
        report['passed'].append('empty-selection-feedback-narrow-layout-and-hidden-native-mirror-result-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
