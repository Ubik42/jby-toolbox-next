import sys, json, re, ast, traceback, hashlib, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.mz_controllers import *
from ubik_maya_tools.features.mz_geometry_data import read_shapes,source_path,SOURCE_SHA256
report={'status':'running','passed':[],'source_executed':False}
def scene():cmds.file(new=True,force=True)
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b,tol=1e-6):assert len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def native(node):
    shape=cmds.listRelatives(node,shapes=True,fullPath=True)[0];s=om.MSelectionList();s.add(shape);return om.MFnNurbsCurve(s.getDagPath(0))
def shape_points(root):
    result={}
    for shape in cmds.listRelatives(root,allDescendents=True,fullPath=True,type='nurbsCurve') or []:
        selection=om.MSelectionList();selection.add(shape);fn=om.MFnNurbsCurve(selection.getDagPath(0))
        result[cmds.ls(shape,uuid=True)[0]]=[tuple(p)[:3] for p in fn.cvPositions(om.MSpace.kWorld)]
    return result
def fails(fn):
    before=ids()
    try:fn()
    except (ValueError,RuntimeError):assert ids()==before
    else:raise AssertionError('Expected error')
def circle(name='control'):return cmds.ls(cmds.circle(name=name,ch=False)[0],long=True)[0]
try:
    path=source_path();raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==SOURCE_SHA256
    # Independent restricted regex extraction of literal numeric arrays; no import/eval of old code.
    original={}
    for number,body in re.findall(r'def mz_ccButton(\d{2})\(self\):(.*?)(?=\ndef |\Z)',raw.decode('utf-8-sig'),re.S):
        entries=[]
        for degree,knots,points in re.findall(r'cmds\.curve\(\s*degree\s*=\s*(\d+)\s*,\\?\s*knot\s*=\s*(\[.*?\])\s*,\\?\s*point\s*=\s*(\[.*?\])\s*\\?\s*\)',body,re.S):
            entries.append((int(degree),ast.literal_eval(knots.replace('\\\n','')),ast.literal_eval(points.replace('\\\n',''))))
        original[int(number)]=entries
    data,_=read_shapes();assert len(data)==len(original)==45 and sum(len(v) for v in data.values())==57
    for n,parts in data.items():
        assert len(parts)==len(original[n])
        for part,(degree,knots,points) in zip(parts,original[n]):assert (part.degree,part.knots,part.points)==(degree,tuple(knots),tuple(tuple(p) for p in points))
    report['passed'].append('all-45-57-curve-data-independent-literal-extraction-degree-points-knots-and-source-hash')
    creations=0;samples=0
    for number,parts in data.items():
        for groups in (0,3):
            scene();before=ids();out=create_mz_controller(number,groups=groups,nodes=[]);assert len(out.controls)==len(parts) and len(out.groups)==groups
            for i,(control,part) in enumerate(zip(out.controls,parts)):
                fn=native(control);assert fn.degree==part.degree and fn.form==om.MFnNurbsCurve.kOpen;equal(fn.knots(),part.knots,1e-8)
                for a,b in zip(fn.cvPositions(),part.points):equal(tuple(a)[:3],b,1e-8)
                assert fn.numCVs==len(part.points)
                if i:assert cmds.listRelatives(control,parent=True,fullPath=True)==[out.controls[0]]
                ref=cmds.curve(degree=part.degree,point=part.points,knot=part.knots);comparison=native(ref)
                lo,hi=fn.knotDomain
                for j in range(33):
                    param=lo+(hi-lo)*j/32;equal(tuple(fn.getPointAtParam(param))[:3],tuple(comparison.getPointAtParam(param))[:3],1e-8)
                    equal(tuple(fn.getPointAtParam(fn.findParamFromLength(fn.length()*j/32)))[:3],tuple(comparison.getPointAtParam(comparison.findParamFromLength(comparison.length()*j/32)))[:3],1e-8);samples+=2
                cmds.undo()
            for group in out.groups:equal(cmds.xform(group,q=True,os=True,pivots=True),(0,0,0,0,0,0))
            cmds.undo();assert ids()==before;cmds.redo();assert all(cmds.objExists(c) for c in out.controls);creations+=1
    report['passed'].append('90-real-creations-all-45-presets-zero-three-groups-57-curves-child-hierarchy-cvs-knots-parameter-length-samples-undo-redo')
    report.update(creations=creations,native_sample_comparisons=samples)
    scene();a=cmds.createNode('transform',name='a');b=cmds.createNode('joint',name='b');cmds.setAttr(b+'.jointOrient',17,25,39);cmds.xform(a,t=(3,4,5),ro=(11,23,37));cmds.xform(b,t=(9,-2,7),ro=(-29,17,8));cmds.lockNode(a,lock=True)
    ref=cmds.createNode('transform');con=cmds.parentConstraint([a,b],ref);cmds.delete(con);matrix=cmds.xform(ref,q=True,ws=True,matrix=True);cmds.delete(ref);cmds.select([a,b]);before=ids();out=create_mz_controller(11,groups=2,size=2.5)
    equal(cmds.xform(out.groups[-1],q=True,ws=True,matrix=True),matrix);assert cmds.ls(sl=True,long=True)==['|a','|b']
    for ctrl,part in zip(out.controls,data[11]):
        for p,q in zip(native(ctrl).cvPositions(),part.points):equal(tuple(p)[:3],tuple(v*2.5 for v in q),1e-8)
    cmds.undo();assert ids()==before
    report['passed'].append('six-part-hand-average-target-pose-locked-transform-joint-orient-size-knot-domain-selection-and-undo')
    scene();out=make_mz_groups(groups=4,nodes=[]);assert len(out.groups)==4 and not out.controls;before=ids();cmds.undo();assert not set(cmds.ls(long=True,uuid=True)).intersection(before-set(ids()));cmds.redo()
    scene();p=cmds.createNode('transform',name='parent');cmds.xform(p,t=(2,3,4),ro=(17,23,31),s=(2,3,4));a=circle();a=cmds.ls(cmds.parent(a,p)[0],long=True)[0];cmds.xform(a,t=(7,-3,2),ro=(29,17,31),s=(1.2,.8,1.5));joint=cmds.createNode('joint',name='joint');cmds.setAttr(joint+'.jointOrient',13,27,41);cmds.xform(joint,t=(5,7,9),ro=(19,23,17));targets=[a,'|joint'];matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in targets];uids=[cmds.ls(n,uuid=True)[0] for n in targets];cmds.select(targets);before=ids();out=make_mz_groups(groups=3)
    assert len(out.groups)==6
    for uid,matrix in zip(uids,matrices):equal(cmds.xform(cmds.ls(uid,long=True)[0],q=True,ws=True,m=True),matrix)
    assert [cmds.ls(n,uuid=True)[0] for n in cmds.ls(sl=True,long=True)]==uids
    cmds.undo();assert ids()==before
    for n,m in zip(targets,matrices):equal(cmds.xform(n,q=True,ws=True,m=True),m)
    report['passed'].append('four-empty-nested-groups-three-offset-layers-per-transform-joint-nonuniform-parent-world-matrix-selection-and-undo')
    for plane,axis in [('YZ',0),('XZ',1),('XY',2)]:
        scene();out=create_mz_controller(36,groups=2,nodes=[]);root=out.groups[-1];cmds.xform(root,t=(2,4,6),ro=(17,29,31),s=(1.5,2,3));cmds.setAttr(root+'.scaleX',lock=True,keyable=False);cmds.setAttr(root+'.visibility',lock=True,keyable=False);points=shape_points(root);before=ids();mirror_mz_controllers(plane,nodes=[root]);assert ids()==before
        result=shape_points(root)
        for uid,values in points.items():
            for p,q in zip(result[uid],values):expected=list(q);expected[axis]*=-1;equal(p,expected)
        assert all(not cmds.getAttr(root+'.'+a,lock=True) and cmds.getAttr(root+'.'+a,keyable=True) for a in TRS) and cmds.getAttr(root+'.visibility',lock=True)
        equal(cmds.getAttr(root+'.translate')[0],(0,0,0));equal(cmds.getAttr(root+'.scale')[0],(1,1,1));cmds.undo();assert cmds.getAttr(root+'.scaleX',lock=True)
        for uid,values in points.items():
            for p,q in zip(shape_points(root)[uid],values):equal(p,q)
    report['passed'].append('three-world-planes-inplace-compound-eyes-mirror-freeze-world-cvs-nine-channel-unlock-visibility-preserved-undo')
    scene();a=circle();cmds.xform(a,t=(2,3,4),ro=(13,27,39),s=(2,3,4));cmds.setAttr(a+'.rotateY',lock=True,keyable=False);cmds.setAttr(a+'.visibility',lock=True,keyable=False);points=shape_points(a);before=ids();freeze_mz_controllers([a]);equal(cmds.getAttr(a+'.translate')[0],(0,0,0));assert not cmds.getAttr(a+'.rotateY',lock=True) and cmds.getAttr(a+'.visibility',lock=True)
    for uid,values in points.items():
        for p,q in zip(shape_points(a)[uid],values):equal(p,q)
    cmds.undo();assert ids()==before and cmds.getAttr(a+'.rotateY',lock=True)
    report['passed'].append('freeze-nonuniform-scaled-curve-world-cvs-unlock-trs-visibility-preservation-undo')
    scene();a=circle('one');b=circle('two');c=circle('last');extra=circle('extra');shape=cmds.listRelatives(extra,shapes=True,fullPath=True)[0];cmds.parent(shape,b,shape=True,relative=True);cmds.delete(extra)
    p=cmds.createNode('transform',name='parent');cmds.xform(p,t=(3,4,5),ro=(17,29,11),s=(2,3,4));c=cmds.ls(cmds.parent(c,p)[0],long=True)[0]
    for i,n in enumerate((a,b,c)):cmds.xform(n,t=(i+1,2*i,-i),ro=(13*i,27*i,17*i));cmds.setAttr(n+'.scaleY',lock=True,keyable=False)
    points={u:v for n in (a,b,c) for u,v in shape_points(n).items()};cmds.select([a,b,c]);before=ids();out=combine_mz_shapes();assert out.controls==[c] and not cmds.objExists(a) and not cmds.objExists(b) and len(cmds.listRelatives(c,shapes=True))==4
    for uid,values in points.items():
        for q,pnt in zip(shape_points(c)[uid],values):equal(q,pnt)
    assert cmds.ls(sl=True,long=True)==[c];cmds.undo();assert ids()==before and cmds.ls(sl=True,long=True)==[a,b,c];cmds.redo();assert len(cmds.listRelatives(c,shapes=True))==4
    report['passed'].append('three-controllers-four-shapes-last-target-freeze-nonuniform-parent-world-outline-ordered-selection-undo-redo')
    scene();a=circle();cmds.xform(a,t=(3,5,7),ro=(17,29,31));cmds.xform(a,ws=True,pivots=(9,8,7));points=shape_points(a);box=cmds.exactWorldBoundingBox(a);expected=[(box[i]+box[i+3])/2 for i in range(3)];center_mz_pivots([a]);equal(cmds.xform(a,q=True,ws=True,rp=True),expected);equal(cmds.xform(a,q=True,ws=True,sp=True),expected)
    for uid,values in points.items():
        for p,q in zip(shape_points(a)[uid],values):equal(p,q)
    cmds.undo();equal(cmds.xform(a,q=True,ws=True,rp=True),(9,8,7));cmds.setAttr(a+'.visibility',lock=True,keyable=False);cmds.setAttr(a+'.translateX',lock=True,keyable=False);unlock_mz_channels([a]);assert not cmds.getAttr(a+'.translateX',lock=True) and cmds.getAttr(a+'.visibility',lock=True);cmds.undo();assert cmds.getAttr(a+'.translateX',lock=True)
    color_mz_controllers(31,[a]);assert cmds.getAttr(a+'.overrideColor')==31 and cmds.getAttr(a+'.overrideEnabled');cmds.undo();assert not cmds.getAttr(a+'.overrideEnabled')
    report['passed'].append('center-world-bounds-pivots-preserve-geometry-nine-channel-unlock-visibility-root-color31-undo')
    scene();a=circle();b=circle('other');cmds.addAttr(a,ln='custom',at='double');fails(lambda:combine_mz_shapes([a,b]));cmds.deleteAttr(a+'.custom');cmds.setAttr(b+'.overrideColor',lock=True);fails(lambda:color_mz_controllers(nodes=[a,b]));assert not cmds.getAttr(a+'.overrideEnabled');cmds.setAttr(b+'.overrideColor',lock=False);driver=cmds.createNode('transform');cmds.connectAttr(driver+'.translateX',b+'.translateX');fails(lambda:unlock_mz_channels([a,b]));fails(lambda:make_mz_groups(nodes=[a,b]));fails(lambda:freeze_mz_controllers([a,b]));fails(lambda:mirror_mz_controllers(nodes=[a,b]));fails(lambda:combine_mz_shapes([a,b]))
    scene();a=circle();cmds.lockNode(a,lock=True);fails(lambda:make_mz_groups(nodes=[a]));fails(lambda:center_mz_pivots([a]));fails(lambda:unlock_mz_channels([a]));cmds.lockNode(a,lock=False);instance=cmds.instance(a)[0];fails(lambda:mirror_mz_controllers(nodes=[a]));fails(lambda:freeze_mz_controllers([a]));fails(lambda:make_mz_groups(nodes=[a]));fails(lambda:combine_mz_shapes([a,instance]))
    report['passed'].append('custom-attributes-connected-trs-multi-target-color-preflight-locked-node-instances-rejected-before-writes')
    scene();temp=ROOT/'local/mz-modified-source.py';temp.write_bytes(raw+b'\n# changed\n');fails(lambda:create_mz_controller(source_file=str(temp),nodes=[]));fails(lambda:create_mz_controller(source_file=str(ROOT/'local/missing-mz.py'),nodes=[]))
    for kwargs in ({'shape':0},{'shape':46},{'shape':True},{'groups':-1},{'groups':1.2},{'size':float('nan')},{'name':'invalid name'}):fails(lambda:create_mz_controller(nodes=[],**kwargs))
    for v in (0,-1,101,True):fails(lambda:make_mz_groups(v,nodes=[]))
    os.environ['UBIK_MAYA_MZ_SOURCE']=str(path);out=create_mz_controller(45,source_file='',nodes=[]);assert out.geometry_source==str(path) and len(out.controls)==5;del os.environ['UBIK_MAYA_MZ_SOURCE'];cmds.undo()
    report['passed'].append('missing-modified-file-invalid-values-before-write-environment-source-path-five-part-paw')
    scene();original_curve=cmds.curve;counter=[0];before=ids()
    def inject(*args,**kwargs):
        counter[0]+=1
        if counter[0]==2:raise RuntimeError('injected second-part failure')
        return original_curve(*args,**kwargs)
    cmds.curve=inject
    try:fails(lambda:create_mz_controller(11,nodes=[]))
    finally:cmds.curve=original_curve
    assert ids()==before
    scene();a=circle('a');b=circle('b');c=circle('c');cmds.select([a,b,c]);before=ids();points={n:shape_points(n) for n in (a,b,c)};original_parent=cmds.parent;counter=[0]
    def inject(*args,**kwargs):
        if kwargs.get('shape'):
            counter[0]+=1
            if counter[0]==2:raise RuntimeError('injected second-parent failure')
        return original_parent(*args,**kwargs)
    cmds.parent=inject
    try:fails(lambda:combine_mz_shapes())
    finally:cmds.parent=original_parent
    assert ids()==before and cmds.ls(sl=True,long=True)==[a,b,c]
    for n,values in points.items():assert shape_points(n)==values
    report['passed'].append('second-curve-and-second-shape-parent-failure-atomic-rollback-geometry-selection-no-deleted-source')
    scene();a=circle();cmds.file(rename=str(ROOT/'local/mz-reference.ma'));cmds.file(save=True,type='mayaAscii');scene();cmds.file(str(ROOT/'local/mz-reference.ma'),reference=True,namespace='external');a='|external:control'
    for fn in (make_mz_groups,mirror_mz_controllers,freeze_mz_controllers,unlock_mz_channels,color_mz_controllers,center_mz_pivots):fails(lambda:fn(nodes=[a]))
    out=create_mz_controller(33,nodes=[a]);assert len(out.controls)==2;cmds.undo()
    from ubik_maya_tools.core.builtins import builtin_registry
    from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
    registry=builtin_registry();assert len(registry.list_tools())>=116
    for spec in registry.list_tools():assert callable(registry.resolve(spec.id)) and all(spec.id in v for v in (FORMS,HELP,SOURCES))
    report['passed'].append('referenced-control-mutations-rejected-pose-read-allowed-all116-entrypoints-and-forms')
    scene();p=cmds.createNode('transform',name='root');q=cmds.createNode('transform',name='leaf',parent=p);cmds.xform(p,t=(2,3,4),ro=(11,23,37),s=(2,3,4));cmds.xform(q,t=(5,7,9),ro=(17,31,29));cmds.namespace(add='character');r=circle('character:leaf');cmds.createNode('transform',name='character:leaf_grp2');targets=['|root','|root|leaf',r];uid=[cmds.ls(n,uuid=True)[0] for n in targets];matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in targets];cmds.select(targets);before=ids();out=make_mz_groups(groups=2)
    assert len(out.groups)==6 and [cmds.ls(n,uuid=True)[0] for n in cmds.ls(sl=True,long=True)]==uid
    for identity,matrix in zip(uid,matrices):
        n=cmds.ls(identity,long=True)[0];equal(cmds.xform(n,q=True,ws=True,m=True),matrix);equal(cmds.getAttr(n+'.translate')[0],(0,0,0));equal(cmds.getAttr(n+'.rotate')[0],(0,0,0));equal(cmds.getAttr(n+'.scale')[0],(1,1,1))
    cmds.undo();assert ids()==before and cmds.ls(sl=True,long=True)==targets
    report['passed'].append('selected-parent-child-depth-order-namespace-existing-name-collision-zero-local-trs-world-matrix-selection-undo')
    scene();a=circle();b=circle('other');cmds.xform(a,t=(3,5,7));cmds.xform(b,t=(2,4,6));cmds.select([a,b]);before=ids();matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in (a,b)];original_parent=cmds.parent;counter=[0]
    def inject(*args,**kwargs):
        counter[0]+=1
        if counter[0]==2:raise RuntimeError('injected second-object grouping failure')
        return original_parent(*args,**kwargs)
    cmds.parent=inject
    try:fails(lambda:make_mz_groups(groups=2))
    finally:cmds.parent=original_parent
    assert ids()==before and cmds.ls(sl=True,long=True)==[a,b]
    for n,matrix in zip((a,b),matrices):equal(cmds.xform(n,q=True,ws=True,m=True),matrix)
    cmds.setAttr(a+'.scaleY',lock=True,keyable=False);points=shape_points(a);original_freeze=cmds.makeIdentity
    def inject(*args,**kwargs):
        original_freeze(a,**kwargs)
        raise RuntimeError('injected freeze failure after first object')
    cmds.makeIdentity=inject
    try:fails(lambda:freeze_mz_controllers([a,b]))
    finally:cmds.makeIdentity=original_freeze
    restored=shape_points(a)
    assert set(restored)==set(points)
    for uid,values in points.items():
        for p,q in zip(restored[uid],values):equal(p,q)
    assert cmds.getAttr(a+'.scaleY',lock=True) and cmds.ls(sl=True,long=True)==[a,b],(cmds.getAttr(a+'.scaleY',lock=True),cmds.ls(sl=True,long=True),[a,b])
    report['passed'].append('second-object-group-parent-and-freeze-after-first-write-rollback-transforms-geometry-channel-locks-selection')
    scene();p=cmds.createNode('transform',name='p');q=cmds.createNode('transform',name='q');a=circle();b=circle('other');a=cmds.ls(cmds.parent(a,p)[0],long=True)[0];b=cmds.ls(cmds.parent(b,q)[0],long=True)[0];a=cmds.rename(a,'same');b=cmds.rename(b,'same');fails(lambda:unlock_mz_channels(['same']));a='|p|same';b='|q|same';cmds.setAttr(b+'.rotatePivotX',lock=True);old=cmds.getAttr(a+'.rotatePivot')[0];fails(lambda:center_mz_pivots([a,b]));equal(cmds.getAttr(a+'.rotatePivot')[0],old)
    report['passed'].append('ambiguous-duplicate-leaf-and-multi-target-locked-pivot-preflight-no-first-object-write')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-mz.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
