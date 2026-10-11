"""Static declaration audit; the original Python 2 file is never executed."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
structure=read('reports/source-audit/skinmagic-structure.json')
path=Path(read('config/project.json')['reference_root'])/structure['path']
raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==structure['sha256']
lines=raw.decode('utf-8-sig').splitlines();assert len(lines)==4438
declarations=[(i+1,re.match(r'^def\s+(\w+)\(',line).group(1)) for i,line in enumerate(lines) if re.match(r'^def\s+(\w+)\(',line)]
assert [(e['line'],e['name']) for e in structure['functions']]==declarations
controls=read('reports/source-audit/skinmagic-ui-control-coverage.json')
mapping={}
for row in controls['callbacks']:
 mapping[row['callback']]=dict(kind=row['kind'],new_tools=row['new_tools'],note=row['note'])
def bind(names,tools,note='',kind='mapped-implementation'):
 for name in names.split():
  assert name not in mapping,name
  mapping[name]=dict(kind=kind,new_tools=tools.split(),note=note)
bind('renameBuildString replaceString addString templateString renameSetOrderLetter renameMake','name.rename','Full preview/apply workflow covers replacement, insertion and numbered/letter templates.')
bind('renameResetUI','name.rename','Form initialization resets native preview controls.','mapped-ui-helper')
bind('printTextEdit printTextLable runProgressBar setProgressBar printPerformanceTime','weight.inspect','Workbench status/result/log feedback replaces legacy label/progress/timing helpers.','mapped-ui-helper')
bind('resetUI closeUI changeVertPriority updateWeightUI updateBoneListUI updateValueListUI boneListSelected resetWeightUI selectionChanged','weight.inspect name.rename','Window-owned events, scene reset, influence rows and leased vertex priority.','mapped-ui-helper')
bind('getRelativedJoint getSelectedVertexInfo','weight.inspect','Canonical mesh components and API influence/weight reads replace PyMEL lookup helpers.')
bind('reSkinPickBone reSkin','weight.hold_rebind weight.rebind')
bind('vertexSize setVertexSize','mesh.vertex_display')
bind('updateVertexColor paintVertexOn paintVertexOff paintWeightedVertex','weight.color_create weight.color_update weight.color_clear')
bind('shrinkSelection growSelection elementSelection ringSelection waveSelection','weight.select_vertices')
bind('setWeightFromBotton setWeightFromValue setVertexWeight plusWeight minusWeight','weight.set weight.normalize')
bind('checkInfluence','weight.check_count')
bind('copyWeight','weight.copy_vertex');bind('pasteWeight','weight.paste_vertex')
bind('normalizeWeight','weight.normalize');bind('weightToolOff','weight.inspect','Live toggle disables automatic reading while retaining manual refresh.','mapped-ui-helper')
bind('addBone addBoneGetSelectBone addBoneUpdateJointList addBoneUI removeBone','weight.inspect','Display list changes do not add/remove actual skinCluster influences; native registered/positive/name filters replace the popup.','mapped-display-controls')
bind('pruneWeight','weight.prune')
bind('mirrorXSelected mirrorYSelected mirrorZSelected mirrorWeight','weight.mirror')
bind('transferWeight','skin.copy');bind('exchangeSkinWeight swapWeight swapLoadBoneA swapLoadBoneB','weight.swap')
bind('exportVtxWeight prepareExprotVertexData importVtxWeight applyVertexData','weight.export weight.import weight.file_info weight.convert_file')
bind('relaxWeight_2','weight.smooth','The actual relax button calls this native smooth-paint implementation.')
bind('relaxWeight','weight.smooth','Older unused averaging implementation is replaced by the actual relaxWeight_2 button workflow.','superseded-in-source')
bind('lodGetMesh lodAdd makeBoneDict getWeightReceiver lodUpdateBoneListUI lodGetSelectBones lodUpdateReceiver lodVerifyReceiveBoneList lodBoneListSelected','weight.lod_add weight.lod_receiver weight.lod_inspect')
bind('lodRemove','weight.lod_remove');bind('lodClear lodReset lodResetButtonCmd','weight.lod_clear','The unified clear action also clears the source, replacing both legacy clear/reset variants.')
bind('lodSave','weight.lod_save');bind('toJoint lodLoad','weight.lod_load','Safe static legacy BoneList parsing and JSON identity/name resolution replace pickle.load.')
bind('lodMake updateSkinClusterCache findChildrenBone mergeSkinWeight','weight.lod_apply weight.clean_unused')
bind('goreGetBaseMesh goreGetBaseMeshButtonCmd goreAdd goreAddButtonCmd goreRemove goreRemoveButtonCmd goreClear goreClearButtonCmd goreMake goreMakeButtonCmd forceDeleteHistory','skin.seam_source skin.seam_add skin.seam_remove skin.seam_clear skin.seam_make','Dormant Gore UI variables remain commented in source; actual skin-transfer functions are independently implemented with persistent records and explicit optional cleanup.')
bind('goShelf','workbench.shelf');bind('scaleJoint','joint.scale_positions');bind('cleanAttr','joint.clear_custom')
bind('removeUnknowNode','scene.remove_unknown');bind('meshCleanUp','mesh.prepare');bind('bindSkinPlus','skin.bind_hierarchy skin.bind_source')
bind('deformerOK','animation.deformer_sequence');bind('meshCleanWeightlessBone','weight.clean_unused');bind('selectWeightBone','weight.select_influences')
bind('copyVertexWeight m_getClosestVtx copyClosestVtx','weight.hold_sources weight.nearest')
bind('bakeAnim','animation.bake');bind('copyBonePose springCopyCmd','pose.copy');bind('pasteBonePose springPasteCmd','pose.paste','Later springPasteCmd declaration replaces earlier pass stub; pose functions already have real scene validation.')
bind('limitTextEditValue','weight.set','Native typed/ranged fields replace string-to-number clamping.','mapped-ui-helper')
bind('showSpam find_between checkUpdate applyLanguage detectMayaLanguage vimeoCmd springWebCmd','', 'Author links and versions remain provenance; native Chinese UI and project delivery replace old UI-file copying, network banner and script re-execution. vimeoCmd is an unused pass stub.','administrative-scope-decision')
bind('springSetCmd','spring.bind_pose');bind('springStraightCmd','spring.pose_reset');bind('springApplyCmd','spring.bake')
bind('springTwistChangeCmd springChangeCmd springTensionChangeCmd springSubDivChangeCmd','spring.bake','Typed/ranged native fields replace source parsing and empty subdivision callback.','mapped-ui-helper')
bind('springAddWindCmd','spring.wind');bind('springAddBodyCmd','spring.capsules');bind('springRemoveBodyCmd springClearBodyCmd','spring.environment_remove');bind('springBindControllerCmd','spring.controller_bind');bind('springClearBindCmd','spring.controller_clear')
bind('loopSelectionCmd','','The wrapper calls loopSelection, which is neither defined nor imported in this file; XML has no matching control. The five working native selection modes are mapped separately.','source-incomplete-unused-entry')
bind('dockScriptEditorCmd','workbench.script_editor','Native editor widgets are retained across workspace docking and floating; source window deletion is removed.')
source_map=[e for e in read('config/migration-map.json') if e['source_id']==structure['source_id']]
tool_reports={}
for e in source_map:
 reports=[]
 for key in ('validation_report','ui_validation_report','additional_validation_reports'):
  values=e.get(key,[]);values=[values] if isinstance(values,str) else values
  for value in values:
   if value not in reports:reports.append(value)
 tool_reports[e['new_tool_id']]=reports
rows=[]
for line,name in declarations:
 assert name in mapping,name
 end=line
 while end<len(lines) and (not lines[end].strip() or lines[end].startswith((' ','\t','#'))):end+=1
 segment='\n'.join(lines[line-1:end]);m=dict(mapping[name])
 if name=='springPasteCmd' and line==485:m.update(kind='superseded-in-source',new_tools=[],note='This pass stub is replaced by the later declaration at line 500.')
 reports=list(dict.fromkeys(p for tool in m['new_tools'] for p in tool_reports[tool]))
 for p in reports:
  assert read(p)['status']=='passed',p
 rows.append(dict(name=name,start_line=line,end_line=end,body_sha256=hashlib.sha256(segment.encode('utf-8')).hexdigest(),**m,validation_reports=reports))
assert len(rows)==214
counts={kind:sum(row['kind']==kind for row in rows) for kind in sorted({r['kind'] for r in rows})}
audit=dict(source_id=structure['source_id'],source_path=structure['path'],source_sha256=structure['sha256'],source_lines=4438,legacy_executed=False,declaration_count=214,unique_function_names=len({r['name'] for r in rows}),declaration_counts_by_kind=counts,functions=rows,xml_callback_audit='reports/source-audit/skinmagic-ui-control-coverage.json',
 top_level_operations=[dict(lines=[1,251],behavior='imports, constants, source paths and startup configuration',replacement='project config, registry and native host adapter'),dict(lines=[904,1054],behavior='native loadUI and globally owned control initialization',replacement='ui/window.py and typed forms'),dict(lines=[1140,1140],behavior='automatic remote update/banner read',replacement='administrative scope decision; author references retained'),dict(lines=[4420,4438],behavior='global UI/selection/scene script jobs and startup priority',replacement='window-owned API callbacks and priority leases')],
 remaining=['renderer-specific validation with compatible plugins'],source_implementation_complete=False)
(ROOT/'reports/source-audit/skinmagic-function-coverage.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(declarations=214,counts=counts)))
