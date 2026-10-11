"""Use the Qt binding supplied by Maya; expose one interface to tool UIs."""
import importlib
import sys


def _binding_name() -> str:
    # Reading the API version does not initialize standalone or execute userSetup.
    try:
        from maya import OpenMaya
    except ImportError:
        raise RuntimeError('Qt 接口需要 Maya 自带的 Python 环境。') from None
    api_version = OpenMaya.MGlobal.apiVersion()
    if api_version < 20250000:
        raise RuntimeError('统一工具需要 Maya 2025 或更新版本。')
    return 'PySide6'


BINDING = _binding_name()
other = 'PySide2'
if any(name == other or name.startswith(other + '.') for name in sys.modules):
    raise RuntimeError(f'当前 Maya 已加载 {other}，与宿主要求的 {BINDING} 冲突。')

QtCore = importlib.import_module(BINDING + '.QtCore')
QtGui = importlib.import_module(BINDING + '.QtGui')
QtWidgets = importlib.import_module(BINDING + '.QtWidgets')
shiboken = importlib.import_module('shiboken6')
QAction = getattr(QtGui, 'QAction', None) or QtWidgets.QAction
QActionGroup = getattr(QtGui, 'QActionGroup', None) or QtWidgets.QActionGroup
QShortcut = getattr(QtGui, 'QShortcut', None) or QtWidgets.QShortcut


def qt_enum(group: str, member: str):
    """Resolve a Qt6 scoped enum, with a Qt5 fallback where required."""
    scoped = getattr(QtCore.Qt, group, None)
    if scoped is not None and hasattr(scoped, member):
        return getattr(scoped, member)
    return getattr(QtCore.Qt, member)


def wrap_instance(pointer: int, base=None):
    return shiboken.wrapInstance(int(pointer), base or QtWidgets.QWidget)
