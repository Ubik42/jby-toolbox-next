"""Colored parent-space interval preview inside the unified workbench."""
import hashlib

from ..host.qt import QtCore, QtGui, QtWidgets


COLORS = ('#6fb7ee','#ed9c64','#98d68b','#db8bdd','#e6cd70','#73d5d1','#e88eac')


class SpaceTimeline(QtWidgets.QWidget):
    target_selected=QtCore.Signal(str)
    control_selected=QtCore.Signal(str)
    repair_requested=QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.records=[]
        self.current_time=None
        self.setMouseTracking(True)
        self.setAccessibleName('父级目标时间区间图')
        self.setMinimumHeight(92)
        self.setMinimumWidth(320)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,QtWidgets.QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QtCore.QSize(520,max(92,32+len(self.records)*38))

    def set_records(self,records):
        self.records=list(records)
        self.setMinimumHeight(max(92,32+len(records)*38))
        self.updateGeometry()
        self.update()

    def set_current_time(self,time):
        if self.current_time!=time:
            self.current_time=time
            self.update()

    def _color(self,targets):
        if not targets:return QtGui.QColor('#596675')
        identity='|'.join(targets).encode('utf-8')
        index=int.from_bytes(hashlib.sha256(identity).digest()[:2],'big')%len(COLORS)
        return QtGui.QColor(COLORS[index])

    def _layout(self):
        intervals=[item for row in self.records for item in row['intervals']]
        if not intervals:return None
        start=min(item['start'] for item in intervals)
        end=max(item['end_exclusive'] for item in intervals)
        return start,end,145,max(1,self.width()-157)

    def _segments(self):
        layout=self._layout()
        if not layout:return []
        start,end,x,width=layout
        span=max(end-start,1e-8)
        segments=[]
        for row_index,row in enumerate(self.records):
            y=25+row_index*38
            for item in row['intervals']:
                left=x+width*(item['start']-start)/span
                right=x+width*(item['end_exclusive']-start)/span
                segments.append((QtCore.QRectF(left,y,max(right-left,1),25),item,row['control']))
        return segments

    def paintEvent(self,event):
        painter=QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(),QtGui.QColor('#202a35'))
        layout=self._layout()
        if not layout:
            painter.setPen(QtGui.QColor('#9aaabc'))
            painter.drawText(self.rect(),QtCore.Qt.AlignmentFlag.AlignCenter,'执行后显示父级时间区间')
            return
        start,end,x,width=layout
        painter.setPen(QtGui.QColor('#9aaabc'))
        painter.drawText(x,17,f'{start:g}')
        painter.drawText(x+width-75,17,75,18,QtCore.Qt.AlignmentFlag.AlignRight,f'{end:g}（不含）')
        for index,row in enumerate(self.records):
            label=row['control'].rsplit('|',1)[-1]
            painter.drawText(8,25+index*38,130,25,QtCore.Qt.AlignmentFlag.AlignVCenter,label)
        for rect,item,_ in self._segments():
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.setBrush(self._color(item['targets']))
            painter.drawRoundedRect(rect,3,3)
            if rect.width()>55:
                painter.setPen(QtGui.QColor('#17222d'))
                text='、'.join(target.rsplit('|',1)[-1] for target in item['targets']) or '自由'
                painter.drawText(rect.adjusted(5,0,-5,0),QtCore.Qt.AlignmentFlag.AlignCenter,
                                 painter.fontMetrics().elidedText(text,QtCore.Qt.TextElideMode.ElideRight,int(rect.width()-10)))
        if self.current_time is not None and start<=self.current_time<end:
            marker=x+width*(self.current_time-start)/max(end-start,1e-8)
            painter.setPen(QtGui.QPen(QtGui.QColor('#ffcf58'),2))
            painter.drawLine(QtCore.QPointF(marker,20),QtCore.QPointF(marker,22+len(self.records)*38))

    def mouseMoveEvent(self,event):
        for rect,item,_ in self._segments():
            if rect.contains(event.position()):
                text='、'.join(item['targets']) or '自由状态'
                self.setToolTip(f"{item['start']:g} 至 {item['end_exclusive']:g}（右侧不含）\n{text}")
                return
        self.setToolTip('')

    def contextMenuEvent(self,event):
        for rect,item,control in self._segments():
            if not rect.contains(event.pos()):continue
            menu=QtWidgets.QMenu(self)
            target=item['targets'][0] if len(item['targets'])==1 else None
            select_target=menu.addAction('选择驱动物体') if target else None
            select_control=menu.addAction('选择控制器')
            fix=menu.addAction('修复播放范围内切换跳变')
            chosen=menu.exec(event.globalPos())
            if chosen==select_target:self.target_selected.emit(target)
            elif chosen==select_control:self.control_selected.emit(control)
            elif chosen==fix:self.repair_requested.emit(control)
            event.accept()
            return
        super().contextMenuEvent(event)
