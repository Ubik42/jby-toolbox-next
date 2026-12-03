"""Run with mayapy after `python install/install.py --maya-app-dir local/install_test`.

MAYA_APP_DIR must point at local/install_test. Checks that the module path loads and
that every registered entry point imports.
"""
import importlib
import sys

from maya import standalone
standalone.initialize(name='python')

assert not any('maya-unified-tools' in p and p.endswith('src') and p == sys.path[0] for p in sys.path[:1])
import ubik_maya_tools
from ubik_maya_tools.core.builtins import builtin_registry

failed = []
tools = builtin_registry().list_tools()
for tool in tools:
    try:
        builtin_registry().resolve(tool.id)
    except Exception as error:  # report every broken entry at once
        failed.append(f'{tool.id}: {error}')
print('module', ubik_maya_tools.__file__)
print('\n'.join(failed) or f'PASSED {len(tools)} entry imports')
standalone.uninitialize()
sys.exit(1 if failed else 0)
