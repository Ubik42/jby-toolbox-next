"""Audit all legacy XML control callbacks as static source data."""
import json,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
reading=next(e for e in read('config/source-reading.json') if e['source_id']=='47347b6fa191');resource=reading['resources'][0]
reference=Path(read('config/project.json')['reference_root']);path=reference/resource['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==resource['sha256']
functions={e['name']:e['line'] for e in read('reports/source-audit/skinmagic-structure.json')['functions']}
buttons=read('reports/source-audit/skinmagic-callback-coverage.json');button_map={e['widget']:e for e in buttons['callbacks']};rows=[]
groups={
 'paintVertexOnCmd':('mapped-ui-control',['weight.inspect','weight.color_create'],'Weight-page color toggle creates an owned live proxy.'),
 'paintVertexOffCmd':('mapped-ui-control',['weight.inspect','weight.color_clear'],'Weight-page toggle clears only newly owned overlays; preexisting proxies remain.'),
 'setVertexSizeCmd':('mapped-ui-control',['mesh.vertex_display'],'Native vertex size is an explicit size field with Undo support.'),
 'mirrorXSelectedCmd':('mapped-ui-control',['weight.mirror'],'Plane and direction are explicit native workbench parameters.'),
 'mirrorYSelectedCmd':('mapped-ui-control',['weight.mirror'],'Plane and direction are explicit native workbench parameters.'),
 'mirrorZSelectedCmd':('mapped-ui-control',['weight.mirror'],'Plane and direction are explicit native workbench parameters.'),
 'boneListSelectedCmd':('mapped-ui-control',['weight.inspect'],'A selected influence row sets the editing target, optionally synchronizes viewport bone selection and updates color. Legacy lodTargetBone_listBox incorrectly points to this weight-list callback; unified LoD rows pair source and receiver directly.'),
 'weightToolOnCmd':('mapped-ui-control',['weight.inspect'],'Enable live read-only inspection. Legacy callback calls weightToolOn, whose implementation is commented out at 2211-2220; original SelectionChanged registration remains active at 4424.'),
 'weightToolOffCmd':('mapped-ui-control',['weight.inspect'],'Disable live inspection; manual refresh and explicit edits remain available.'),
 'renameUpdatePreviewCmd':('mapped-ui-control',['name.rename'],'Automatically refresh on parameter or selection changes; manual preview remains available.'),
 'renameUpdatePreview':('mapped-ui-control',['name.rename'],'Template mode participates in automatic preview without scene mutation.'),
 'renameStartChangeCmd':('mapped-ui-control',['name.rename'],'An integer start field validates the input and refreshes the preview; English ordinal labels are replaced by Chinese field labels.'),
 'lodBoneListSelectedCmd':('mapped-ui-control',['weight.lod_inspect','weight.lod_receiver'],'Source and receiver appear in one selectable row, replacing synchronization between two independent lists.'),
 'languageSelectedCmd':('administrative-scope-decision',[],'Unified UI uses simplified Chinese; legacy callback copies a UI file and re-executes the old script.')}
for widget in ET.parse(path).getroot().iter('widget'):
 for prop in widget.findall('property'):
  callback=prop.findtext('string')
  if not callback or not prop.get('name','').startswith('+'):continue
  callback=callback.strip();assert callback in functions,callback
  row=dict(widget=widget.get('name'),class_name=widget.get('class'),property=prop.get('name'),callback=callback,source_line=functions[callback])
  if widget.get('class')=='QPushButton':
   old=button_map[row['widget']];assert old['callback']==callback;row.update(kind=old['kind'],new_tools=old['new_tools'],note=old['note'],validation_reports=old['validation_reports'])
  else:
   kind,tools,note=groups[callback];row.update(kind=kind,new_tools=tools,note=note,validation_reports=['reports/validation/batch015-interaction-gui.json','reports/validation/ui015-interaction.json'])
   if callback=='setVertexSizeCmd':row['validation_reports']=['reports/validation/batch015-inspection.json','reports/validation/ui015-inspection.json']
   elif callback in {'mirrorXSelectedCmd','mirrorYSelectedCmd','mirrorZSelectedCmd'}:row['validation_reports']=['reports/validation/batch015-mirror.json','reports/validation/ui015-mirror.json']
   if row['widget']=='lodTargetBone_listBox':row['note']='Original +selectCommand calls the weight-page boneListSelectedCmd. New LoD result rows keep source and receiver together; they never invoke weight-page actions.'
  rows.append(row)
assert len(rows)==91 and sum(r['class_name']!='QPushButton' for r in rows)==30
audit=dict(source_id=reading['source_id'],source_path=reading['path'],source_sha256=reading['sha256'],xml_path=resource['path'],xml_sha256=resource['sha256'],legacy_executed=False,xml_callback_count=91,button_callbacks=61,non_button_callbacks=30,functional_callbacks_mapped=83,administrative_scope_decisions=8,callbacks=rows,
 implicit_workflows=[dict(name='SelectionChanged weight refresh and rename preview',source_lines=[1267,1365,4406,4409,4424,4425],implementation=['ui/skin_inspector.py','ui/window.py','host/workbench_events.py']),dict(name='New/Open scene reset and window close cleanup',source_lines=[1056,1084,4422,4427],implementation=['ui/window.py','ui/skin_inspector.py','host/workbench_events.py']),dict(name='Vertex selection priority lifecycle',source_lines=[1150,1167,1186],implementation=['host/vertex_priority.py','ui/skin_inspector.py'])],
 scope='All 91 XML control callback declarations and listed implicit workflows; all 214 source declarations are recorded separately in the function audit.',function_audit_report='reports/source-audit/skinmagic-function-coverage.json',source_implementation_complete=False)
for r in rows:
 for p in r['validation_reports']:assert (ROOT/p).is_file(),p
(ROOT/'reports/source-audit/skinmagic-ui-control-coverage.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(xml_callbacks=91,non_button_callbacks=30,functional=83,administrative=8)))
