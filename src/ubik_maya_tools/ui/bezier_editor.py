"""Native Qt6 cubic weight editor with mirror and grid gestures."""
from ..host.qt import QtCore,QtGui,QtWidgets
from ..core.bezier import DEFAULT_CURVE

class BezierEditor(QtWidgets.QWidget):
    valueChanged=QtCore.Signal()
    def __init__(self,parent=None):
        super().__init__(parent); self.points=[list(p) for p in DEFAULT_CURVE]; self.drag=None
        self.setMinimumSize(260,180); self.setMaximumHeight(240)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,QtWidgets.QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
        self.setToolTip('用户拖动两个控制点。Ctrl 会镜像另一点；X 会吸附网格。')
    def value(self): return tuple(tuple(p) for p in self.points)
    def sizeHint(self): return QtCore.QSize(420,180)
    def setValue(self,points): self.points=[list(p) for p in points]; self.update(); self.valueChanged.emit()
    def point(self,p): return QtCore.QPointF(12+p[0]*(self.width()-24),self.height()-12-p[1]*(self.height()-24))
    def paintEvent(self,event):
        painter=QtGui.QPainter(self); painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(),QtGui.QColor('#1b222b'))
        painter.setPen(QtGui.QPen(QtGui.QColor('#354151'),1))
        for i in range(7):
            painter.drawLine(self.point((i/6,0)),self.point((i/6,1)))
            painter.drawLine(self.point((0,i/6)),self.point((1,i/6)))
        ps=[self.point(p) for p in self.points]; path=QtGui.QPainterPath(ps[0]); path.cubicTo(*ps[1:])
        painter.setPen(QtGui.QPen(QtGui.QColor('#ffcf58'),3)); painter.drawPath(path)
        painter.setPen(QtGui.QPen(QtGui.QColor('#55d6bd'),1,QtCore.Qt.PenStyle.DashLine))
        painter.drawLine(ps[0],ps[1]); painter.drawLine(ps[2],ps[3])
        painter.setBrush(QtGui.QColor('#55d6bd')); painter.setPen(QtCore.Qt.PenStyle.NoPen)
        for p in ps[1:3]: painter.drawEllipse(p,6,6)
    def mousePressEvent(self,event):
        if event.button()!=QtCore.Qt.MouseButton.LeftButton: return
        self.setFocus()
        for i in (1,2):
            delta=event.position()-self.point(self.points[i])
            if delta.x()**2+delta.y()**2<=144: self.drag=i; break
    def mouseMoveEvent(self,event):
        if self.drag is None: return
        x=max(0.,min(1.,(event.position().x()-12)/(self.width()-24)))
        y=max(0.,min(1.,1-(event.position().y()-12)/(self.height()-24)))
        if getattr(self,'snap',False):
            x=round(x*12)/12; y=round(y*12)/12
        self.points[self.drag]=[x,y]
        if event.modifiers() & QtCore.Qt.KeyboardModifier.ControlModifier: self.points[3-self.drag]=[1-x,1-y]
        self.update(); self.valueChanged.emit()
    def mouseReleaseEvent(self,event): self.drag=None
    def keyPressEvent(self,event):
        if event.key()==QtCore.Qt.Key.Key_X: self.snap=True
        else: super().keyPressEvent(event)
    def keyReleaseEvent(self,event):
        if event.key()==QtCore.Qt.Key.Key_X: self.snap=False
        else: super().keyReleaseEvent(event)
    def focusOutEvent(self,event): self.snap=False; self.drag=None; super().focusOutEvent(event)
