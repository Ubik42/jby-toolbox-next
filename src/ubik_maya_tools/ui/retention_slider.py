"""Retention amount with a slider and a precise numeric input."""
from ..host.qt import QtCore,QtWidgets

class RetentionSlider(QtWidgets.QWidget):
    valueChanged=QtCore.Signal(float)
    def __init__(self,parent=None):
        super().__init__(parent)
        row=QtWidgets.QHBoxLayout(self);row.setContentsMargins(0,0,0,0)
        self.slider=QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal);self.slider.setRange(-500,1500)
        self.number=QtWidgets.QDoubleSpinBox();self.number.setRange(-.5,1.5);self.number.setDecimals(3);self.number.setSingleStep(.01)
        self.slider.setAccessibleName('形态保留比例滑杆');self.number.setAccessibleName('形态保留比例数值')
        row.addWidget(self.slider,1);row.addWidget(self.number)
        self.slider.valueChanged.connect(lambda v:self.setValue(v/1000))
        self.number.valueChanged.connect(self.setValue);self.setValue(1.)
    def value(self):return self.number.value()
    def setValue(self,value):
        before=self.value();a=QtCore.QSignalBlocker(self.slider);b=QtCore.QSignalBlocker(self.number)
        self.number.setValue(value);self.slider.setValue(round(self.value()*1000));del a,b
        if before!=self.value():self.valueChanged.emit(self.value())
