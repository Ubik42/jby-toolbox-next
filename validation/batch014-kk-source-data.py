import sys,json,re,traceback,math,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.kk_controllers import create_kk_controller
from ubik_maya_tools.features.kk_geometry_data import source_path,read_shapes,SOURCE_SHA256
report={'status':'running','passed':[],'source_executed':False}
def scene():cmds.file(new=True,force=True)
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b,tolerance=1e-8):assert len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<tolerance,(a,b)
def native(control):
    shapes=cmds.listRelatives(control,shapes=True,fullPath=True);assert len(shapes)==1
    selection=om.MSelectionList();selection.add(shapes[0]);return om.MFnNurbsCurve(selection.getDagPath(0))
def fails(fn):
    before=ids()
    try:fn()
    except (ValueError,RuntimeError):assert ids()==before
    else:raise AssertionError('Expected error')
try:
    path=source_path();raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==SOURCE_SHA256
    text=raw.decode('gb18030');f=r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)'
    # Independent point/parameter extraction for validation only, never MEL execution.
    original={int(n):([tuple(map(float,p)) for p in re.findall(r'-p\s*'+f+r'\s+'+f+r'\s+'+f,s)],[float(v) for v in re.findall(r'-k\s*'+f,s)]) for n,s in re.findall(r'global proc shp(\d+)\s*\(\).*?curve (.*?);',text,re.S)}
    parsed,returned=read_shapes();assert len(parsed)==len(original)==28 and returned==str(path)
    for number,(points,values) in original.items():assert parsed[number].points==tuple(points) and parsed[number].knots==tuple(values)
    report['passed'].append('verified-source-hash-all-28-data-tables-independent-static-extraction-exact-match')
    for number,(points,values) in original.items():
        for grouped in (True,False):
            scene();before=ids();r=create_kk_controller(number,upper_group=grouped,nodes=[]);fn=native(r.controls[0]);actual=[tuple(p)[:3] for p in fn.cvPositions(om.MSpace.kObject)]
            assert len(actual)==len(points)
            for a,b in zip(actual,points):equal(a,b)
            equal(list(fn.knots()),values);assert fn.degree==1 and r.geometry_source==str(path)
            # Build only a numeric comparison curve; no legacy command evaluation.
            comparison=cmds.curve(degree=1,point=points,knot=values);ref=native(comparison);reference_samples=[]
            for i in range(33):
                parameter=values[0]+(values[-1]-values[0])*i/32
                equal(tuple(fn.getPointAtParam(parameter))[:3],tuple(ref.getPointAtParam(parameter))[:3])
                length=fn.length()*i/32;equal(tuple(fn.getPointAtParam(fn.findParamFromLength(length)))[:3],tuple(ref.getPointAtParam(ref.findParamFromLength(length)))[:3])
            cmds.undo();cmds.undo();assert ids()==before;cmds.redo();assert cmds.objExists(r.controls[0])
    report['passed'].append('all-28-two-group-modes-exact-cv-order-knots-native-parameter-and-length-samples-undo-redo')
    scene();r=create_kk_controller(10,size=2.5,nodes=[]);fn=native(r.controls[0]);p,k=original[10];equal(list(fn.knots()),k)
    for a,b in zip(fn.cvPositions(),p):equal(tuple(a)[:3],[v*2.5 for v in b])
    report['passed'].append('original-knot-domain-preserved-under-geometry-size-multiplier')
    scene();temp=ROOT/'local/kk-modified-data.mel';temp.write_bytes(raw+b'\n// modified\n');missing=ROOT/'local/missing-kk-data.mel';fails(lambda:create_kk_controller(source_file=str(temp),nodes=[]));fails(lambda:create_kk_controller(source_file=str(missing),nodes=[]));fails(lambda:create_kk_controller(geometry='invalid',nodes=[]))
    report['passed'].append('modified-source-missing-file-invalid-mode-rejected-before-scene-write')
    scene();r=create_kk_controller(15,source_file=str(path),nodes=[]);assert r.geometry_source==str(path);cmds.undo();r=create_kk_controller(15,geometry='procedural',source_file=str(missing),nodes=[]);assert r.geometry_source=='independent-procedural'
    report['passed'].append('explicit-source-file-and-independent-mode-without-original-data')
    report['status']='passed';report['source_sha256']=SOURCE_SHA256
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-kk-source-data.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
