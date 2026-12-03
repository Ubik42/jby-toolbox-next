"""Helpers for adding tools: python mapkit.py <spec.json>

spec = {
  "after": "tool id to insert after in builtins TOOLS (optional, else append)",
  "tools": [{"id","label","category","entry","sources":[...], "form": "python literal", "help": "...",
             "source_text": "..."}],
  "map": {"batch","logic_record","validation_report","license_note"},
  "status": {"source_id": {"status": "...", "note"/"decision": "..."}},
  "form_updates"/"help_updates"/"source_updates": {"existing tool id": "new form literal / text"}
}
"""
import json, sys
from pathlib import Path
ROOT = Path.cwd()
spec = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
b = ROOT/'src/ubik_maya_tools/core/builtins.py'
text = b.read_text(encoding='utf-8')
for t in spec['tools']:
    line = next((l for l in text.split('\n') if l.startswith('    (%r,' % t['id'])), None)
    if line and repr(t['entry']) not in line:
        sys.exit('工具 id 已被其他入口占用：%s -> %s' % (t['id'], line.strip()))
rows = ''.join('    (%r, %r, %r, %r, %r),\n' % (t['id'], t['label'], t['category'], t['entry'], tuple(t['sources']))
               for t in spec['tools'] if repr(t['id']) not in text)
if spec.get('header') and rows:
    rows = '    # %s\n' % spec['header'] + rows
if rows:
    anchor = spec.get('after')
    if anchor:
        lines = text.split('\n')
        index = next(i for i, line in enumerate(lines) if line.startswith('    (%r,' % anchor))
        lines.insert(index+1, rows.rstrip('\n'))
        text = '\n'.join(lines)
    else:
        text = text.replace('\n)\n\n\ndef builtin_registry', '\n' + rows.rstrip('\n') + '\n)\n\n\ndef builtin_registry', 1)
    b.write_text(text, encoding='utf-8', newline='\n')
f = ROOT/'src/ubik_maya_tools/ui/forms.py'
ftext = f.read_text(encoding='utf-8')
add = []
for t in spec['tools']:
    if "FORMS[%r]" % t['id'] in ftext:
        continue
    add.append('FORMS[%r]=%s' % (t['id'], t.get('form', '[]')))
    add.append('HELP[%r]=%r' % (t['id'], t['help']))
    add.append('SOURCES[%r]=%r' % (t['id'], t['source_text']))
if add:
    ftext = ftext.rstrip('\n') + '\n' + '\n'.join(add) + '\n'
# Replace whole one-line entries of existing tools: form_updates / help_updates / source_updates.
for key, table, literal in (('form_updates', 'FORMS', True), ('help_updates', 'HELP', False),
                            ('source_updates', 'SOURCES', False)):
    for tool_id, value in spec.get(key, {}).items():
        lines = ftext.split('\n')
        index = next(i for i, line in enumerate(lines) if line.startswith('%s[%r]=' % (table, tool_id)))
        lines[index] = '%s[%r]=%s' % (table, tool_id, value if literal else repr(value))
        ftext = '\n'.join(lines)
f.write_text(ftext, encoding='utf-8', newline='\n')
m = ROOT/'config/migration-map.json'
mapping = json.loads(m.read_text(encoding='utf-8'))
catalog = {c['id']: c for c in json.loads((ROOT/'reports/source-audit/tool-catalog.json').read_text(encoding='utf-8'))}
have = {(e['source_id'], e.get('new_tool_id')) for e in mapping}
meta = spec.get('map', {})
for t in spec['tools']:
    for s in t['sources']:
        if (s, t['id']) in have:
            continue
        c = catalog[s]
        mapping.append({'source_id': s, 'source_name': c['name'], 'source_path': c['path'], 'source_sha256': c['sha256'],
                        'new_tool_id': t['id'], 'entrypoint': 'ubik_maya_tools.' + t['entry'],
                        'logic_read': True, 'logic_implemented': True, 'scene_validated_maya': ['2025'],
                        'ui_integrated': True, 'batch': meta.get('batch'), 'validation_report': meta.get('validation_report'),
                        'logic_record': meta.get('logic_record'),
                        'source_license_notes': [meta['license_note']] if meta.get('license_note') else []})
m.write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
st = ROOT/'config/source-status.json'
status = json.loads(st.read_text(encoding='utf-8'))
for k, v in spec.get('status', {}).items():
    status[k] = v
st.write_text(json.dumps(status, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
print('ok', len(spec['tools']))
