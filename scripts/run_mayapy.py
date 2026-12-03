"""Run a validation script in mayapy and exit without Maya library cleanup.

maya.standalone.uninitialize() flushes the undo queue during library cleanup.
After dynamics nodes (fields, particles, nCloth) are created, that flush can
crash in DynSlice.dll and open the Autodesk error-report dialog. This runner
makes uninitialize() a no-op and ends the process with TerminateProcess,
which also skips the DLL static destructors (os._exit still runs them).
"""
import os
import runpy
import sys
import traceback

script = os.path.abspath(sys.argv[1])
sys.argv = [script] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(script))

import maya.standalone  # noqa: E402

maya.standalone.uninitialize = lambda *args, **kwargs: None

code = 0
try:
    runpy.run_path(script, run_name='__main__')
except SystemExit as exc:
    code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
except BaseException:
    traceback.print_exc()
    code = 1
sys.stdout.flush()
sys.stderr.flush()
if os.name == 'nt':
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.TerminateProcess.argtypes = (ctypes.c_void_p, ctypes.c_uint)
    kernel32.TerminateProcess(ctypes.c_void_p(-1), code)  # -1: current process
os._exit(code)
