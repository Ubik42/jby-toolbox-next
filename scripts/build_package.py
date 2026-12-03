"""Build the delivery zip and the generated tool list.

    python scripts/build_package.py

Writes docs/TOOLS.md (from the registry and form help) and dist/ubik-maya-tools-<version>.zip.
"""
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'install'))

from install import VERSION  # noqa: E402
from ubik_maya_tools.core.builtins import builtin_registry  # noqa: E402
from ubik_maya_tools.ui.forms import HELP, SOURCES  # noqa: E402

INCLUDE = ['src', 'install', 'docs/licenses', 'docs/USER_GUIDE.md', 'docs/TOOLS.md', 'README.md',
           'reports/migration-coverage.csv']


def write_tool_list():
    groups = defaultdict(list)
    for tool in builtin_registry().list_tools():
        groups[tool.category].append(tool)
    lines = ['# 工具清单', '', '本文件由 `scripts/build_package.py` 根据注册表生成。', '']
    for category in sorted(groups, key=lambda c: -len(groups[c])):
        lines += [f'## {category}（{len(groups[category])}）', '']
        for tool in groups[category]:
            lines.append(f'- **{tool.label}** `{tool.id}`：{HELP.get(tool.id, "")}')
            if SOURCES.get(tool.id):
                lines.append(f'  - 来源：{SOURCES[tool.id]}')
        lines.append('')
    (ROOT / 'docs/TOOLS.md').write_text('\n'.join(lines), encoding='utf-8')


def build_zip():
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    target = dist / f'ubik-maya-tools-{VERSION}.zip'
    prefix = f'ubik-maya-tools-{VERSION}/'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for item in INCLUDE:
            path = ROOT / item
            files = [path] if path.is_file() else sorted(p for p in path.rglob('*') if p.is_file())
            for file in files:
                if '__pycache__' in file.parts or file.suffix in {'.pyc', '.pyo'}:
                    continue
                archive.write(file, prefix + file.relative_to(ROOT).as_posix())
    return target


if __name__ == '__main__':
    write_tool_list()
    print(build_zip())
