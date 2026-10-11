"""Static complete-source and XML audit for springMagic 30400."""
import hashlib,json,re,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
catalog=next(e for e in read('reports/source-audit/tool-catalog.json') if e['id']=='429adebfd36c');reference=Path(read('config/project.json')['reference_root']);path=reference/catalog['path'];raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==catalog['sha256'];lines=raw.decode('utf-8-sig').splitlines();assert len(lines)==1632
functions=[dict(name=re.match(r'^def\s+(\w+)\(',s).group(1),line=i+1) for i,s in enumerate(lines) if re.match(r'^def\s+(\w+)\(',s)]
resource=Path('MST5_2022_07_29_11_03_06/resource/tools/MSTools/MST_DATA/scripts/springMagic.ui');xmlpath=reference/resource;xmlraw=xmlpath.read_bytes();tree=ET.fromstring(xmlraw);callbacks=[];defined={f['name'] for f in functions}
for widget in tree.iter('widget'):
 for prop in widget.findall('property'):
  name=prop.get('name','');callback=prop.findtext('string')
  if name.startswith('+') and callback:callbacks.append(dict(widget=widget.get('name'),property=name,callback=callback.strip(),defined=callback.strip() in defined))
report=dict(source_id=catalog['id'],path=catalog['path'],sha256=catalog['sha256'],source_lines=1632,fully_read=True,read_ranges=[[1,1632]],legacy_executed=False,functions=functions,resources=[dict(path=str(resource).replace('\\','/'),sha256=hashlib.sha256(xmlraw).hexdigest(),lines=len(xmlraw.decode('utf-8-sig').splitlines()),xml_parsed_complete=True,callbacks=callbacks)],
 implemented_workflows=[dict(lines=[777,795],new_tools=['spring.wind']),dict(lines=[991,1107],new_tools=['spring.capsules','spring.plane','spring.environment','spring.environment_remove'])],
 remaining_workflows=[dict(lines=[582,776,874,990,1155,1579],name='spring solver with capsule/plane collisions, twist, inertia, tension, stretch, wind and loop/pose match'),dict(lines=[797,853],name='controller proxy binding and bake/clear'),dict(lines=[1109,1136],name='bind pose and straight pose'),dict(lines=[1582,1622],name='map shared bake/pose workflows and verify spring UI behavior'),dict(lines=[302,310],name='shared native Script Editor interface')],
 source_defects=[dict(lines=[1399,1399],issue='Wind expression uses undefined i; loop time variable is iii.'),dict(lines=[1227,1227,1446,1448],issue='A one-item plane list may contain None; plane collision dereferences that entry.'),dict(lines=[978,989],issue='Plane-follow helper calls get_trans(objTarget) in a commented experiment; active helper only projects once.'),dict(lines=[1112,1116],issue='Straight pose repeats selected bone reset and also clears jointOrient/rotateAxis, changing rest orientation.'),dict(lines=[1321,1322,1576,1577],issue='Wildcard cleanup deletes matching scene nodes beyond the invocation ownership.'),dict(lines=[855,872],issue='Capsules are discovered through substring names rather than explicit node metadata.'),dict(lines=[591,609],issue='Plane math assumes unit normals but reads a scaled world matrix axis.')],
 author='Yanbin Bai',version=30400,license_status='no-explicit-open-source-license-in-header',source_implementation_complete=False)
(ROOT/'reports/source-audit/springmagic-reading.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(lines=1632,functions=len(functions),xml_callbacks=len(callbacks),undefined_callbacks=[r['callback'] for r in callbacks if not r['defined']])))
