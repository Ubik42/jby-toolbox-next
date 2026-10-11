"""Check project declarations and the host Qt bridge, without creating a scene."""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from ubik_maya_tools.core.registry import ToolRegistry, ToolSpec
from ubik_maya_tools.host.runtime import describe_runtime
from ubik_maya_tools.host.qt import QAction, QActionGroup, QShortcut, qt_enum


def main():
    parsed = 0
    for folder in ('src', 'tools'):
        for path in (ROOT / folder).rglob('*.py'):
            ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            parsed += 1
    registry = ToolRegistry()
    spec = ToolSpec(id='preparation', label='准备检查', category='开发')
    registry.register(spec)
    assert registry.list_tools() == (spec,)
    try:
        registry.resolve(spec.id)
    except RuntimeError:
        pass
    else:
        raise AssertionError('An unimplemented tool became runnable')
    try:
        registry.register(spec)
    except ValueError:
        pass
    else:
        raise AssertionError('Duplicate registration was accepted')
    assert QAction and QActionGroup and QShortcut
    from ubik_maya_tools.core.builtins import builtin_registry
    builtins=builtin_registry()
    for ready in builtins.list_tools():
        assert callable(builtins.resolve(ready.id)), ready.id
    assert qt_enum('WindowType', 'Window') is not None
    result = describe_runtime()
    result.update(project_python_files_parsed=parsed, ready_entrypoints_resolved=len(builtins.list_tools()), registry_checks='pass', qt_bridge='pass',
                  scene_initialized=False, tool_functionality_validated=False)
    filename = 'preparation-' + result['binding'].lower() + '.json'
    target = ROOT / 'reports' / filename
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
