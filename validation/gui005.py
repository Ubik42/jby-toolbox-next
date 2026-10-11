"""Real Maya UI actions, native cluster/wire painting and numeric weights."""
import json
import sys
import traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 GUI','status':'running','passed':[]}; window=None; panel_window=None

def finish(error=None):
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if window: window.close()
    if panel_window: cmds.deleteUI(panel_window,window=True)
    (ROOT/'reports/validation/ui005.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def run():
    global window,panel_window
    try:
        from ubik_maya_tools.host.qt import QtWidgets,wrap_instance
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.features.deformers import _weights
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow(); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2); window.resize(1000,850); window.show()
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id); window.parameters()
            assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-26-forms-and-registered-entrypoints')
        cmds.file(new=True,force=True)
        mesh=cmds.polyPlane(name='skinSource',width=4,height=4,subdivisionsX=2,subdivisionsY=2,constructionHistory=False)[0]
        target=cmds.duplicate(mesh,name='skinTarget')[0]; cmds.select(clear=True)
        joint=cmds.joint(name='skinJoint'); cmds.skinCluster(joint,mesh,toSelectedBones=True)
        window.choose_tool('skin.copy'); window.widgets['source'][1].setText(mesh)
        cmds.select(target); window.refresh_selection(); window.apply.click()
        assert cmds.ls(cmds.listHistory(target),type='skinCluster'),window.status.text()
        window.undo(); assert not cmds.ls(cmds.listHistory(target),type='skinCluster')
        report['passed'].append('skin-copy-button-bind-missing-and-undo')
        cmds.file(new=True,force=True)
        mesh=cmds.polyPlane(name='weightSurface',width=4,height=4,subdivisionsX=4,subdivisionsY=2,constructionHistory=False)[0]
        cluster,handle=cmds.cluster(mesh+'.vtx[*]',name='sourceCluster')
        target_cluster,target_handle=cmds.cluster(mesh+'.vtx[*]',name='targetCluster')
        shape=cmds.listRelatives(mesh,shapes=True,noIntermediate=True,fullPath=True)[0]
        for tool in ['cluster.falloff','cluster.mirror','cluster.copy']:
            window.choose_tool(tool); window.widgets['mesh'][1].setText(mesh)
            if tool=='cluster.copy':
                window.widgets['source'][1].setText(handle); window.widgets['target'][1].setText(target_handle)
            cmds.select(handle); window.refresh_selection(); window.apply.click()
            assert window.status.text().startswith('执行完成'),window.status.text()
            window.undo()
        report['passed'].append('falloff-mirror-copy-buttons-and-undo')
        panel_window=cmds.window(title='权重绘制检查',visible=False,widthHeight=(700,500))
        cmds.paneLayout(); panel=cmds.modelPanel(camera='top')
        viewport=wrap_instance(OpenMayaUI.MQtUtil.findWindow(panel_window))
        viewport.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        viewport.setGeometry(area.x()+700,area.y()+area.height()//2,700,500); viewport.show()
        cmds.setFocus(panel); cmds.select(mesh); cmds.viewFit(); app.processEvents(); cmds.refresh(force=True)
        for i in range(15): cmds.percent(cluster,mesh+f'.vtx[{i}]',value=i/14)
        before=_weights(cluster,shape)[1]
        window.choose_tool('cluster.paint'); window.widgets['mesh'][1].setText(mesh)
        cmds.select(handle); window.refresh_selection(); window.apply.click()
        app.processEvents()
        report['cluster_paint_diagnostic']={'selection':cmds.ls(selection=True,long=True),'context':cmds.currentCtx(),
            'attrSelected':cmds.artAttrCtx(cmds.currentCtx(),query=True,attrSelected=True)}
        assert cmds.contextInfo(cmds.currentCtx(),c=True)=='artAttr',window.status.text()
        token=cmds.artAttrCtx(cmds.currentCtx(),query=True,attrSelected=True)
        assert 'sourceCluster.weights' in token,token
        assert _weights(cluster,shape)[1]==before
        cmds.artAttrCtx(cmds.currentCtx(),edit=True,selectedattroper='absolute',value=.35)
        cmds.artAttrCtx(cmds.currentCtx(),edit=True,clear=True)
        report['cluster_flood_weights']=_weights(cluster,shape)[1]
        assert all(abs(w-.35)<1e-5 for w in _weights(cluster,shape)[1])
        assert all(abs(w-1)<1e-5 for w in _weights(target_cluster,shape)[1])
        cmds.undo(); assert _weights(cluster,shape)[1]==before
        cmds.undo(); assert cmds.ls(selection=True)==[handle]
        report['passed'].append('native-cluster-paint-selected-attribute-numeric-flood-only-target-weights-and-undo')
        cmds.setToolTo('selectSuperContext')
        curve=cmds.curve(name='wireCurve',degree=1,point=[(-2,0,0),(2,0,0)])
        wire=cmds.wire(mesh,wire=curve,name='testWire')[0]
        before=_weights(wire,shape)[1]
        window.choose_tool('wire.paint'); window.widgets['mesh'][1].setText(mesh)
        cmds.select(curve); window.refresh_selection(); window.apply.click()
        assert cmds.contextInfo(cmds.currentCtx(),c=True)=='artAttr',window.status.text()
        app.processEvents()
        token=cmds.artAttrCtx(cmds.currentCtx(),query=True,attrSelected=True)
        assert 'testWire.weights' in token,token
        assert _weights(wire,shape)[1]==before
        cmds.refresh(force=True)
        cmds.artAttrCtx(cmds.currentCtx(),edit=True,selectedattroper='absolute',value=.25)
        cmds.artAttrCtx(cmds.currentCtx(),edit=True,clear=True)
        report['wire_flood_weights']=_weights(wire,shape)[1]
        report['wire_paint_attribute']=token
        assert all(abs(w-.25)<1e-5 for w in _weights(wire,shape)[1])
        cmds.undo(); assert _weights(wire,shape)[1]==before
        report['passed'].append('native-wire-paint-correct-wire-attribute-numeric-flood-and-undo')
        app.processEvents(); window.grab().save(str(ROOT/'reports/images/workbench-weights.png'))
        cmds.undo(); assert cmds.ls(selection=True)==[curve]
        cmds.setToolTo('selectSuperContext'); finish()
    except Exception: finish(traceback.format_exc())

QtCore.QTimer.singleShot(1800,run)
