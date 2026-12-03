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
    (ROOT/'reports/validation/ui013-corrective.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.target_symmetry import _points
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=76
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-76-forms-defaults-and-parameter-parsing')
        cmds.file(new=True,force=True);b=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];cmds.select(clear=True);j=cmds.joint(name='arm_l_joint');cmds.select(clear=True);other=cmds.joint(name='arm_r_joint');cmds.setAttr(other+'.jointOrientY',180);skin=cmds.skinCluster(j,other,b,toSelectedBones=True)[0]
        for i,p in enumerate(_points(b,'object')):cmds.skinPercent(skin,b+f'.vtx[{i}]',transformValue=[(j,1 if p[0]<0 else 0),(other,0 if p[0]<0 else 1)])
        cmds.setAttr(j+'.rotateZ',45)
        def load(field,node):cmds.select(node);window.source_loaders[field].click()
        def choose(key,meta):window.choose_tool(key);load('record',meta)
        window.choose_tool('corrective.sculpt');load('mesh',b);load('driver',j);before=set(cmds.ls(uuid=True));click();meta=next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='corrective-sculpt-v1');s=cmds.listRelatives(cmds.listConnections(meta+'.sculpt',s=True,d=False,shapes=True)[0],parent=True,fullPath=True)[0]
        assert not cmds.getAttr(b+'.visibility');window.undo();assert set(cmds.ls(uuid=True))==before and cmds.getAttr(b+'.visibility');cmds.redo();assert cmds.objExists(s)
        report['passed'].append('role-model-joint-loaders-sculpt-button-pose-record-original-hide-and-full-undo-redo')
        cmds.setAttr(j+'.rotateZ',10);choose('corrective.restore_pose',meta);click();assert cmds.getAttr(j+'.rotateZ')==45;window.undo();assert cmds.getAttr(j+'.rotateZ')==10;cmds.redo();cmds.move(0,.7,0,s+'.vtx[10]',r=True,os=True);expected=_points(s,'object');baseline=_points(b,'object')
        report['passed'].append('restore-recorded-pose-button-actual-driver-angle-and-undo')
        choose('corrective.generate',meta);window.widgets['mirror'][1].setChecked(True);load('mirror_joint',other);before=set(cmds.ls(uuid=True));click();assert not cmds.objExists(s);assert max(abs(x-y) for p,q in zip(_points(b,'object'),expected) for x,y in zip(p,q))<.0001;window.undo();assert set(cmds.ls(uuid=True))==before and cmds.objExists(s);cmds.redo();node=cmds.ls(type='blendShape')[0];assert cmds.getAttr(node+'.weight',multiIndices=True)==[0,1]
        app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-corrective.png'))
        cmds.setAttr(j+'.rotateZ',0);cmds.setAttr(other+'.rotateZ',45);point=_points(b,'object')[14];assert max(abs(x-y) for x,y in zip(point,[-expected[10][0],expected[10][1],expected[10][2]]))<.0001
        cmds.setAttr(other+'.rotateZ',0);cmds.setAttr(j+'.rotateZ',45)
        report['passed'].append('generate-with-mirror-button-real-original-and-peer-skinned-model-results-full-undo-redo')
        choose('corrective.key',meta);window.widgets['angle'][1].setValue(22.5);window.widgets['value'][1].setValue(.8);click();window.undo();cmds.setAttr(j+'.rotateZ',22.5);assert abs(cmds.getAttr(node+'.weight[0]')-.5)<1e-6;click();assert abs(cmds.getAttr(node+'.weight[0]')-.8)<1e-6
        choose('corrective.weight',meta);window.widgets['value'][1].setValue(.3);window.apply.click();assert window.status.text().startswith('工具未完成') and abs(cmds.getAttr(node+'.weight[0]')-.8)<1e-6
        source=cmds.listConnections(node+'.weight[0]',s=True,d=False,plugs=True)[0];cmds.disconnectAttr(source,node+'.weight[0]');click();assert abs(cmds.getAttr(node+'.weight[0]')-.3)<1e-6;window.undo();assert abs(cmds.getAttr(node+'.weight[0]')-.8)<1e-6
        report['passed'].append('driven-key-edit-and-undo-buttons-connected-weight-protection-manual-weight-button-and-undo')
        window.choose_tool('corrective.sculpt');cmds.select(clear=True);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();report['passed'].append('empty-role-model-error-feedback-and-narrow-layout')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
