import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]};window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui013-divider.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features import blend_divider as d
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==71
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-71-forms-and-defaults')
        def scene(surface=False):
            cmds.file(new=True,force=True);b=(cmds.nurbsPlane(axis=(0,1,0),width=4,lengthRatio=1,patchesU=4,patchesV=2,degree=3,constructionHistory=False) if surface else cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4,constructionHistory=False))[0];t=cmds.duplicate(b,name='sculpt')[0]
            g=d._geometry(t)
            for c in g[2]:cmds.move(0,1,0,g[0]+c,relative=True,objectSpace=True)
            return b,t
        def load(field,node):cmds.select(node);window.source_loaders[field].click()
        def guides(b,t):
            window.choose_tool('target.division_guides');load('base',b);load('target',t);window.widgets['divisions'][1].setValue(3);click()
            return next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='blend-division-v1')
        def equal(b,t):
            assert all(max(abs(x-y) for x,y in zip(p,q))<1e-5 for p,q in zip(d._geometry(b)[3],d._geometry(t)[3]))
        b,t=scene();before=set(cmds.ls(uuid=True));meta=guides(b,t);window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        middle=d._role_at(meta,'guides',1);cmds.setAttr(middle+'.translateX',.6)
        report['passed'].append('base-target-loaders-three-guides-button-and-full-create-undo-redo')
        window.choose_tool('target.divide');load('record',meta);window.widgets['positive_direction'][1].setChecked(False);before=set(cmds.ls(uuid=True));click();assert not cmds.objExists(meta);window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        controls=[n for n in cmds.ls(type='transform',long=True) if cmds.attributeQuery('Neg_Y',node=n,exists=True)];assert len(controls)==3
        for c in controls:cmds.setAttr(c+'.translateY',-1)
        equal(b,t);app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-blend-divider.png'))
        report['passed'].append('divide-button-negative-slider-controls-real-model-reconstruction-build-undo-redo')
        for c in controls:cmds.setAttr(c+'.translateY',0)
        node=cmds.ls(type='blendShape')[0];meta=guides(b,t);window.choose_tool('target.divide');load('record',meta);load('blendshape',node);cmds.select(controls);window.source_loaders['controllers'].click();window.widgets['create_controls'][1].setChecked(False);click()
        assert cmds.getAttr(node+'.weight',size=True)==6
        for c in controls:cmds.setAttr(c+'.translateY',1)
        equal(b,t);assert len([n for n in cmds.ls(type='transform') if cmds.attributeQuery('Neg_Y',node=n,exists=True)])==3
        report['passed'].append('existing-deformer-and-multiple-controller-loaders-append-positive-targets-without-extra-controls')
        b,t=scene(True);meta=guides(b,t);window.choose_tool('target.divide');load('record',meta);window.widgets['create_controls'][1].setChecked(False);click()
        node=cmds.ls(type='blendShape')[0]
        for i in range(3):cmds.setAttr(node+f'.weight[{i}]',1)
        equal(b,t);report['passed'].append('open-nurbs-ribbon-guides-and-divide-buttons-native-surface-reconstruction')
        b,t=scene();meta=guides(b,t);cmds.setAttr(d._role_at(meta,'guides',1)+'.translateX',-2);window.choose_tool('target.divide');load('record',meta);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before
        window.choose_tool('target.division_guides');cmds.select(clear=True);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();report['passed'].append('crossed-guides-and-empty-target-errors-without-scene-writes-and-narrow-layout')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
