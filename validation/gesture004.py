"""Send local Qt mouse events to an owned Maya viewport; no OS cursor moves."""
import json
import math
import sys
import traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtGui,QtWidgets

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 owned viewport / synthetic Qt mouse events','status':'running'}
session=None
viewport=None
panel_window=None
control_name=None
panel_name=None


def finish(error=None):
    if error: report.update(status='failed',error=error)
    else: report['status']='passed'
    if session: session.stop()
    if panel_window: cmds.deleteUI(panel_window,window=True)
    (ROOT/'reports/validation/gesture004.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)


def later(fn,delay):
    def guarded():
        try: fn()
        except Exception: finish(traceback.format_exc())
    QtCore.QTimer.singleShot(delay,guarded)


def setup():
    global viewport,session,panel_window,control_name,panel_name
    from ubik_maya_tools.host.qt import wrap_instance
    from ubik_maya_tools.host.drawing import DrawJointSession
    app=QtWidgets.QApplication.instance()
    host=wrap_instance(OpenMayaUI.MQtUtil.mainWindow()); host.hide()
    area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
    cmds.file(new=True,force=True)
    panel_window=cmds.window(title='绘制关节检查',widthHeight=(700,500),visible=False)
    cmds.paneLayout()
    panel=cmds.modelPanel(camera='persp')
    panel_name=panel
    qt_window=wrap_instance(OpenMayaUI.MQtUtil.findWindow(panel_window))
    qt_window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
    qt_window.setGeometry(area.x(),area.y()+area.height()//2,700,500)
    qt_window.show()
    control=cmds.modelPanel(panel,query=True,control=True)
    control_name=control
    panel_widget=wrap_instance(OpenMayaUI.MQtUtil.findControl(control))
    children=panel_widget.findChildren(QtWidgets.QWidget)
    report['widgets']=[{'class':w.metaObject().className(),'name':w.objectName(),'width':w.width(),'height':w.height()} for w in children if 'GL' in w.metaObject().className() or 'Editor' in w.metaObject().className()]
    viewport=next((w for w in children if 'GLWidget' in w.metaObject().className()),panel_widget)
    cmds.setFocus(panel)
    session=DrawJointSession(qt_window,segments=5,delete_curve=False,on_error=lambda text:report.update(conversion_error=text))
    session.start()
    report['context']=session.drawing_context
    later(lambda:stroke(0),600)


def stroke(index):
    global viewport
    from ubik_maya_tools.host.qt import wrap_instance
    panel_widget=wrap_instance(OpenMayaUI.MQtUtil.findControl(control_name))
    viewport=next((w for w in panel_widget.findChildren(QtWidgets.QWidget) if 'GLWidget' in w.metaObject().className()),panel_widget)
    report['event_widget']={'class':viewport.metaObject().className(),'name':viewport.objectName()}
    w,h=viewport.width(),viewport.height()
    point=QtCore.QPointF(w*(.25+.5*index/20),h*(.5+.12*math.sin(index/20*math.pi)))
    if index==0: kind=QtCore.QEvent.Type.MouseButtonPress; button=QtCore.Qt.MouseButton.LeftButton; buttons=button
    elif index==21: kind=QtCore.QEvent.Type.MouseButtonRelease; button=QtCore.Qt.MouseButton.LeftButton; buttons=QtCore.Qt.MouseButton.NoButton
    else: kind=QtCore.QEvent.Type.MouseMove; button=QtCore.Qt.MouseButton.NoButton; buttons=QtCore.Qt.MouseButton.LeftButton
    global_point=viewport.mapToGlobal(point.toPoint())
    event=QtGui.QMouseEvent(kind,point,QtCore.QPointF(global_point),button,buttons,QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(viewport,event)
    if index<21: later(lambda:stroke(index+1),30)
    else: later(check,1500)


def check():
    joints=cmds.ls(type='joint',long=True) or []
    curves=cmds.ls(type='nurbsCurve',long=True) or []
    report.update(joints=joints,curves=curves)
    assert len(joints)==6,(joints,curves,report.get('conversion_error'))
    assert curves
    from maya.api import OpenMaya as om,OpenMayaUI as omui
    selection=om.MSelectionList(); selection.add(curves[0]); fn=om.MFnNurbsCurve(selection.getDagPath(0))
    low,high=fn.knotDomain
    for joint,param in [(joints[0],low),(joints[-1],high)]:
        p=fn.getPointAtParam(param,om.MSpace.kWorld)
        actual=cmds.xform(joint,query=True,worldSpace=True,translation=True)
        assert max(abs(a-b) for a,b in zip(actual,[p.x,p.y,p.z]))<1e-4
    report['passed']=['native-pencil-viewport-press-drag-release-creates-curve-and-six-joints']
    folder=ROOT/'reports/images'
    cmds.refresh(force=True)
    image=om.MImage(); view=omui.M3dView.getM3dViewFromModelPanel(panel_name)
    view.readColorBuffer(image,True); image.writeToFile(str(folder/'native-drawing-viewport.png'),'png')
    cmds.file(rename=str(ROOT/'work/validation/batch004-native-drawing.ma')); cmds.file(save=True,type='mayaAscii')
    finish()


later(setup,1500)
