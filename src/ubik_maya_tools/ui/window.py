"""Unified Chinese PySide6 surface; scene functions remain independent."""
import json
from datetime import datetime, timezone
from pathlib import Path

from ..core.builtins import builtin_registry
from ..host.qt import QtCore, QtGui, QtWidgets
from .forms import FORMS, HELP, SOURCES

STYLE = '''
QWidget { color: #ebeff7; background: #202630; font: 13px "Microsoft YaHei UI"; }
QMainWindow { background: #202630; }
QLabel#brand { color: #ffcf58; font-size: 23px; font-weight: 700; }
QLabel#title { font-size: 21px; font-weight: 700; }
QLabel#muted { color: #adb9ca; }
QFrame#context { background: #2b3542; border-left: 4px solid #55d6bd; border-radius: 5px; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: #303a48; border: 1px solid #536173; border-radius: 5px; padding: 6px; min-height: 22px; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border: 1px solid #ffcf58; }
QComboBox QAbstractItemView { background: #303a48; selection-background-color: #576c7c; }
QPushButton { background: #3b4859; border: 1px solid #586a7c; border-radius: 5px; padding: 8px 15px; }
QPushButton:hover { background: #53657b; }
QPushButton:focus { border: 2px solid #ffcf58; }
QPushButton#apply { background: #ffcf58; color: #252b35; border: none; font-weight: 700; }
QPushButton#apply:hover { background: #ffdf88; }
QPushButton#apply:disabled { background: #303641; color: #788495; }
QPushButton:disabled { background: #303641; color: #788495; border-color: #404854; }
QListWidget { background: #242e3b; border: none; border-radius: 6px; outline: none; }
QListWidget::item { padding: 11px 12px; border-left: 3px solid transparent; }
QListWidget::item:selected { background: #3a4a5c; border-left: 3px solid #ffcf58; color: #ffffff; }
QListWidget::item:hover { background: #303f50; }
QTreeWidget { background: #1b222b; border: 1px solid #445262; border-radius: 5px; alternate-background-color: #26303c; }
QTreeWidget::item { padding: 5px 8px; }
QHeaderView::section { background: #354151; padding: 6px; border: none; font-weight: 600; }
QCheckBox { spacing: 8px; }
QScrollArea { border: none; }
QSplitter::handle { background: #354151; width: 3px; }
'''


