"""Complete static Spring Magic declaration and XML callback coverage audit."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
structure=read('reports/source-audit/springmagic-reading.json');path=Path(read('config/project.json')['reference_root'])/structure['path'];raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==structure['sha256'];lines=raw.decode('utf-8-sig').splitlines();mapping={}
def bind(names,tools,kind='mapped-implementation',note=''):
 for name in names.split():assert name not in mapping;mapping[name]=dict(kind=kind,new_tools=tools.split(),note=note)
bind('springSetCmd springBindPose','spring.bind_pose')
bind('springStraightCmd springStraightBonePose','spring.pose_reset',note='Explicit legacy mode preserves original rotation/jointOrient/rotateAxis reset; separate rotation-only and geometric modes retain offsets.')
bind('springApplyCmd springMutipleChain springPrepare SpringMagicMaya aim_by_ratio','spring.bake')
bind('springCopyCmd copyBonePose','pose.copy');bind('springPasteCmd pasteBonePose','pose.paste');bind('bakeAnim','animation.bake')
bind('springTwistChangeCmd springExtendChangeCmd springInertiaChangeCmd springChangeCmd springTensionChangeCmd springSubDivChangeCmd SM_limitTextEditValue','spring.bake','mapped-ui-helper','Typed bounded fields replace string parsing and the empty subdivision callback.')
bind('springAddWindCmd springAddWindObj','spring.wind')
bind('springAddBodyCmd springAddBody createCapsuleGeometry addCapsuleSphereConstraint','spring.capsules')
bind('sm_createColPlaneCmd sm_createColPlane','spring.plane')
bind('springRemoveBodyCmd springClearBodyCmd springRemoveBody','spring.environment_remove')
bind('springBindControllerCmd springBindController','spring.controller_bind');bind('springClearBindCmd springClearBind','spring.controller_clear')
bind('getCapsule getVertexPositions','spring.environment spring.bake')
bind('setWireShading','spring.capsules spring.plane spring.wind')
bind('sigmoid distance lerp_vec dist_to_plane dist_to_line is_same_side_of_plane proj_pt_to_plane pt_in_sphere pt_in_cylinder segment_sphere_isect segment_cylinder_isect pt_in_capsule segment_capsule_isect offsetPosByDirection get_matrix preCheckCollision checkCollision ckeckPointInTri checkPlaneCollision sm_repeatMoveToPlane get_trans get_rot get_node','spring.bake',note='Independent sampled solver, finite capsule and finite plane math replaces source helpers and the commented plane-follow experiment.')
bind('SM_goShelfCmd SM_goShelf','workbench.shelf');bind('SM_dockScriptEditorCmd','workbench.script_editor')
bind('SM_printTextEdit SM_printTextLable SM_runProgressBar SM_setProgressBar SM_resetUI','spring.bake','mapped-ui-helper','Native form/result/status/log lifecycle replaces source global UI controls.')
bind('SM_showSpam SM_linkinCmd springWebCmd SM_languageCmd SM_languageSelectedCmd SM_bilibiliCmd SM_youtubeCmd SM_vimeoCmd SM_donatePayPal_buttonCmd SM_updatePageCmd SM_applyLanguage SM_detectMayaLanguage SM_find_between SM_checkUpdate','', 'administrative-scope-decision','Author links and version retained in provenance. Native Chinese UI and delivery replace remote banners, update scraping, donation controls and legacy UI/script re-execution.')
source_map=[e for e in read('config/migration-map.json') if e['source_id']==structure['source_id']];tools={e['new_tool_id']:e for e in source_map};rows=[]
for e in structure['functions']:
 name=e['name'];start=e['line'];assert name in mapping,name;end=start
 while end<len(lines) and (not lines[end].strip() or lines[end].startswith((' ','\t','#'))):end+=1
 m=dict(mapping[name])
 if name=='springPasteCmd' and start==192:m.update(kind='superseded-in-source',new_tools=[],note='Empty callback is replaced by the later declaration at line207.')
 reports=[]
 for tool in m['new_tools']:
  assert tool in tools,tool
  for key in ('validation_report','ui_validation_report','additional_validation_reports'):
   values=tools[tool].get(key,[]);values=[values] if isinstance(values,str) else values
   for p in values:
    assert read(p)['status']=='passed',p
    if p not in reports:reports.append(p)
 rows.append(dict(name=name,start_line=start,end_line=end,body_sha256=hashlib.sha256('\n'.join(lines[start-1:end]).encode('utf-8')).hexdigest(),**m,validation_reports=reports))
callbacks=[]
for e in structure['resources'][0]['callbacks']:
 row=dict(e,**mapping[e['callback']])
 if e['widget']=='springFloor_lineEdit':row['note']='Source floor field invokes twist validation and has no active solver read. New finite plane object provides an explicit movable collision height.'
 callbacks.append(row)
assert len(rows)==85 and len(callbacks)==27
report=dict(source_id=structure['source_id'],path=structure['path'],sha256=structure['sha256'],legacy_executed=False,fully_read=True,source_lines=1632,declaration_count=85,unique_function_names=len({e['name'] for e in rows}),counts={k:sum(e['kind']==k for e in rows) for k in sorted({e['kind'] for e in rows})},functions=rows,xml_callback_count=27,xml_callbacks=callbacks,source_implementation_complete=True,remaining_workflows=[],author='Yanbin Bai',license_status='no-explicit-open-source-license-in-header',top_level_scope_decisions=[dict(lines=[1,177],replacement='project configuration, source provenance and native host imports'),dict(lines=[326,369,411,483],replacement='unified Chinese PySide6 forms replace language UI copying, loadUI and global controls'),dict(lines=[507,566],replacement='project delivery and source research replace automatic remote update/banner execution'),dict(lines=[1625,1632],replacement='explicit registry entry replaces import-time legacy UI reset')])
(ROOT/'reports/source-audit/springmagic-function-coverage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(declarations=85,callbacks=27,counts=report['counts'])))
