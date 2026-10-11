"""Live selected-vertex inspection and explicit influence editing controls."""
from ..host.qt import QtCore,QtWidgets
from ..host.scene import commands,atomic_undo_group
from ..host.vertex_priority import VertexPriority
from ..features.skin_editing import inspect_weights,set_weight,normalize_weights

ROLE=QtCore.Qt.ItemDataRole.UserRole

class SkinInspector(QtWidgets.QWidget):
    def __init__(self,window):
        super().__init__(window);self.window=window;self.nodes=[];self.weights={};self.joint_uuid=None;self.signature=None;self.building=False;self.owned=set();self.priority=VertexPriority();self.closed=False
        layout=QtWidgets.QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        toggles=QtWidgets.QGridLayout();layout.addLayout(toggles)
        self.auto=QtWidgets.QCheckBox('随选择和权重变化刷新');self.auto.setChecked(True)
        self.sync=QtWidgets.QCheckBox('在视口同步选择骨骼')
        self.color=QtWidgets.QCheckBox('显示所选骨骼的权重颜色')
        self.vertex_first=QtWidgets.QCheckBox('优先选择模型顶点');self.vertex_first.setChecked(True)
        for index,widget in enumerate((self.auto,self.sync,self.color,self.vertex_first)):toggles.addWidget(widget,index//2,index%2)
        self.joint_label=QtWidgets.QLabel('请在权重表中选择一个骨骼。');self.joint_label.setWordWrap(True);layout.addWidget(self.joint_label)
        edit=QtWidgets.QHBoxLayout();layout.addLayout(edit)
        self.mode=QtWidgets.QComboBox()
        for label,value in [('设置','set'),('增加','add'),('减少','subtract')]:self.mode.addItem(label,value)
        self.value=QtWidgets.QDoubleSpinBox();self.value.setRange(0.,1.);self.value.setDecimals(8);self.value.setValue(.35);self.value.setAccessibleName('所选骨骼的权重值')
        self.normalized=QtWidgets.QCheckBox('写入后归一化')
        self.apply=QtWidgets.QPushButton('写入所选顶点');self.apply.setEnabled(False)
        for widget in (self.mode,self.value,self.normalized,self.apply):edit.addWidget(widget)
        note=QtWidgets.QLabel('工具保留模型已有的颜色代理。用户写入的值会应用到当前所选的全部顶点。');note.setWordWrap(True);layout.addWidget(note)
        self.auto.toggled.connect(lambda enabled:self.refresh(force=enabled))
        self.color.toggled.connect(self.color_toggled)
        self.vertex_first.toggled.connect(self.priority.enable)
        self.apply.clicked.connect(self.apply_weight)
        self.priority.enable(True)

    def selection_nodes(self):
        from ..features.attachments import surface_shape
        cmds=commands();result=[]
        for item in cmds.ls(sl=True,long=True,flatten=True) or []:
            objects=cmds.ls(item,long=True,objectsOnly=True) or []
            if len(objects)==1 and cmds.nodeType(objects[0])=='joint':continue
            base,separator,suffix=item.partition('.')
            try:shape=surface_shape(base,('mesh',))
            except (ValueError,RuntimeError):result.append(item);continue
            result.append(shape+separator+suffix)
        return result

    def refresh(self,force=False):
        if self.closed or (not force and not self.auto.isChecked()) or self.window.scene_changing:return
        try:
            nodes=self.selection_nodes();result=inspect_weights(nodes=nodes,**self.window.parameters())
            signature=(tuple(nodes),result.weights)
            if not force and signature==self.signature:return
            old_nodes=self.nodes;self.nodes=nodes;self.weights=result.weights;self.signature=signature
            self.building=True
            try:
                self.window.result.clear();self.window.display_weight_rows(result.weights)
                candidates=[]
                for i in range(self.window.result.topLevelItemCount()):
                    root=self.window.result.topLevelItem(i)
                    for k in range(root.childCount()):
                        child=root.child(k);data=child.data(0,ROLE)
                        if data and data[0]=='influence':candidates.append(child)
                found=next((child for child in candidates if (commands().ls(child.data(0,ROLE)[1],uuid=True) or [None])[0]==self.joint_uuid),None)
                chosen=found or (candidates[0] if candidates else None)
                if chosen:
                    self.window.result.setCurrentItem(chosen);self.remember(chosen,update_value=old_nodes!=nodes or found is None)
                else:self.joint_uuid=None;self.apply.setEnabled(False);self.joint_label.setText('当前过滤条件没有显示影响骨骼。')
            finally:self.building=False
            self.window.status.setText(f'权重查看 · {len(result.weights)} 个顶点。用户可以选择表中的骨骼并编辑权重。')
        except (ValueError,RuntimeError) as error:
            self.nodes=[];self.weights={};self.signature=None;self.joint_uuid=None;self.apply.setEnabled(False);self.building=True
            try:self.window.result.clear()
            finally:self.building=False
            self.joint_label.setText('请在 Maya 中选择蒙皮模型或模型顶点。');self.window.status.setText('权重查看 · '+str(error))

    def remember(self,item,update_value=True):
        data=item.data(0,ROLE)
        if not data or data[0]!='influence':return False
        joint=data[1];self.joint_uuid=commands().ls(joint,uuid=True)[0];self.joint_label.setText('当前影响骨骼 · '+joint);self.apply.setEnabled(True)
        if update_value:self.value.setValue(data[2])
        return True

    def joint(self):
        nodes=commands().ls(self.joint_uuid,long=True) if self.joint_uuid else []
        if len(nodes)!=1:raise ValueError('用户需要在权重表中选择一个仍存在的影响骨骼。')
        return nodes[0]

    def valid_selection(self):
        if not self.nodes or self.selection_nodes()!=self.nodes:raise ValueError('当前选择已改变。用户需要先刷新权重表。')
        return self.joint()

    def activated(self,item,*args):
        if self.closed or self.building or not item:return
        try:
            if not self.remember(item):return
            joint=self.valid_selection()
            with atomic_undo_group('权重表骨骼联动',restore_selection=False):
                if self.sync.isChecked():commands().select(self.nodes+[joint],replace=True)
                if self.color.isChecked():self.update_color(joint)
        except (ValueError,RuntimeError) as error:self.window.status.setText('权重联动未完成 · '+str(error))

    def update_color(self,joint):
        from ..features.weight_color_proxy import _target,_records,_identity,create_weight_color_proxy,update_weight_color_proxy
        shape,skin,parent=_target(self.nodes);records=_records(_identity(shape))
        if records:update_weight_color_proxy(joint,nodes=self.nodes)
        else:
            create_weight_color_proxy(joint,nodes=self.nodes)
            self.owned.add(_identity(_records(_identity(shape))[0][0]))

    def clear_owned(self):
        from ..features.weight_color_proxy import _records,_clear_records
        cmds=commands()
        for identity in list(self.owned):
            nodes=cmds.ls(identity,long=True) or []
            if not nodes:self.owned.discard(identity);continue
            records=[(record,data) for record,data in _records() if (cmds.ls(record,uuid=True) or [None])[0]==identity]
            if not records:raise ValueError('本页颜色代理的所有权记录已改变。')
            _clear_records(records);self.owned.discard(identity)

    def color_toggled(self,enabled):
        try:
            if enabled:self.update_color(self.valid_selection())
            else:self.clear_owned()
        except (ValueError,RuntimeError) as error:
            block=QtCore.QSignalBlocker(self.color);self.color.setChecked(False);del block
            self.window.status.setText('权重颜色未完成 · '+str(error))

    def apply_weight(self):
        try:
            joint=self.valid_selection()
            with atomic_undo_group('权重表写入所选顶点'):
                result=set_weight(joint,self.value.value(),self.mode.currentData(),nodes=self.nodes)
                if self.normalized.isChecked():result=normalize_weights(nodes=self.nodes)
            self.refresh(force=True);self.window.status.setText(result.message)
            self.window._save_log(result)
        except (ValueError,RuntimeError,OSError) as error:self.window.status.setText('权重写入未完成 · '+str(error))

    def reset(self):
        self.nodes=[];self.weights={};self.signature=None;self.joint_uuid=None;self.owned.clear();self.apply.setEnabled(False)
        block=QtCore.QSignalBlocker(self.color);self.color.setChecked(False);del block

    def close_session(self):
        if self.closed:return
        self.closed=True
        try:self.clear_owned()
        except (ValueError,RuntimeError) as error:
            from maya.api import OpenMaya as om
            om.MGlobal.displayWarning('权重页颜色代理清理未完成：'+str(error))
        finally:self.priority.close()
