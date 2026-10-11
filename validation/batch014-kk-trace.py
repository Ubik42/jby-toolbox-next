import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.kk_controllers import create_kk_controller as _create
def create_kk_controller(*args,**kwargs):
    kwargs['geometry']='procedural'
    return _create(*args,**kwargs)
from ubik_maya_tools.features.kk_shapes import preset,ENDPOINT_CLOSED
report={'status':'running','passed':[],'legacy_cv_order':'pending'}
def scene():cmds.file(new=True,force=True)
def ids():return set(cmds.ls(long=True,uuid=True))
def nearest(point,vertices):
    best=float('inf')
    for a,b in zip(vertices,vertices[1:]):
        d=[y-x for x,y in zip(a,b)];denom=sum(v*v for v in d);t=max(0.,min(1.,sum((p-x)*v for p,x,v in zip(point,a,d))/denom)) if denom else 0.
        best=min(best,math.dist(point,[x+t*v for x,v in zip(a,d)]))
    return best
try:
    for number in range(1,29):
        scene();before=ids();r=create_kk_controller(number,nodes=[]);control=r.controls[0];shapes=cmds.listRelatives(control,shapes=True,fullPath=True);assert len(shapes)==1
        selection=om.MSelectionList();selection.add(shapes[0]);fn=om.MFnNurbsCurve(selection.getDagPath(0));points=[tuple(p)[:3] for p in fn.cvPositions(om.MSpace.kObject)]
        assert (math.dist(points[0],points[-1])<1e-5)==(number in ENDPOINT_CLOSED)
        values=list(fn.knots());assert all(b>a for a,b in zip(values,values[1:]))
        if number<17:assert all(abs(b-a-1)<1e-6 for a,b in zip(values,values[1:]))
        else:
            for a,b,p,q in zip(values,values[1:],points,points[1:]):assert abs(b-a-math.dist(p,q))<1e-5
        for part in preset(number):
            for a,b in zip(part,part[1:]):
                for t in (0.,.25,.5,.75,1.):assert nearest([x+(y-x)*t for x,y in zip(a,b)],points)<1e-4
        length=fn.length();assert math.isfinite(length) and length>0
        for i in range(21):
            p=fn.getPointAtParam(fn.findParamFromLength(length*i/20),om.MSpace.kObject);assert all(math.isfinite(v) for v in tuple(p))
        cmds.undo();assert ids()==before;cmds.redo();assert cmds.objExists(control)
    report['passed'].append('all-28-native-single-curves-endpoint-state-uniform-and-distance-knots-every-procedural-edge-covered-full-length-sampling-undo-redo')
    for number in (1,6,8,10,14,15,16,19,25,28):
        scene();r=create_kk_controller(number,path_mode='multiple_shapes',nodes=[]);assert len(cmds.listRelatives(r.controls[0],shapes=True))==len(preset(number))
    report['passed'].append('explicit-multiple-shape-option-preserves-independent-parts')
    scene();r=create_kk_controller(28,nodes=[]);shape=cmds.listRelatives(r.controls[0],shapes=True,fullPath=True)[0];path=cmds.createNode('motionPath');cmds.setAttr(path+'.fractionMode',True);cmds.connectAttr(shape+'.worldSpace[0]',path+'.geometryPath');positions=[]
    for i in range(11):cmds.setAttr(path+'.uValue',i/10);positions.append(cmds.getAttr(path+'.allCoordinates')[0])
    assert all(math.isfinite(v) for p in positions for v in p) and max(p[1] for p in positions)>5.9 and min(p[1] for p in positions)<.1
    report['passed'].append('native-motionpath-first-shape-covers-bottom-top-and-connectors')
    scene();original=cmds.curve
    def inject(*args,**kwargs):raise RuntimeError('injected single curve failure')
    before=ids();cmds.curve=inject
    try:
        try:create_kk_controller(15,nodes=[])
        except RuntimeError:pass
        else:raise AssertionError('Expected failure')
    finally:cmds.curve=original
    assert ids()==before
    report['passed'].append('single-trace-curve-write-failure-restores-all-created-root-nodes')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-kk-trace.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