class ToolWindow(QtWidgets.QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('UbikMayaToolsWindow')
        self.setWindowTitle('Maya 工具工作台')
        self.resize(900, 780)
        self.setMinimumSize(620, 550)
        self.setStyleSheet(STYLE)
        self.registry = builtin_registry()
        from ..host.ikfk_events import start_service
        start_service()
        self.widgets = {}
        self.current_tool_id = None
        self.rename_plan = None
        self.drawing_session = None
        self.weight_plan = None
        self.weight_signature = None
        self.weight_timer = QtCore.QTimer(self)
        self.weight_timer.setSingleShot(True)
        self.weight_timer.timeout.connect(self.execute)
        self.revert_plan=None
        self.revert_timer=QtCore.QTimer(self)
        self.revert_timer.setSingleShot(True)
        self.revert_timer.timeout.connect(self.execute)
        from maya.api import OpenMaya as om
        self.weight_undo_callback=om.MEventMessage.addEventCallback('Undo',lambda *args:self.stop_weights())
        self._selection = None
        self._component_selection=None
        self.inspector=None
        self.rename_auto=None
        self.scene_changing=False
        self.closing=False
        self._refresh_requested=False
        self.rename_timer=QtCore.QTimer(self);self.rename_timer.setSingleShot(True);self.rename_timer.setInterval(120);self.rename_timer.timeout.connect(self.preview_names)
        self.refresh_timer=QtCore.QTimer(self);self.refresh_timer.setSingleShot(True);self.refresh_timer.setInterval(40);self.refresh_timer.timeout.connect(self.refresh_selection)
        self.space_timer=QtCore.QTimer(self);self.space_timer.setInterval(500);self.space_timer.timeout.connect(self.refresh_space_timeline)
        self.space_timeline_ids=[]
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        header = QtWidgets.QHBoxLayout()
        brand = QtWidgets.QLabel('Maya 工具工作台')
        brand.setObjectName('brand')
        header.addWidget(brand)
        header.addStretch()
        version = QtWidgets.QLabel('Maya 2025 · PySide6')
        version.setObjectName('muted')
        header.addWidget(version)
        layout.addLayout(header)
        context = QtWidgets.QFrame()
        context.setObjectName('context')
        context_layout = QtWidgets.QHBoxLayout(context)
        context_layout.setContentsMargins(12, 8, 12, 8)
        self.selection_label = QtWidgets.QLabel()
        self.selection_label.setWordWrap(True)
        context_layout.addWidget(self.selection_label, 1)
        refresh = QtWidgets.QPushButton('刷新选择')
        refresh.clicked.connect(self.refresh_selection)
        context_layout.addWidget(refresh)
        layout.addWidget(context)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        layout.addWidget(splitter, 1)
        sidebar = QtWidgets.QWidget()
        side = QtWidgets.QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 8, 0)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText('搜索工具名称或分类')
        self.search.setAccessibleName('搜索工具')
        self.search.textChanged.connect(self.filter_tools)
        side.addWidget(self.search)
        self.category = QtWidgets.QComboBox()
        self.category.addItem('全部分类', '')
        counts = {}
        for spec in self.registry.list_tools():
            counts[spec.category] = counts.get(spec.category, 0) + 1
        self.category_order = list(counts)
        for category, count in counts.items():
            self.category.addItem(f'{category}（{count}）', category)
        self.category.currentIndexChanged.connect(self.filter_tools)
        side.addWidget(self.category)
        self.tools = QtWidgets.QListWidget()
        self.tools.setAccessibleName('工具列表')
        self.tools.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tools.currentItemChanged.connect(self._tool_changed)
        self.tools.currentRowChanged.connect(self._show_category_header)
        side.addWidget(self.tools, 1)
        self.tool_count = QtWidgets.QLabel()
        self.tool_count.setObjectName('muted')
        side.addWidget(self.tool_count)
        splitter.addWidget(sidebar)
        panel = QtWidgets.QWidget()
        right = QtWidgets.QVBoxLayout(panel)
        right.setContentsMargins(10, 0, 0, 0)
        self.title = QtWidgets.QLabel()
        self.title.setObjectName('title')
        right.addWidget(self.title)
        self.help = QtWidgets.QLabel()
        self.help.setObjectName('muted')
        self.help.setWordWrap(True)
        right.addWidget(self.help)
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        body = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        body.setChildrenCollapsible(False)
        body.addWidget(self.scroll)
        lower = QtWidgets.QWidget()
        right_lower = QtWidgets.QVBoxLayout(lower)
        right_lower.setContentsMargins(0, 6, 0, 0)
        right.addWidget(body, 1)
        actions = QtWidgets.QHBoxLayout()
        self.preview = QtWidgets.QPushButton('预览名称')
        self.preview.clicked.connect(self.preview_names)
        actions.addWidget(self.preview)
        self.drawing_stop=QtWidgets.QPushButton('停止绘制')
        self.drawing_stop.clicked.connect(self.stop_drawing)
        self.drawing_stop.hide()
        actions.addWidget(self.drawing_stop)
        self.apply = QtWidgets.QPushButton('执行工具')
        self.apply.setObjectName('apply')
        self.apply.clicked.connect(self.execute)
        actions.addWidget(self.apply, 1)
        undo = QtWidgets.QPushButton('撤销')
        undo.clicked.connect(self.undo)
        actions.addWidget(undo)
        right_lower.addLayout(actions)
        self.status = QtWidgets.QLabel('请选择工具与场景对象。')
        self.status.setWordWrap(True)
        right_lower.addWidget(self.status)
        self.result = QtWidgets.QTreeWidget()
        self.result.setColumnCount(2)
        self.result.setHeaderLabels(['对象／原名称', '结果／新名称'])
        self.result.setAlternatingRowColors(True)
        self.result.setMinimumHeight(80)
        self.result.header().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Interactive)
        self.result.header().setStretchLastSection(True)
        self.result.currentItemChanged.connect(self.influence_activated)
        right_lower.addWidget(self.result, 1)
        body.addWidget(lower)
        body.setStretchFactor(0, 3)
        body.setStretchFactor(1, 1)
        body.setSizes([600, 220])
        self.source = QtWidgets.QLabel()
        self.source.setObjectName('muted')
        self.source.setWordWrap(True)
        right.addWidget(self.source)
        splitter.addWidget(panel)
        splitter.setSizes([245, 615])
        self.selection_timer = QtCore.QTimer(self)
        self.selection_timer.setInterval(750)
        self.selection_timer.timeout.connect(self.refresh_selection)
        self.selection_timer.start()
        self.filter_tools()
        self.refresh_selection()
        from ..host.workbench_events import WorkbenchEvents
        self.events=WorkbenchEvents(self)

    def filter_tools(self):
        previous = self.current_tool_id
        self.tools.blockSignals(True)
        self.tools.clear()
        query = self.search.text().strip().casefold()
        category = self.category.currentData()
        matches = [spec for spec in self.registry.list_tools()
                   if (not category or spec.category == category)
                   and (not query or query in (spec.label + spec.category + spec.id + HELP[spec.id]).casefold())]
        matches.sort(key=lambda spec: self.category_order.index(spec.category))
        header_font = self.tools.font()
        header_font.setBold(True)
        shown = None
        for spec in matches:
            if not category and spec.category != shown:
                shown = spec.category
                count = sum(1 for s in matches if s.category == shown)
                header = QtWidgets.QListWidgetItem(f'{shown} · {count}')
                header.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
                header.setFont(header_font)
                header.setForeground(QtGui.QColor('#ffcf58'))
                self.tools.addItem(header)
            item = QtWidgets.QListWidgetItem(spec.label)
            item.setData(QtCore.Qt.ItemDataRole.UserRole, spec.id)
            item.setToolTip(spec.category + ' · ' + HELP[spec.id])
            self.tools.addItem(item)
        self.tools.blockSignals(False)
        self.tool_count.setText(f'{len(matches)} 个工具可用')
        rows = [i for i in range(self.tools.count()) if self.tools.item(i).data(QtCore.Qt.ItemDataRole.UserRole)]
        row = next((i for i in rows if self.tools.item(i).data(QtCore.Qt.ItemDataRole.UserRole)==previous),
                   rows[0] if rows else None)
        if row is not None:
            self.tools.setCurrentRow(row)
        else:
            self.space_timer.stop()
            self.space_timeline_ids=[]
            self.close_inspector()
            self.rename_timer.stop()
            self.stop_drawing()
            self.stop_weights()
            self.drawing_stop.hide()
            self.current_tool_id = None
            self.title.setText('没有匹配的工具')
            self.help.setText('请调整搜索文字或分类。')
            self.apply.setEnabled(False)
            self.preview.hide()
            self.scroll.setWidget(QtWidgets.QWidget())
            self.widgets = {}
            self.source.clear()

    def _show_category_header(self, row):
        """Keep the category header above the current tool visible."""
        if row > 0 and not self.tools.item(row-1).data(QtCore.Qt.ItemDataRole.UserRole):
            self.tools.scrollToItem(self.tools.item(row-1))
            self.tools.scrollToItem(self.tools.item(row))

    def choose_tool(self, tool_id):
        self.search.clear()
        self.category.setCurrentIndex(0)
        for row in range(self.tools.count()):
            if self.tools.item(row).data(QtCore.Qt.ItemDataRole.UserRole)==tool_id:
                self.tools.setCurrentRow(row)
                return
        raise ValueError('工具不存在。')

    def _tool_changed(self, current, previous):
        if not current or not current.data(QtCore.Qt.ItemDataRole.UserRole):
            return
        self.space_timer.stop()
        self.space_timeline_ids=[]
        self.close_inspector()
        self.rename_timer.stop()
        self.rename_auto=None
        self.stop_drawing()
        self.stop_weights()
        self.current_tool_id = current.data(QtCore.Qt.ItemDataRole.UserRole)
        self.rename_plan = None
        spec = next(s for s in self.registry.list_tools() if s.id==self.current_tool_id)
        self.title.setText(spec.label)
        self.help.setText(HELP[spec.id])
        self.source.setText('来源参考：' + SOURCES[spec.id])
        self.result.clear()
        self.status.setText('工具将处理当前 Maya 选择。' if spec.id!='name.select' else '工具将按指定范围选择节点。')
        container = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(container)
        form.setContentsMargins(0, 12, 6, 12)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.widgets = {}
        self.source_loaders = {}
        self.space_timeline = None
        for definition in FORMS[spec.id]:
            name, label, kind, default, *extra = definition
            if kind == 'retention':
                from .retention_slider import RetentionSlider
                widget=RetentionSlider();widget.setValue(default);widget.valueChanged.connect(self.invalidate_preview)
                form.addRow(label,widget)
            elif kind == 'bezier':
                from .bezier_editor import BezierEditor
                widget=BezierEditor(); widget.valueChanged.connect(self.invalidate_preview)
                form.addRow(label,widget)
            elif kind == 'bool':
                widget = QtWidgets.QCheckBox(label)
                widget.setChecked(default)
                widget.toggled.connect(self.invalidate_preview)
                form.addRow('', widget)
            elif kind == 'choice':
                widget = QtWidgets.QComboBox()
                for text, value in extra[0]:
                    widget.addItem(text, value)
                widget.setCurrentIndex(widget.findData(default))
                widget.currentIndexChanged.connect(self.invalidate_preview)
                form.addRow(label, widget)
            elif kind in {'int', 'float'}:
                widget = QtWidgets.QSpinBox() if kind=='int' else QtWidgets.QDoubleSpinBox()
                if kind=='float':
                    widget.setDecimals(4)
                widget.setRange(extra[0], extra[1])
                widget.setValue(default)
                texts = [widget.textFromValue(v) for v in (widget.minimum(), widget.maximum(), widget.value())]
                widget.setMinimumWidth(max(100, max(widget.fontMetrics().horizontalAdvance(t) for t in texts) + 44))
                widget.valueChanged.connect(self.invalidate_preview)
                form.addRow(label, widget)
            else:
                widget = QtWidgets.QLineEdit(default)
                if extra:
                    widget.setPlaceholderText(extra[0])
                    widget.setToolTip(extra[0])
                widget.textChanged.connect(self.invalidate_preview)
                if kind in {'file_open','file_save'}:
                    row=QtWidgets.QHBoxLayout();row.addWidget(widget,1);load=QtWidgets.QPushButton('选择文件')
                    load.clicked.connect(lambda _checked=False,w=widget,save=(kind=='file_save'):self.choose_weight_file(w,save))
                    row.addWidget(load);self.source_loaders[name]=load;form.addRow(label,row)
                elif kind in {'source','nodes','components'}:
                    row = QtWidgets.QHBoxLayout()
                    row.addWidget(widget,1)
                    load = QtWidgets.QPushButton('载入选择')
                    if kind=='components':
                        load.clicked.connect(lambda _checked=False, w=widget: self.load_components(w))
                    else:
                        load.clicked.connect(lambda _checked=False, w=widget, attr=(spec.id=='attribute.connect'), multiple=(kind=='nodes'): self.load_source(w,attr,multiple))
                    row.addWidget(load)
                    self.source_loaders[name]=load
                    form.addRow(label,row)
                else:
                    form.addRow(label,widget)
            widget.setAccessibleName(label)
            self.widgets[name] = (kind,widget)
        if not FORMS[spec.id]:
            empty = QtWidgets.QLabel('此工具无需额外参数。用户可以按上方说明选择场景对象，再点击执行。')
            empty.setWordWrap(True)
            form.addRow(empty)
        if spec.id in {'spring.controller_bind','spring.controller_inspect'}:
            self.spring_proxy_select=QtWidgets.QPushButton('选择代理并打开弹簧计算')
            self.spring_proxy_select.clicked.connect(self.select_spring_proxies)
            form.addRow(self.spring_proxy_select)
        if spec.id=='rig.ikfk_match':
            for label,enabled in [('启动自动切换',True),('停止自动切换',False)]:
                button=QtWidgets.QPushButton(label)
                button.clicked.connect(lambda _checked=False,value=enabled:self.set_ikfk_service(value))
                form.addRow(button)
            self.widgets['configuration'][1].currentIndexChanged.connect(self.update_ikfk_fields)
            self.update_ikfk_fields()
        if spec.id=='target.revert':
            self.revert_commit=QtWidgets.QPushButton('重新记录当前形态')
            self.revert_commit.clicked.connect(self.commit_revert)
            form.addRow(self.revert_commit)
        if spec.id=='weight.inspect':
            from .skin_inspector import SkinInspector
            self.inspector=SkinInspector(self);form.addRow(self.inspector)
        if spec.id=='animation.space_intervals':
            from .space_timeline import SpaceTimeline
            self.space_timeline=SpaceTimeline(self)
            self.space_timeline.target_selected.connect(self.select_space_timeline_node)
            self.space_timeline.control_selected.connect(self.select_space_timeline_node)
            self.space_timeline.repair_requested.connect(self.repair_space_timeline_control)
            form.addRow('父级时间区间',self.space_timeline)
            self.space_timer.start()
        self.scroll.setWidget(container)
        is_rename = spec.id=='name.rename'
        self.drawing_stop.setVisible(spec.id=='joint.draw')
        self.drawing_stop.setEnabled(False)
        self.preview.setVisible(is_rename)
        self.apply.setText('应用名称' if is_rename else '开始绘制' if spec.id=='joint.draw' else '刷新权重' if spec.id=='weight.inspect' else '执行工具')
        self.apply.setEnabled(not is_rename)
        if spec.id == 'kk.create':
            self.widgets['geometry'][1].currentIndexChanged.connect(self.update_kk_geometry_fields)
            self.update_kk_geometry_fields()
        if spec.id=='name.rename':
            self.rename_auto=QtWidgets.QCheckBox('随选择和参数变化预览名称');self.rename_auto.setChecked(True)
            self.rename_auto.toggled.connect(self.invalidate_preview);form.addRow(self.rename_auto)
            self.rename_form=form
            self.widgets['mode'][1].currentIndexChanged.connect(self.update_rename_fields)
            self.widgets['lettering'][1].toggled.connect(self.update_rename_fields)
            self.widgets['search'][1].textChanged.connect(self.update_rename_fields)
            self.update_rename_fields()
            self.invalidate_preview()
        if spec.id=='animation.anchor_transform':
            self.widgets['range_mode'][1].currentIndexChanged.connect(self.update_anchor_fields)
            self.widgets['driver'][1].textChanged.connect(self.update_anchor_fields)
            self.update_anchor_fields()
        if self.inspector:self.inspector.refresh(force=True)

    def update_anchor_fields(self,*args):
        if self.current_tool_id!='animation.anchor_transform':return
        manual=self.widgets['range_mode'][1].currentData()=='manual'
        for name in ('start','end'):self.widgets[name][1].setEnabled(manual)
        self.widgets['driver_mode'][1].setEnabled(bool(self.widgets['driver'][1].text().strip()))

    def update_rename_fields(self,*args):
        if self.current_tool_id!='name.rename':return
        mode=self.widgets['mode'][1].currentData();visible={'mode','scope'}
        if mode!='remove_pasted' and mode!='trim':visible.add('text')
        if mode in {'number','template'}:
            visible.update(('start','lettering'))
            if self.widgets['lettering'][1].isChecked():visible.update(('letter_start','uppercase'))
            else:visible.add('step')
            if mode=='number':visible.add('padding')
        if mode in {'prefix','suffix','insert'}:
            visible.add('search')
            if self.widgets['search'][1].text().strip():visible.update(('replacement','case_sensitive','regex'))
        if mode=='insert':visible.add('insert_at')
        if mode=='replace':visible.update(('replacement','case_sensitive','regex'))
        if mode=='trim':visible.update(('trim_start','trim_end'))
        for name,(_,widget) in self.widgets.items():self.rename_form.setRowVisible(widget,name in visible)

    def update_kk_geometry_fields(self, *args):
        if self.current_tool_id != 'kk.create':
            return
        original = self.widgets['geometry'][1].currentData() == 'source_data'
        self.widgets['source_file'][1].setEnabled(original)
        self.widgets['path_mode'][1].setEnabled(not original)

    def update_ikfk_fields(self,*args):
        external=self.widgets['configuration'][1].currentData()=='external'
        for name in ('ik_control','pole_control','fk_controls','joints'):
            self.widgets[name][1].setEnabled(external)
            if name in self.source_loaders: self.source_loaders[name].setEnabled(external)

    def set_ikfk_service(self,enabled):
        from ..host.ikfk_events import start_service,stop_service
        start_service() if enabled else stop_service()
        self.status.setText('自动切换已启动。关闭工作台后，服务会继续运行。' if enabled else '自动切换已停止。用户仍可执行手动匹配与切换。')

    def invalidate_preview(self, *args):
        self.rename_plan = None
        if self.current_tool_id=='name.rename':
            self.apply.setEnabled(False)
            if self.rename_auto and self.rename_auto.isChecked() and not self.scene_changing and not self.closing:self.rename_timer.start()
        if self.inspector and not self.inspector.building:self.request_refresh()
        if self.current_tool_id=='target.revert' and 'live' in self.widgets:
            if self.widgets['live'][1].isChecked():self.revert_timer.start(120)
            else:self.revert_timer.stop();self.revert_plan=None
        if self.current_tool_id=='skin.bezier' and 'live' in self.widgets:
            if self.widgets['live'][1].isChecked():
                if not self.weight_timer.isActive(): self.weight_timer.start(120)
            else:
                self.weight_timer.stop(); self.weight_plan=None; self.weight_signature=None

    def refresh_selection(self):
        if self.scene_changing or self.closing:return
        from maya import cmds
        component_selection=tuple(cmds.ls(selection=True,long=True,flatten=True) or [])
        force=self._refresh_requested;self._refresh_requested=False
        if self.current_tool_id=='joint.draw' and self.drawing_session and not self.drawing_session.active:
            self.apply.setEnabled(True)
            self.drawing_stop.setEnabled(False)
        selection = cmds.ls(selection=True,long=True,objectsOnly=True) or []
        if self.current_tool_id=='target.revert' and self.revert_plan:
            from ..features.target_symmetry import _targets,_map
            try:
                data=_map(self.parameters()['base'])[2]
                selected=tuple((k,tuple(sorted(v))) for k,v in _targets(None,data).items())
                if selected!=self.revert_plan.selected:self.stop_weights();self.status.setText('选择已改变，实时比例调整已停止。')
            except Exception:self.stop_weights()
        if self.current_tool_id=='skin.bezier' and self.weight_plan and tuple(cmds.ls(selection=True,long=True) or [])!=self.weight_signature[-1]:
            self.stop_weights()
            self.status.setText('选择已改变，实时解算已停止。')
        if selection != self._selection:
            if self.current_tool_id not in {'skin.bezier','target.revert'}: self.invalidate_preview()
            self._selection=selection
        names = '、'.join(n.rsplit('|',1)[-1] for n in selection[:3])
        self.selection_label.setText(f'当前选择 · {len(selection)} 个对象' + ('\n'+names if names else '\n请在 Maya 中选择要处理的对象。'))
        changed=component_selection!=self._component_selection;self._component_selection=component_selection
        if self.inspector:self.inspector.refresh(force=force and self.inspector.auto.isChecked())
        elif self.current_tool_id=='name.rename' and (changed or force):self.invalidate_preview()

    def request_refresh(self,*args):
        if self.closing:return
        self._refresh_requested=True
        if not self.scene_changing:self.refresh_timer.start()

    def history_changed(self,*args):
        self.stop_weights();self.request_refresh()

    def before_scene_change(self,*args):
        self.scene_changing=True;self.rename_timer.stop();self.refresh_timer.stop();self.stop_weights();self.rename_plan=None;self._selection=None;self._component_selection=None
        if self.inspector:self.inspector.reset()
        self.result.clear()
        if self.current_tool_id=='name.rename':self.apply.setEnabled(False)

    def after_scene_change(self,*args):
        self.scene_changing=False;self.request_refresh()

    def close_inspector(self):
        if self.inspector:
            self.inspector.close_session();self.inspector=None

    def influence_activated(self,item,*args):
        if self.inspector:self.inspector.activated(item)

    def choose_weight_file(self,widget,save=False):
        method=QtWidgets.QFileDialog.getSaveFileName if save else QtWidgets.QFileDialog.getOpenFileName
        kind='姿态' if self.current_tool_id.startswith('pose.') else 'LoD 映射' if self.current_tool_id.startswith('weight.lod_') else '权重'
        filters=kind+'文件 (*.json);;所有文件 (*)'
        if not save and self.current_tool_id in {'weight.import','weight.file_info','weight.convert_file'}:filters='权重文件 (*.json *.VertexWeight *.vertexweight);;所有文件 (*)'
        path,_=method(self,('保存' if save else '打开')+kind+'文件',widget.text(),filters)
        if path:widget.setText(path)

    def load_source(self,widget,attribute=False,multiple=False):
        from maya import cmds
        selection=cmds.ls(selection=True,long=True,objectsOnly=True) or []
        if not selection:
            self.show_error('请先选择一个来源对象。')
            return
        value=' '.join(selection) if multiple else selection[0]
        if attribute:
            channels=(cmds.channelBox('mainChannelBox',query=True,selectedMainAttributes=True) or []) if cmds.channelBox('mainChannelBox',exists=True) else []
            value+='.'+(channels[0] if channels else 'translateX')
        widget.setText(value)

    def load_components(self,widget):
        """Fill a components field with the current selection, components kept as ranges."""
        from maya import cmds
        selection=cmds.ls(selection=True) or []
        if not selection:
            self.show_error('请先选择组件或对象。')
            return
        widget.setText(' '.join(selection))

    def parameters(self):
        values={}
        for name,(kind,widget) in self.widgets.items():
            if kind=='bool': value=widget.isChecked()
            elif kind=='choice': value=widget.currentData()
            elif kind in {'float','int'}: value=widget.value()
            elif kind in {'bezier','retention'}: value=widget.value()
            elif kind=='optional_number': value=float(widget.text()) if widget.text().strip() else None
            elif kind in {'words','optional_words','nodes','components'}: value=widget.text().split() or (None if kind in {'optional_words','components'} else [])
            else: value=widget.text().strip()
            values[name]=value
        if self.current_tool_id=='attribute.reset' and values.get('attributes') is None:
            from maya import cmds
            if cmds.channelBox('mainChannelBox',exists=True):
                values['attributes']=cmds.channelBox('mainChannelBox',query=True,selectedMainAttributes=True) or None
        if self.current_tool_id in {'skin.bezier','target.revert'}: values.pop('live',None)
        return values

    def preview_names(self):
        if self.current_tool_id!='name.rename' or self.scene_changing or self.closing:return
        self.rename_timer.stop()
        try:
            self.refresh_selection()
            from ..features.rename import preview_rename
            self.rename_plan=preview_rename(**self.parameters())
            self.result.clear()
            for item in self.rename_plan.items:
                self.add_result(item.original,item.requested)
            self.apply.setEnabled(bool(self.rename_plan.items))
            self.status.setText(f'预览完成 · {len(self.rename_plan.items)} 个节点将改名。')
        except Exception as exc:
            self.show_error(str(exc))

    def execute(self):
        if not self.current_tool_id:
            return
        if self.inspector:
            self.inspector.refresh(force=True)
            return
        if self.current_tool_id=='skin.bezier': self.weight_timer.stop()
        if self.current_tool_id=='target.revert':self.revert_timer.stop()
        try:
            if self.current_tool_id=='joint.draw':
                self.stop_drawing()
                factory=self.registry.resolve('joint.draw')
                self.drawing_session=factory(self,on_result=self.drawing_result,on_error=self.show_error,options_provider=self.parameters,**self.parameters())
                self.drawing_session.start()
                self.apply.setEnabled(False); self.drawing_stop.setEnabled(True)
                self.status.setText('绘制已开始。请在 Maya 视图中绘制曲线，再释放鼠标。')
                return
            elif self.current_tool_id=='name.rename':
                from ..features.rename import apply_rename
                result=apply_rename(self.rename_plan)
            else:
                parameters=self.parameters()
                if self.current_tool_id=='target.revert' and self.widgets['live'][1].isChecked():parameters['plan']=self.revert_plan
                if self.current_tool_id=='skin.bezier':
                    from maya import cmds
                    key=(parameters['mesh'],parameters['mode'],parameters['target'],tuple(parameters['influences'] or []),tuple(cmds.ls(selection=True,long=True) or []))
                    live=self.widgets['live'][1].isChecked()
                    if live and self.weight_plan:
                        if key!=self.weight_signature:
                            self.widgets['live'][1].setChecked(False)
                            raise ValueError('来源或选择已改变。请重新开启实时解算。')
                        parameters['plan']=self.weight_plan
                result=self.registry.resolve(self.current_tool_id)(**parameters)
                if self.current_tool_id=='target.revert' and self.widgets['live'][1].isChecked():self.revert_plan=result.plan
                if self.current_tool_id=='skin.bezier' and live:
                    self.weight_plan=result.plan; self.weight_signature=key
            self.result.clear()
            for root,data in getattr(result,'mappings',{}).items():
                self.add_result(root.rsplit('|',1)[-1],f"接收：{data['receiver']} · {data['descendants']} 个子级影响骨骼",root)
            changed=list(getattr(result,'changed',[]) or [])
            skipped=dict(getattr(result,'skipped',{}) or {})
            for node in changed:
                if self.current_tool_id in {'spring.controller_bind','spring.controller_inspect'}:
                    data=result.details[node];root=QtWidgets.QTreeWidgetItem(self.result,[node.rsplit('|',1)[-1],f"{len(data['controllers'])} 个控制器 · 参考范围 {data['reference_range'][0]:g}–{data['reference_range'][1]:g}"]);root.setToolTip(0,node)
                    for ctrl,proxy in zip(data['controllers'],data['proxies']):
                        child=QtWidgets.QTreeWidgetItem(root,[ctrl.rsplit('|',1)[-1],proxy.rsplit('|',1)[-1]]);child.setToolTip(0,ctrl);child.setToolTip(1,proxy)
                    root.setExpanded(True)
                elif self.current_tool_id=='spring.environment':
                    data=result.details[node];root=QtWidgets.QTreeWidgetItem(self.result,[node.rsplit('|',1)[-1],{'wind':'风力对象','capsule':'胶囊碰撞对象','plane':'平面碰撞对象'}[data['kind']]]);root.setToolTip(0,node)
                    labels={'minForce':'最小风力','maxForce':'最大风力','frequency':'风力频率','length':'长度','radius':'半径','width':'宽度','depth':'深度','owned_nodes':'内部节点数','endpoints':'端点世界位置'}
                    for key,label in labels.items():
                        if key in data:QtWidgets.QTreeWidgetItem(root,[label+('（'+data['dimension_unit']+'）' if key in {'length','radius','width','depth'} and data.get('dimension_unit') else ''),str(data[key])])
                    root.setExpanded(True)
                elif self.current_tool_id=='animation.space_inspect':
                    data=next(item for item in result.details if item['control']==node)
                    active='、'.join(target.rsplit('|',1)[-1] for target in data['active_targets']) or '自由状态'
                    root=QtWidgets.QTreeWidgetItem(self.result,[node.rsplit('|',1)[-1],'当前父级：'+active]);root.setToolTip(0,node)
                    for target in data['targets']:
                        times='、'.join(f'{time:g}' for time in target['key_times']) or '无关键帧'
                        QtWidgets.QTreeWidgetItem(root,[target['target'].rsplit('|',1)[-1],f"权重 {target['weight']:g} · 切换帧 {times}"])
                    root.setExpanded(True)
                elif self.current_tool_id=='animation.space_intervals':
                    data=next(item for item in result.details if item['control']==node)
                    self.add_space_interval_rows(data)
                else:self.add_result(node.rsplit('|',1)[-1],'已完成',node)
            if self.current_tool_id=='animation.space_intervals' and self.space_timeline:
                self.space_timeline.set_records(result.details)
                from maya import cmds
                self.space_timeline_ids=[cmds.ls(item['control'],uuid=True)[0] for item in result.details]
                self.space_timeline.set_current_time(cmds.currentTime(query=True))
            details=getattr(result,'details',None)
            if not changed and isinstance(details,list):
                for data in details[:500]:
                    if isinstance(data,dict) and data:
                        values=list(data.values())
                        self.add_result(str(values[0]).rsplit('|',1)[-1],' · '.join(f'{k}={v}' for k,v in list(data.items())[1:]))
            for node,reason in skipped.items():
                self.add_result(node.rsplit('|',1)[-1],'已跳过 · '+reason,node)
            self.display_weight_rows(getattr(result,'weights',{}))
            self.status.setText(f'执行完成 · {len(changed)} 项已处理，{len(skipped)} 项已跳过。')
            if getattr(result,'message',''):self.status.setText(result.message)
            try:
                self._save_log(result)
            except OSError as exc:
                self.status.setText(self.status.text() + ' 日志保存失败：' + str(exc))
            if self.current_tool_id not in {'skin.bezier','target.revert'}: self.invalidate_preview()
            self.refresh_selection()
        except Exception as exc:
            self.show_error(str(exc))

    def add_space_interval_rows(self,data):
        node=data['control']
        root=QtWidgets.QTreeWidgetItem(self.result,[node.rsplit('|',1)[-1],f"{len(data['intervals'])} 段父级区间"])
        root.setToolTip(0,node)
        for interval in data['intervals']:
            target='、'.join(item.rsplit('|',1)[-1] for item in interval['targets']) or '自由状态'
            QtWidgets.QTreeWidgetItem(root,[f"{interval['start']:g}–{interval['end_exclusive']:g}（不含右端）",target])
        root.setExpanded(True)

    def refresh_space_timeline(self):
        if self.closing or self.current_tool_id!='animation.space_intervals' or not self.space_timeline:
            return
        from maya import cmds
        self.space_timeline.set_current_time(cmds.currentTime(query=True))
        if not self.space_timeline_ids:
            return
        try:
            controls=[]
            for identity in self.space_timeline_ids:
                found=cmds.ls(identity,long=True) or []
                if len(found)!=1:raise ValueError('原控制器已从场景移除。')
                controls.append(found[0])
            from ..features.space_switch import inspect_space_intervals
            result=inspect_space_intervals(nodes=controls,**self.parameters())
        except (ValueError,RuntimeError) as exc:
            if '原控制器已从场景移除' in str(exc):
                self.space_timeline_ids=[]
                self.space_timeline.set_records([])
                self.result.clear()
            self.status.setText('父级时间条需要有效场景与范围：'+str(exc))
            return
        if result.details!=self.space_timeline.records:
            self.space_timeline.set_records(result.details)
            self.result.clear()
            for data in result.details:self.add_space_interval_rows(data)
            self.status.setText('父级时间区间已随场景更新。')

    def select_space_timeline_node(self,node):
        try:
            from maya import cmds
            from ..host.scene import atomic_undo_group
            if not cmds.objExists(node):raise ValueError('时间条中的对象已从场景移除。')
            with atomic_undo_group('选择父级时间条对象',restore_selection=False):
                cmds.select(node,replace=True)
            self.refresh_selection()
            self.status.setText('已选择 '+node.rsplit('|',1)[-1]+'。')
        except Exception as exc:self.show_error(str(exc))

    def repair_space_timeline_control(self,control):
        try:
            from ..features.space_switch import repair_space_snap
            result=repair_space_snap(range_mode='playback',nodes=[control])
            self.status.setText(result.message)
            self.refresh_space_timeline()
        except Exception as exc:self.show_error(str(exc))

    def select_spring_proxies(self):
        try:
            from maya import cmds
            from ..features.spring_controllers import inspect_spring_controller_bindings
            result=inspect_spring_controller_bindings(all_objects=not bool(cmds.ls(sl=True)))
            roots=[data['proxies'][0] for data in result.details.values()]
            cmds.select(roots,replace=True);self.choose_tool('spring.bake');self.refresh_selection()
            self.status.setText(f'工具已选择 {len(roots)} 条代理骨链。用户可以设置参数并计算弹簧动画。')
        except Exception as exc:self.show_error(str(exc))

    def display_weight_rows(self,weights):
        for vertex,data in weights.items():
            item=QtWidgets.QTreeWidgetItem([data.get('label',vertex.rsplit('|',1)[-1]),f"总和 {data['total']:.12g} · {data['count']} 个非零影响骨骼"])
            item.setToolTip(0,vertex)
            item.setData(0,QtCore.Qt.ItemDataRole.UserRole,('vertex',vertex))
            for joint,value in data['influences'].items():
                child=QtWidgets.QTreeWidgetItem([joint.rsplit('|',1)[-1],format(value,'.17g')+(' · 已锁定' if joint in data['locked'] else '')])
                child.setToolTip(0,joint);item.addChild(child)
                child.setData(0,QtCore.Qt.ItemDataRole.UserRole,('influence',joint,value))
            if 'blend' in data:item.addChild(QtWidgets.QTreeWidgetItem(['双四元数混合权重',format(data['blend'],'.17g')]))
            self.result.addTopLevelItem(item)
            if len(weights)<=12:item.setExpanded(True)

    def show_error(self,message):
        self.stop_weights()
        self.status.setText('工具未完成 · '+message)
        self.result.clear()
        self.result.addTopLevelItem(QtWidgets.QTreeWidgetItem(['输入／场景',message]))
        self.invalidate_preview()

    def add_result(self, label, value, full_path=None):
        item=QtWidgets.QTreeWidgetItem([label,value])
        item.setToolTip(0,full_path or label)
        item.setToolTip(1,value)
        self.result.addTopLevelItem(item)

    def stop_drawing(self):
        if self.drawing_session:
            self.drawing_session.stop()
            self.drawing_session.deleteLater()
            self.drawing_session=None
        if hasattr(self,'drawing_stop'): self.drawing_stop.setEnabled(False)
        if self.current_tool_id=='joint.draw':
            self.apply.setEnabled(True)
            self.status.setText('绘制已停止，事件已清理。')

    def drawing_result(self,result):
        self.result.clear()
        for node in result.changed: self.add_result(node.rsplit('|',1)[-1],'已生成',node)
        self.status.setText(f'本次绘制已生成 {len(result.changed)} 个关节。用户可以继续绘制，或点击停止。')
        try: self._save_log(result)
        except OSError: self.status.setText(self.status.text()+' 日志保存失败。')

    def undo(self):
        try:
            from maya import cmds
            if cmds.undoInfo(query=True,undoQueueEmpty=True):
                self.status.setText('当前没有可撤销的操作。')
                return
            cmds.undo()
            if self.current_tool_id and self.current_tool_id.startswith('weight.'):
                from ..features.skin_editing import inspect_weights
                self.result.clear()
                try:
                    if self.inspector:self.inspector.refresh(force=True)
                    else:self.display_weight_rows(inspect_weights().weights)
                except (ValueError,RuntimeError):pass
            self.status.setText('Maya 已撤销上一个操作。')
            self.refresh_selection()
            self.invalidate_preview()
        except Exception as exc:
            self.show_error(str(exc))

    def _save_log(self,result):
        root=Path(__file__).resolve().parents[3]
        folder=root/'reports/runtime-logs'
        folder.mkdir(parents=True,exist_ok=True)
        row={'time':datetime.now(timezone.utc).isoformat(),'tool':self.current_tool_id,
             'changed':list(getattr(result,'changed',[]) or []),'skipped':dict(getattr(result,'skipped',{}) or {})}
        with (folder/'operations.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')

    def closeEvent(self,event):
        self.closing=True;self.rename_timer.stop();self.refresh_timer.stop();self.space_timer.stop();self.close_inspector()
        if hasattr(self,'events'):self.events.close()
        self.stop_drawing()
        self.stop_weights()
        from maya.api import OpenMaya as om
        if self.weight_undo_callback is not None:
            om.MMessage.removeCallback(self.weight_undo_callback); self.weight_undo_callback=None
        self.selection_timer.stop()
        super().closeEvent(event)

    def stop_weights(self):
        self.weight_timer.stop(); self.weight_plan=None; self.weight_signature=None
        self.revert_timer.stop();self.revert_plan=None
        if self.current_tool_id=='target.revert' and 'live' in self.widgets:self.widgets['live'][1].setChecked(False)
        if self.current_tool_id=='skin.bezier' and 'live' in self.widgets:
            self.widgets['live'][1].setChecked(False)

    def commit_revert(self):
        self.revert_timer.stop();self.revert_plan=None
        widget=self.widgets['retention'][1];block=QtCore.QSignalBlocker(widget);widget.setValue(1.);del block
        self.status.setText('当前形态已作为下一轮比例调整的起点。')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'result'):
            self.result.setColumnWidth(0, max(150, self.result.viewport().width() // 2))


_window = None


def show():
    global _window
    from maya import OpenMayaUI
    from ..host.qt import wrap_instance
    if _window is not None:
        _window.close()
        _window.deleteLater()
    pointer=OpenMayaUI.MQtUtil.mainWindow()
    parent=wrap_instance(pointer) if pointer else None
    _window=ToolWindow(parent)
    _window.setWindowFlags(QtCore.Qt.WindowType.Window)
    _window.show()
    return _window
