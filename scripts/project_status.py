"""Check registry/form consistency and regenerate coverage counts.

Runs with any Python 3.11+, without Maya:
    python scripts/project_status.py          # check and print summary
    python scripts/project_status.py --write  # also rewrite generated files

Single sources of truth:
    src/ubik_maya_tools/core/builtins.py   registered tools
    config/migration-map.json              source -> tool mapping
    config/source-status.json              per-source status: full | partial | decided | pending
Generated:
    reports/migration-coverage.csv, the "summary" block of config/development-state.json
"""
import ast
import csv
import json
import py_compile
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(SRC))
STATUS_TEXT = {'full': '已完整覆盖', 'partial': '部分覆盖', 'decided': '已处理（不迁移或合并）', 'pending': '待处理'}


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def defined_names(module):
    path = SRC / Path(*module.split('.')).with_suffix('.py')
    tree = ast.parse(path.read_text(encoding='utf-8'))
    return {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))} | {
        target.id for node in tree.body if isinstance(node, ast.Assign) for target in node.targets
        if isinstance(target, ast.Name)}


def check():
    errors = []
    for path in SRC.rglob('*.py'):
        try:
            py_compile.compile(str(path), doraise=True, cfile=None)
        except py_compile.PyCompileError as error:
            errors.append(f'编译失败：{error.msg}')
    from ubik_maya_tools.core.builtins import builtin_registry
    from ubik_maya_tools.ui import forms
    tools = builtin_registry().list_tools()
    ids = {tool.id for tool in tools}
    for name in ('FORMS', 'HELP', 'SOURCES'):
        table = getattr(forms, name)
        for missing in sorted(ids - set(table)):
            errors.append(f'{name} 缺少 {missing}')
        for extra in sorted(set(table) - ids):
            errors.append(f'{name} 有未注册条目 {extra}')
    cache = {}
    for tool in tools:
        module, function = tool.entrypoint.split(':', 1)
        module = module[len('ubik_maya_tools.'):]
        if module not in cache:
            cache[module] = defined_names('ubik_maya_tools.' + module)
        if function not in cache[module]:
            errors.append(f'{tool.id} 的入口不存在：{tool.entrypoint}')
    catalog = {item['id']: item for item in load('reports/source-audit/tool-catalog.json')}
    status = load('config/source-status.json')
    for entry in load('config/migration-map.json'):
        if entry['source_id'] not in catalog:
            errors.append(f"映射来源不在清单中：{entry['source_id']}")
        if entry.get('new_tool_id') and entry['new_tool_id'] not in ids:
            errors.append(f"映射工具未注册：{entry['new_tool_id']}")
    for source_id, item in status.items():
        if source_id not in catalog:
            errors.append(f'状态来源不在清单中：{source_id}')
        if item['status'] not in STATUS_TEXT:
            errors.append(f"未知状态 {item['status']}：{source_id}")
        if item['status'] == 'decided' and not item.get('decision'):
            errors.append(f'已处理来源缺少决定说明：{source_id}')
    for source_id in set(catalog) - set(status):
        errors.append(f'来源缺少状态：{source_id}')
    for tool in tools:
        for source_id in tool.source_ids:
            if source_id not in catalog:
                errors.append(f'{tool.id} 的来源不在清单中：{source_id}')
    return tools, catalog, status, errors


def summary(tools, catalog, status):
    counts = Counter(item['status'] for item in status.values())
    remaining = Counter(catalog[s]['category'] for s, item in status.items() if item['status'] == 'pending')
    return {'source_total': len(catalog), 'tools_registered': len(tools),
            'sources_full': counts['full'], 'sources_partial': counts['partial'],
            'sources_decided': counts['decided'], 'sources_pending': counts['pending'],
            'pending_by_category': dict(remaining.most_common())}


def write(tools, catalog, status, result):
    by_source = {}
    for tool in tools:
        for source_id in tool.source_ids:
            by_source.setdefault(source_id, []).append(tool.id)
    with open(ROOT / 'reports/migration-coverage.csv', 'w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['source_id', 'source_name', 'category', 'source_path', 'status', 'note', 'new_tools'])
        for source_id, item in sorted(catalog.items(), key=lambda pair: (pair[1]['category'], pair[1]['name'])):
            entry = status[source_id]
            note = entry.get('decision') or entry.get('note', '')
            writer.writerow([source_id, item['name'], item['category'], item['path'],
                             STATUS_TEXT[entry['status']], note, ' '.join(by_source.get(source_id, []))])
    state_path = ROOT / 'config/development-state.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    state['summary'] = result
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    tools, catalog, status, errors = check()
    result = summary(tools, catalog, status)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    for error in errors:
        print('错误：' + error)
    if '--write' in sys.argv and not errors:
        write(tools, catalog, status, result)
        print('已更新 reports/migration-coverage.csv 与 config/development-state.json')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
