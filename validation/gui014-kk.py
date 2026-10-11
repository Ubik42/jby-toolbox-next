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
    (ROOT/'reports/validation/ui014-kk.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(name):window.choose_tool('jt.create');window.choose_tool(name)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def circle(name='control'):return cmds.ls(cmds.circle(name=name,ch=False)[0],long=True)[0]
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.kk_controllers import _states
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==107
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-107-forms-default-parameters-kk-source-help')
        cmds.file(new=True,force=True);a=circle();b=circle('other');cmds.setAttr(a+'.translateX',lock=True,keyable=False);cmds.setAttr(b+'.scaleY',lock=True,keyable=False);cmds.select([a,b]);tool('kk.read_channels');before=ids();click();assert ids()==before and window.result.topLevelItemCount()==20
        states=[_states(n) for n in (a,b)];tool('kk.set_channels');window.widgets['locked_channels'][1].setText('tx rz v');click();assert all(cmds.getAttr(n+'.translateX',lock=True) and cmds.getAttr(n+'.rotateZ',lock=True) and not cmds.getAttr(n+'.scaleY',lock=True) for n in (a,b));window.undo();assert [_states(n) for n in (a,b)]==states
        report['passed'].append('read-result-twenty-channel-rows-text-lock-input-real-button-individual-undo')
        tool('kk.color');window.widgets['color'][1].setValue(17);click();assert cmds.getAttr(a+'.overrideColor')==17 and cmds.getAttr(b+'.overrideColor')==17;window.undo();assert not cmds.getAttr(a+'.overrideEnabled')
        cmds.setAttr(a+'.translateY',3);cmds.setAttr(b+'.rotateX',27);old=[cmds.xform(n,q=True,ws=True,m=True) for n in (a,b)];tool('kk.freeze');click();equal(cmds.getAttr(a+'.translate')[0],(0,0,0));assert [_states(n) for n in (a,b)]==states;window.undo();[equal(cmds.xform(n,q=True,ws=True,m=True),m) for n,m in zip((a,b),old)]
        report['passed'].append('root-color-spinbox-freeze-buttons-individual-state-world-transform-undo')
        for plane,axis in [('YZ',0),('XZ',1),('XY',2)]:
            cmds.file(new=True,force=True);a=circle();cmds.xform(a,t=(2,3,4));cmds.select(a);tool('kk.mirror');w=window.widgets['plane'][1];w.setCurrentIndex(w.findData(plane));before=ids();click();target=cmds.ls('|control_mirror',long=True)[0];expected=[2,3,4];expected[axis]*=-1;equal(cmds.xform(target,q=True,ws=True,t=True),expected);window.undo();assert ids()==before
            tool('kk.mirror');w=window.widgets['plane'][1];w.setCurrentIndex(w.findData(plane));window.widgets['copy'][1].setChecked(False);click();equal(cmds.xform(a,q=True,ws=True,t=True),expected);window.undo();equal(cmds.xform(a,q=True,ws=True,t=True),(2,3,4))
        report['passed'].append('three-plane-choice-and-copy-checkbox-six-real-mirror-button-modes-undo')
        for width,height in [(5,3),(0,3),(5,0),(0,0)]:
            cmds.file(new=True,force=True);tool('kk.slider');window.widgets['name'][1].setText('ui_slider');window.widgets['width'][1].setValue(width);window.widgets['height'][1].setValue(height);window.widgets['handle_size'][1].setValue(.5);before=ids();click();h='|ui_slider_border|ui_slider_handle';assert cmds.objExists(h) and cmds.transformLimits(h,q=True,tx=True)==[-width,width] and cmds.transformLimits(h,q=True,ty=True)==[-height,height];assert cmds.getAttr(h+'.translateX',lock=True)==(width==0) and cmds.getAttr(h+'.translateY',lock=True)==(height==0);window.undo();assert ids()==before
        report['passed'].append('slider-three-size-fields-two-dimensional-two-one-dimensional-fixed-modes-and-undo')
        cmds.file(new=True,force=True);a=circle();b=circle('target');cmds.setAttr(a+'.translateX',3);cmds.setAttr(b+'.translateY',4);cmds.select([a,b]);before=ids();tool('kk.combine');click();assert not cmds.objExists(a) and len(cmds.listRelatives(b,shapes=True))==2;window.undo();assert ids()==before
        report['passed'].append('source-first-target-second-combine-button-deletion-shape-transfer-undo')
        cmds.file(new=True,force=True);tool('kk.mirror');before=ids();window.apply.click();assert window.status.text().startswith('工具未完成') and ids()==before
        tool('kk.slider');window.widgets['width'][1].setValue(5);window.widgets['height'][1].setValue(3);click();window.refresh_selection();window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-kk-slider.png'))
        report['passed'].append('empty-selection-error-no-write-narrow-layout-native-widget-success-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
