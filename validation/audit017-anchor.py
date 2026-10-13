import ast,json,hashlib,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
config=json.loads((ROOT/'config/project.json').read_text(encoding='utf-8'));reference=Path(config['reference_root']);base=reference/'MST5_2022_07_29_11_03_06/resource/tools/MSTools/MST_DATA/scripts/rjAnchorTransform'
cat=json.loads((ROOT/'reports/source-audit/tool-catalog.json').read_text(encoding='utf-8'));source=next(e for e in cat if e['id']=='fb49bea0a26f')
roles={
 'anchorSelection':'anchor_transforms selection, explicit skip option and whole-operation undo',
 'anchorTransform':'anchor_transforms sampled desired matrices and native key writes',
 'UndoChunkContext.__enter__':'host.scene.atomic_undo_group',
 'UndoChunkContext.__exit__':'host.scene.atomic_undo_group',
 'mayaWindow':'host.qt and unified ToolWindow',
 'getMayaTimeline':'anchor_range selected timeline mode',
 'findIcon':'unified workbench styling; original standalone icon is not required',
 'displayConfirmDialog':'explicit skip_uneditable form option and skipped-channel result',
 'getInvalidAttributes':'_channel_reason with exact compound connection handling',
 'getMatrix':'_matrix with explicit frame zero and full instance path',
 'decomposeMatrix':'core.anchor_matrices.solve_channels and compose_channels',
 'getInTangent':'_boundary_tangent incoming boundary data',
 'getOutTangent':'_boundary_tangent nearest outgoing boundary data',
 'applyEulerFilter':'closest Euler solution over written samples; outside rotation keys retained',
 'divider':'unified workbench form layout',
 'TimeInput.__init__':'start/end numeric form widgets',
 'TimeInput.value':'ToolWindow.parameters',
 'DriverInput.__init__':'driver source form and selection loader',
 'DriverInput.transform':'resolve_nodes driver validation',
 'DriverInput.setTransform':'ToolWindow source loader button',
 'AnchorTransformWidget.__init__':'animation.anchor_transform unified form',
 'AnchorTransformWidget.setManualInputField':'ToolWindow.update_anchor_fields',
 'AnchorTransformWidget.getFrameRangeFromTimeControl':'anchor_range selected range excluding right boundary',
 'AnchorTransformWidget.getFrameRangeFromUI':'anchor_range manual inclusive range',
 'AnchorTransformWidget.getFrameRange':'anchor_range dispatch',
 'AnchorTransformWidget.doAnchor':'registered animation.anchor_transform invocation',
 'show':'unified workbench entry'
}
files=[];seen=[]
for name in ('__init__.py','utils.py','ui.py'):
 path=base/name;data=path.read_bytes();text=data.decode('utf-8-sig');tree=ast.parse(text);declarations=[]
 for top in tree.body:
  nodes=[(top.name+'.'+n.name,n) for n in top.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))] if isinstance(top,ast.ClassDef) else [(top.name,top)] if isinstance(top,ast.FunctionDef) else []
  for key,node in nodes:
   assert key in roles,key;seen.append(key);declarations.append(dict(name=key,start_line=node.lineno,end_line=node.end_lineno,disposition=roles[key],new_tool='animation.anchor_transform'))
 files.append(dict(path=str(path.relative_to(reference)).replace('\\','/'),sha256=hashlib.sha256(data).hexdigest(),lines=len(text.splitlines()),full_text_read=True,declarations=declarations))
assert set(roles)==set(seen),(set(roles)-set(seen),set(seen)-set(roles))
entry=reference/source['path'];assert hashlib.sha256(entry.read_bytes()).hexdigest()==source['sha256']
upstream=Path('D:/3D/_tools/_reference/_maya/maya-anchor-transform-upstream')
report=dict(source_id=source['id'],entry_path=source['path'],entry_sha256=source['sha256'],entry_lines=len(entry.read_text(encoding='utf-8-sig').splitlines()),entry_read=True,logic_read_full=True,implementation_lines=sum(f['lines'] for f in files),declaration_count=len(seen),files=files,author='Robert Joosten',package_version='0.1.0',license='GPL-3.0 license file supplied in original package',license_sha256=hashlib.sha256((base/'LICENSE').read_bytes()).hexdigest(),legacy_executed=False,source_implementation_complete=True,remaining_workflows=[],upstream=dict(url='https://github.com/robertjoosten/maya-anchor-transform',local_path=str(upstream),commit='c0ca52f7638dfb942331cbc15b980f6c50c5a7e3',commit_date='2020-03-20',version='0.1.1',static_read_files=['scripts/anchorTransform/__init__.py','scripts/anchorTransform/commands.py','scripts/anchorTransform/utils.py'],qt='PySide/PySide2',python2_identifiers=['unicode','long'],runtime_validated=False),differences=['Full Maya pivot, rotate-axis, joint-orient, inverse-scale, offsetParentMatrix and shear compensation.','Correct object-relative matrix order is the default; original left-multiplied driver order remains an explicit option.','Frame zero is explicit; timeline right edge is excluded while manual end is included.','All input samples are collected before writes; selected ancestor changes are included when solving child channels.','Whole-operation rollback replaces per-object chunks; explicit skip option replaces modal confirmation.','Euler continuity applies only to new samples; original outside keys are retained.','Nearest end tangent and fixed tangent parameters are preserved; stale interior subframe keys are replaced.'],scene_report='reports/validation/batch017-anchor.json',ui_report='reports/validation/ui017-anchor.json')
(ROOT/'reports/source-audit/anchor-transform-reading.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');shutil.copyfile(base/'LICENSE',ROOT/'docs/licenses/rjAnchorTransform-GPL-3.0.txt')
print(json.dumps(dict(implementation_lines=report['implementation_lines'],entry_lines=report['entry_lines'],declarations=len(seen))))
