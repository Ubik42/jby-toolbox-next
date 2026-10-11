import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.kk_controllers import *
from ubik_maya_tools.features.kk_controllers import _states
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def ids():return set(cmds.ls(long=True,uuid=True))
def curve(name='control'):return cmds.ls(cmds.circle(name=name,ch=False)[0],long=True)[0]
def pts(node):return [cmds.xform(cv,q=True,ws=True,t=True) for cv in cmds.ls(node+'.cv[*]',flatten=True)]
def shape(node):return cmds.listRelatives(node,shapes=True,fullPath=True)[0]
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def failure(fn):
    before=ids()
    try:fn()
    except (ValueError,RuntimeError):assert ids()==before
    else:raise AssertionError('Expected error')
try:
    scene();a=curve();cmds.xform(a,t=(2,3,4),ro=(17,29,31));cmds.xform(a,pivots=(.7,1.3,-.5));cmds.setAttr(a+'.offsetParentMatrix',*([1,0,0,0,0,1,0,0,0,0,1,0,3,2,1,1]),type='matrix');p=pts(shape(a));r=mirror_kk_controllers(nodes=[a]);q=pts(shape(r.controls[0]));[equal(x,[-y[0],y[1],y[2]]) for x,y in zip(q,p)];cmds.undo();[equal(x,y) for x,y in zip(pts(shape(a)),p)]
    report['passed'].append('nonzero-pivots-static-offset-parent-matrix-full-world-cvs-and-undo')
    scene();p=cmds.group(empty=True,name='parent');a=curve();a=cmds.ls(cmds.parent(a,p)[0],long=True)[0];cmds.xform(p,t=(2,3,4),ro=(11,17,29),s=(2,3,4));pnts=pts(shape(a));freeze_kk_controllers([p]);[equal(x,y) for x,y in zip(pts(shape(a)),pnts)];cmds.undo();[equal(x,y) for x,y in zip(pts(shape(a)),pnts)]
    report['passed'].append('freeze-root-group-nonuniform-scale-child-world-geometry-undo')
    scene();a=curve();cmds.setAttr(a+'.translateX',2);cmds.setAttr(a+'.scaleY',lock=True,keyable=False);b=curve('other');cmds.setAttr(b+'.rotateX',21);before=ids();states=[_states(n) for n in (a,b)];matrices=[cmds.xform(n,q=True,m=True,ws=True) for n in (a,b)];selection=[a,b];cmds.select(selection)
    original=cmds.makeIdentity;counter=[0]
    def inject(*args,**kwargs):
        counter[0]+=1
        if counter[0]==2:raise RuntimeError('injected second freeze failure')
        return original(*args,**kwargs)
    cmds.makeIdentity=inject
    try:failure(lambda:freeze_kk_controllers([a,b]))
    finally:cmds.makeIdentity=original
    assert [_states(n) for n in (a,b)]==states and cmds.ls(sl=True,long=True)==selection
    for n,m in zip((a,b),matrices):equal(cmds.xform(n,q=True,m=True,ws=True),m)
    assert ids()==before
    report['passed'].append('second-freeze-write-failure-rolls-back-first-geometry-transform-locks-selection')
    original=cmds.duplicate;counter=[0]
    def inject(*args,**kwargs):
        counter[0]+=1
        if counter[0]==2:raise RuntimeError('injected second mirror failure')
        return original(*args,**kwargs)
    cmds.duplicate=inject
    try:failure(lambda:mirror_kk_controllers(nodes=[a,b]))
    finally:cmds.duplicate=original
    assert ids()==before and [_states(n) for n in (a,b)]==states
    report['passed'].append('second-mirror-write-failure-removes-first-duplicate-source-and-selection-preserved')
    scene();a=curve();cmds.file(rename=str(ROOT/'local/kk-reference.ma'));cmds.file(save=True,type='mayaAscii');scene();cmds.file(str(ROOT/'local/kk-reference.ma'),reference=True,namespace='external');a='|external:control';assert a in read_kk_channels([a]).channel_states
    failure(lambda:freeze_kk_controllers([a]));failure(lambda:mirror_kk_controllers(nodes=[a]));failure(lambda:color_kk_roots(nodes=[a]));failure(lambda:set_kk_channels(nodes=[a]))
    report['passed'].append('referenced-control-read-supported-four-mutations-rejected-without-writes')
    scene();a=curve();cmds.lockNode(a,lock=True);assert a in read_kk_channels([a]).channel_states;cmds.lockNode(a,lock=False);b=curve('other');cmds.setAttr(b+'.overrideColor',lock=True);old=cmds.getAttr(a+'.overrideEnabled');failure(lambda:color_kk_roots(nodes=[a,b]));assert cmds.getAttr(a+'.overrideEnabled')==old
    p=cmds.group(empty=True);q=cmds.group(empty=True);a=cmds.parent(a,p)[0];b=cmds.parent(b,q)[0];cmds.rename(a,'same');cmds.rename(b,'same');failure(lambda:read_kk_channels(['same']))
    report['passed'].append('locked-node-read-multi-object-color-preflight-and-ambiguous-leaf-name')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-kk-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
