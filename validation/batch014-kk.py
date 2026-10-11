import sys, json, traceback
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
def points(node):return [cmds.xform(cv,q=True,ws=True,t=True) for cv in cmds.ls(node+'.cv[*]',flatten=True)]
def shape(node):return cmds.listRelatives(node,shapes=True,fullPath=True)[0]
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def point_equal(a,b):assert len(a)==len(b);[equal(p,q) for p,q in zip(a,b)]
def circle(name='control'):
    n=cmds.circle(name=name,ch=False)[0];cmds.xform(n,t=(2,3,4),ro=(17,29,41),s=(1.2,2.3,.8));return cmds.ls(n,long=True)[0]
def fails(fn):
    before=ids()
    try:fn()
    except (ValueError,RuntimeError):assert ids()==before
    else:raise AssertionError('Expected rejection')
try:
    scene();a=circle();b=circle('second');cmds.setAttr(a+'.translateX',lock=True,keyable=False,channelBox=True);cmds.setAttr(b+'.scaleY',lock=True,keyable=False)
    before=(_states(a),_states(b));r=read_kk_channels([a,b]);assert r.channel_states[a]==before[0] and r.channel_states[b]==before[1] and len(r.changed)==20
    assert (_states(a),_states(b))==before
    report['passed'].append('individual-channel-read-lock-keyable-channelbox-no-write')
    set_kk_channels('tx rz sy v',[a,b]);assert all(cmds.getAttr(n+'.'+p,lock=True) for n in (a,b) for p in ('translateX','rotateZ','scaleY','visibility'));assert cmds.getAttr(a+'.translateY',keyable=True)
    cmds.undo();assert (_states(a),_states(b))==before;cmds.redo();set_kk_channels('',[a,b]);assert all(not cmds.getAttr(n+'.'+p,lock=True) for n in (a,b) for p in CHANNELS)
    report['passed'].append('ten-checkbox-apply-empty-unlock-mixed-original-undo-redo')
    scene();a=circle();root=cmds.group(a,name='color_group');cmds.setAttr(root+'.overrideRGBColors',True);old=cmds.getAttr(root+'.overrideEnabled');color_kk_roots(31,[root]);assert cmds.getAttr(root+'.overrideEnabled') and cmds.getAttr(root+'.overrideColor')==31 and not cmds.getAttr(root+'.overrideRGBColors');cmds.undo();assert cmds.getAttr(root+'.overrideRGBColors') and cmds.getAttr(root+'.overrideEnabled')==old
    report['passed'].append('root-group-color-31-rgb-reset-undo')
    scene();a=circle();b=circle('second');cmds.setAttr(a+'.translateX',lock=True,keyable=False,channelBox=True);cmds.setAttr(b+'.scaleY',lock=True,keyable=False)
    before=(_states(a),_states(b));matrices=[cmds.xform(n,q=True,ws=True,matrix=True) for n in (a,b)];p=[points(shape(n)) for n in (a,b)]
    freeze_kk_controllers([a,b]);assert (_states(a),_states(b))==before
    for n,q in zip((a,b),p):point_equal(points(shape(n)),q);equal(cmds.getAttr(n+'.translate')[0],(0,0,0));equal(cmds.getAttr(n+'.scale')[0],(1,1,1))
    cmds.undo()
    for n,m in zip((a,b),matrices):equal(cmds.xform(n,q=True,ws=True,matrix=True),m)
    assert (_states(a),_states(b))==before
    report['passed'].append('freeze-multiple-controls-world-cvs-individual-lock-state-complete-undo')
    for plane,axis in [('YZ',0),('XZ',1),('XY',2)]:
        for copy in (True,False):
            scene();cmds.namespace(add='rig');parent=cmds.createNode('transform',name='rig:parent');cmds.xform(parent,t=(3,4,5),ro=(11,27,39),s=(2,3,4));a=circle('rig:control');a=cmds.ls(cmds.parent(a,parent,absolute=True)[0],long=True)[0]
            cmds.setAttr(a+'.translateX',lock=True,keyable=False,channelBox=True);cmds.setAttr(a+'.shearXY',lock=True);before=ids();locks=_states(a);matrix=cmds.xform(a,q=True,ws=True,matrix=True);p=points(shape(a));r=mirror_kk_controllers(plane,copy,nodes=[a]);target=r.controls[0]
            expected=[list(q) for q in p]
            for q in expected:q[axis]*=-1
            point_equal(points(shape(target)),expected);assert _states(target)==locks and cmds.getAttr(target+'.shearXY',lock=True)
            assert cmds.listRelatives(target,parent=True,fullPath=True)==[cmds.ls(parent,long=True)[0]]
            if copy:point_equal(points(shape(a)),p)
            cmds.undo();assert ids()==before;point_equal(points(shape(a)),p);equal(cmds.xform(a,q=True,ws=True,matrix=True),matrix);assert _states(a)==locks and cmds.getAttr(a+'.shearXY',lock=True)
    report['passed'].append('six-mirror-modes-world-cvs-parent-nonuniform-scale-shear-namespace-locked-state-source-preserved-undo')
    scene();root=cmds.group(empty=True,name='root');a=circle();a=cmds.parent(a,root)[0];old=points(shape(a));r=mirror_kk_controllers(nodes=[root]);newshape=cmds.listRelatives(r.controls[0],allDescendents=True,type='nurbsCurve',fullPath=True)[0];point_equal(points(newshape),[[-p[0],p[1],p[2]] for p in old]);cmds.undo()
    report['passed'].append('complete-controller-group-and-child-hierarchy-world-reflection')
    for width,height in [(5,3),(0,3),(5,0),(0,0)]:
        scene();before=ids();r=create_kk_slider(width=width,height=height,handle_size=.6);h=r.controls[0];border=r.groups[0];assert cmds.listRelatives(h,parent=True,fullPath=True)==[border]
        assert cmds.transformLimits(h,q=True,tx=True)==[-width,width] and cmds.transformLimits(h,q=True,ty=True)==[-height,height]
        assert cmds.transformLimits(h,q=True,etx=True)==[True,True] and cmds.transformLimits(h,q=True,ety=True)==[True,True]
        assert cmds.getAttr(h+'.translateX',lock=True)==(width==0) and cmds.getAttr(h+'.translateY',lock=True)==(height==0)
        assert all(cmds.getAttr(h+'.'+a,lock=True) for a in CHANNELS if a not in ('translateX','translateY'))
        if width:cmds.move(100,0,0,h,absolute=True);assert abs(cmds.getAttr(h+'.translateX')-width)<1e-5;cmds.undo()
        if height:cmds.move(0,-100,0,h,absolute=True);assert abs(cmds.getAttr(h+'.translateY')+height)<1e-5;cmds.undo()
        assert cmds.getAttr(border+'.overrideColor')==6 and cmds.getAttr(h+'.overrideColor')==17
        cmds.undo();assert ids()==before;cmds.redo();assert cmds.objExists(h)
    report['passed'].append('slider-2d-vertical-horizontal-fixed-real-limit-clamp-lock-colors-parent-undo-redo')
    scene();a=circle();b=circle('target');cmds.xform(b,t=(-3,1,2),ro=(71,13,9),s=(3,1,2));p=points(shape(a));q=points(shape(b));before=ids();auid=cmds.ls(a,uuid=True)[0];suid=cmds.ls(shape(a),uuid=True)[0]
    combine_kk_shapes([a,b]);assert not cmds.ls(auid);moved=cmds.ls(suid,long=True)[0];point_equal(points(moved),p);other=next(n for n in cmds.listRelatives(b,shapes=True,fullPath=True) if n!=moved);point_equal(points(other),q);cmds.undo();assert ids()==before;point_equal(points(shape(a)),p)
    report['passed'].append('combine-source-first-target-second-distinct-transforms-world-cvs-target-preserved-full-undo')
    scene();a=circle();b=circle('other');driver=cmds.createNode('multiplyDivide');cmds.connectAttr(driver+'.outputX',a+'.translateY');fails(lambda:freeze_kk_controllers([a]));fails(lambda:mirror_kk_controllers(nodes=[a]));fails(lambda:set_kk_channels(nodes=[a]));fails(lambda:combine_kk_shapes([a,b]))
    cmds.disconnectAttr(driver+'.outputX',a+'.translateY');cmds.lockNode(a,lock=True);fails(lambda:color_kk_roots(nodes=[a]));cmds.lockNode(a,lock=False);cmds.instance(a);fails(lambda:mirror_kk_controllers(nodes=[a]))
    fails(lambda:create_kk_slider(width=-1));fails(lambda:create_kk_slider(handle_size=float('nan')));fails(lambda:set_kk_channels('invalid',[b]));fails(lambda:color_kk_roots(True,[b]))
    report['passed'].append('input-connections-node-lock-instance-invalid-input-rejection-before-write')
    scene();a=circle();b=circle('other');cmds.addAttr(a,longName='custom',attributeType='double');fails(lambda:combine_kk_shapes([a,b]));cmds.deleteAttr(a+'.custom');child=cmds.group(empty=True,parent=a);fails(lambda:combine_kk_shapes([a,b]));fails(lambda:mirror_kk_controllers(nodes=[a,child]))
    report['passed'].append('source-custom-attribute-child-hierarchy-and-ancestor-selection-rejection')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-kk.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
