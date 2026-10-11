"""Read the current host versions without initializing a scene or UI."""
import sys


def describe_runtime() -> dict:
    import importlib
    from .qt import BINDING, QtCore, shiboken
    binding_module = importlib.import_module(BINDING)
    return {'python': sys.version, 'executable': sys.executable,
            'binding': BINDING, 'pyside': binding_module.__version__,
            'qt': QtCore.qVersion(), 'shiboken': shiboken.__version__}
