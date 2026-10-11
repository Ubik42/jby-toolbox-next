"""Build a source-to-entry audit without importing or executing legacy code."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.core.builtins import builtin_registry

def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
source=read('reports/source-audit/skinmagic-structure.json')
entry=next(e for e in read('config/source-reading.json') if e['source_id']==source['source_id'])
functions={f['name']:f['line'] for f in source['functions']}
tools={t.id:t for t in builtin_registry().list_tools()}
mapping={}
def bind(callbacks,ids,note='',kind='mapped-action'):
 for callback in callbacks.split():mapping[callback]=dict(new_tools=ids.split(),kind=kind,note=note)
bind('setWeight0Cmd setWeight01Cmd setWeight025Cmd setWeight05Cmd setWeight075Cmd setWeight09Cmd setWeight1Cmd setWeightFromValueCmd plusWeightCmd minusWeightCmd','weight.set','The unified value and mode fields replace preset buttons; original preset values are 0, .1, .25, .5, .75, .9, 1.')
bind('copyWeightCmd','weight.copy_vertex');bind('pasteWeightCmd','weight.paste_vertex')
for callback,mode in [('shrinkSelectionCmd','shrink'),('growSelectionCmd','grow'),('ringSelectionCmd','ring'),('elementSelectionCmd','element'),('waveSelectionCmd','wave')]:bind(callback,'weight.select_vertices','Use mode='+mode)
bind('addBoneCmd removeBoneCmd','weight.inspect','Original functions only add existing zero-weight influences to the displayed list or hide zero rows; they do not register or remove actual skinCluster influences. Unified filters expose registered zero influences, positive rows, explicit influences and case-insensitive names.','mapped-display-controls')
for callback,tool in [('relaxWeightCmd','weight.smooth'),('reSkinPickBoneCmd','weight.hold_rebind'),('reSkinCmd','weight.rebind'),('exportVtxWeightCmd','weight.export'),('importVtxWeightCmd','weight.import'),('normalizeWeightCmd','weight.normalize'),('mirrorWeightCmd','weight.mirror'),('swapWeightCmd','weight.swap'),('pruneWeightCmd','weight.prune'),('loadSourceVtxCmd','weight.hold_sources'),('copyClosestVtxCmd','weight.nearest'),('checkInfluenceCmd','weight.check_count'),('selectWeightedBoneCmd','weight.select_influences'),('vertexSizeCmd','mesh.vertex_display'),('transferWeightCmd','skin.copy'),('renameMakeCmd','name.rename'),('lodAddButtonCmd','weight.lod_add'),('lodRemoveButtonCmd','weight.lod_remove'),('lodSaveButtonCmd','weight.lod_save'),('lodLoadButtonCmd','weight.lod_load'),('lodClearButtonCmd','weight.lod_clear'),('lodRefreshButtonCmd','weight.lod_inspect'),('lodMakeButtonCmd','weight.lod_apply'),('removeUnknowNodeButtonCmd','scene.remove_unknown'),('meshCleanUpButtonCmd','mesh.prepare'),('deformerOKCmd','animation.deformer_sequence'),('goShelfCmd','workbench.shelf'),('cleanAttrButtonCmd','joint.clear_custom'),('scaleJointButtonCmd','joint.scale_positions'),('meshCleanWeightlessBoneCmd','weight.clean_unused')]:bind(callback,tool)
bind('bindSkinPlusButtonCmd','skin.bind_hierarchy skin.bind_source','Original selection-dependent presets are explicit workbench entries.')
bind('swapLoadBoneACmd swapLoadBoneBCmd','weight.swap','Workbench source loaders populate influence_a / influence_b.','mapped-parameter-loader')
bind('lodSourceMeshButtonCmd','weight.lod_add','Workbench source loader sets the source model.','mapped-parameter-loader')
bind('lodTargetMeshButtonCmd','weight.lod_receiver','Workbench receiver loader records the recipient.','mapped-parameter-loader')
for callback,note in [('donatePayPal_buttonCmd','Author donation link retained as provenance; no donation UI requested.'),('deformerWebCmd','Original third-party deformer documentation link retained below.'),('linkinCmd','Author LinkedIn link retained below.'),('updatePageCmd','Original author download link retained below; unified installation is maintained by this project.'),('youtubeCmd','Original tutorial link retained below.'),('bilibiliCmd','Original Chinese tutorial link retained below.'),('languageCmd','Unified UI uses simplified Chinese; original language callback overwrites the legacy UI and re-executes the old script.')]:bind(callback,'',note,'administrative-scope-decision')
rows=[]
for row in entry['resources'][0]['callbacks']:
 callback=row['callback'];assert callback in functions and callback in mapping,callback
 out=dict(row,source_line=functions[callback],**mapping[callback]);out['validation_reports']=[]
 for tool in out['new_tools']:
  assert tool in tools and tools[tool].status=='ready',tool
  for e in read('config/migration-map.json'):
   if e['source_id']==source['source_id'] and e['new_tool_id']==tool:
    for key in ('validation_report','ui_validation_report','additional_validation_reports'):
     values=e.get(key,[]);values=[values] if isinstance(values,str) else values
     for value in values:
      if value not in out['validation_reports']:out['validation_reports'].append(value)
  if tool in {'mesh.vertex_display','weight.clean_unused','weight.inspect'}:
   for value in ['reports/validation/batch015-inspection.json','reports/validation/batch015-inspection-gui.json','reports/validation/ui015-inspection.json']:
    if value not in out['validation_reports']:out['validation_reports'].append(value)
 rows.append(out)
assert len(rows)==61 and sum(r['kind']=='administrative-scope-decision' for r in rows)==7
audit=dict(source_id=source['source_id'],source_path=source['path'],source_sha256=source['sha256'],legacy_executed=False,scope='All 61 XML button callbacks; existing entry reports establish action coverage, not full legacy interaction parity.',callback_count=61,mapped_functional_callbacks=54,administrative_scope_decisions=7,callbacks=rows,
 validated_workflows=[dict(name='automatic selection and scene-open refresh',source_lines=[1056,1084,1267,1365,4406,4409,4422,4427],status='scene-and-gui-validated',reports=['reports/validation/batch015-interaction-gui.json','reports/validation/ui015-interaction.json']),dict(name='influence-list interaction and vertex-selection priority',source_lines=[1150,1167,1392,1455,1855,1902],status='scene-and-gui-validated',reports=['reports/validation/batch015-interaction-gui.json','reports/validation/ui015-interaction.json'])],
 all_control_audit_report='reports/source-audit/skinmagic-ui-control-coverage.json',
 function_audit_report='reports/source-audit/skinmagic-function-coverage.json',
 remaining_workflows=[dict(name='native Script Editor interface',status='pending',reason='The full function audit found the dormant dockScriptEditorCmd helper; a stable Maya2025 entry remains to implement.'),dict(name='spring solver in separate source 429adebfd36c',status='partially-implemented-environment-and-bone-solver',reason='Separate springMagic source is fully read; Five environment workflows, one bone solver and three controller binding workflows are verified; pose and native editor workflows remain pending.'),dict(name='renderer-specific materials',status='pending-compatible-plugin',reason='Native Maya2025 lookdevKit nodes are verified; compatible Arnold and other renderer plugins are unavailable in this installation.')],
 source_implementation_complete=False,author_links=dict(donation='https://www.paypal.me/Yanbin',profile='https://ca.linkedin.com/in/baiyanbin',download='https://animbai.com/category/download/',tutorial='https://animbai.com/2017/10/14/skintools-tutorials/',chinese_tutorial='https://animbai.com/zh/2017/10/14/skintools-tutorials/',deformer='http://www.creativecrash.com/maya/script/deformer-to-blendshape'))
for row in rows:
 for path in row['validation_reports']:assert (ROOT/path).exists(),path
(ROOT/'reports/source-audit/skinmagic-callback-coverage.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(callbacks=61,mapped=54,scope_decisions=7,pending_workflows=len(audit['remaining_workflows']))))
