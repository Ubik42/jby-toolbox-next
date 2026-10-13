import json,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
project=json.loads((ROOT/'config/project.json').read_text(encoding='utf-8'))
cat=json.loads((ROOT/'reports/source-audit/tool-catalog.json').read_text(encoding='utf-8'))
source=next(x for x in cat if x['id']=='14e584c4840a');path=Path(project['reference_root'])/source['path'];raw=path.read_bytes();text=raw.decode('utf-8-sig');lines=text.splitlines();assert hashlib.sha256(raw).hexdigest()==source['sha256']
entries=[]
positions=[(i,re.search(r'global proc (?:\w+\[\] |\w+ )?(\w+)\(',line).group(1)) for i,line in enumerate(lines) if line.startswith('global proc')]
roles={
'craOffsetKeys':('mapped-ui',['animation.offset_keys','animation.infinity','animation.select_time_curves','workbench.graph_editor']),
'craOffsetKeysWrapper':('mapped-ui',['animation.offset_keys']),
'craOffsetKeysProc':('mapped-implementation',['animation.offset_keys']),
'craOffsetKeysInvertArray':('mapped-implementation',['animation.offset_keys']),
'craOffsetKeysRandArray':('mapped-implementation',['animation.offset_keys']),
'craOffsetKeysGetCBAttrs':('mapped-implementation',['animation.offset_keys','animation.infinity']),
'craOffsetKeysCycle':('mapped-implementation',['animation.infinity']),
'craOffsetKeysAboutScript':('attribution-preserved-in-provenance',[]),
'craXPMDataToString':('legacy-icon-export-replaced-by-native-ui',[]),
'craXPMCreator':('legacy-icon-export-replaced-by-native-ui',[])}
assert len(positions)==10 and set(roles)=={name for _,name in positions}
for index,(start,name) in enumerate(positions):
 end=positions[index+1][0] if index+1<len(positions) else 461
 role,tools=roles[name];entries.append(dict(name=name,start_line=start+1,end_line=end,disposition=role,tools=tools,sha256=hashlib.sha256('\n'.join(lines[start:end]).encode('utf-8')).hexdigest()))
report=dict(source_id=source['id'],source_path=source['path'],sha256=source['sha256'],full_text_read=True,source_lines=len(lines),declarations=entries,legacy_executed=False,author='Carlos Rico Adega',license='MIT text in source lines 4-28',source_implementation_complete=True,scope_decisions=['Original XPM export and about-window presentation replaced by unified native UI and provenance; no user icon-directory writes.','Original stagger/random optionVar preference storage replaced by explicit workbench parameters; legacy optionVars are not imported.','Zero random amount is a no-op. Nonzero random retains original amount-plus-sign sampling and integer time truncation.'],scene_report='reports/validation/batch017-offsets.json',ui_report='reports/validation/ui017-offsets.json')
(ROOT/'reports/source-audit/offset-keys-reading.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
license_path=ROOT/'docs/licenses/offset-keyframes-MIT.txt';license_path.parent.mkdir(exist_ok=True);license_path.write_text('\n'.join(lines[3:28])+'\n',encoding='utf-8')
source=next(x for x in cat if x['id']=='f59bc558d337');folder=Path(project['reference_root'])/'MST5_2022_07_29_11_03_06/resource/tools/MSTools/MST_DATA/scripts/Filter'
report=dict(source_id=source['id'],entry_path=source['path'],entry_sha256=source['sha256'],entry_lines=5,entry_read=True,full_logic_read=False,legacy_executed=False,dependency='Filter.CurveFilter; adjacent CurveFilterFunctions.pyc call relationship is not yet confirmed',available_files=[dict(name=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(folder.iterdir()) if p.is_file()],missing_sources=['Filter/CurveFilter.py','Filter/CurveFilterFunctions.py'],next_action='Read author public article and search readable upstream; no source or implementation coverage claimed.')
(ROOT/'reports/source-audit/curve-filter-entry.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Recorded 462 source lines, 10 declarations, MIT attribution and CurveFilter dependency gap.')
