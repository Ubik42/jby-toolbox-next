"""Native mechanical stretch and spline deformation checks."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.segment_ik import create_segment_ik
from ubik_maya_tools.features.spline_ik import create_spline_ik,create_simple_spline_ik
report={'status':'running','passed':[],'cases':[]}
def new_chain(count=4,parent=None,name='spine_l_'):
    cmds.select(clear=True)
    chain=[cmds.joint(name=name+str(i),position=(i*3,0,0)) for i in range(count)]
    cmds.joint(chain[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    ids=[cmds.ls(j,uuid=True)[0] for j in chain]
    if parent:cmds.parent(chain[0],parent,absolute=True)
    return [cmds.ls(uid,long=True)[0] for uid in ids]
def curve_length(curve):
    selection=om.MSelectionList();selection.add(curve);path=selection.getDagPath(0);path.extendToShape()
    return om.MFnNurbsCurve(path).length(1e-7)
def near(a,b,limit=1e-4): assert max(abs(x-y) for x,y in zip(a,b))<limit,(a,b)
try:
    for flexible in ['1','2','1 3','1 2 3']:
        cmds.file(new=True,force=True);joints=new_chain();before=set(cmds.ls(uuid=True))
        result=create_segment_ik(segments=3,stretch_segments=flexible,nodes=[joints[0]],create_fk=False)
        control=result.ik_controls[0];cmds.setAttr(control+'.translateX',3)
        chosen=[int(x)-1 for x in flexible.split()];expected=(12-(3-len(chosen))*3)/(len(chosen)*3)
        scales=[cmds.getAttr(j+'.scaleX') for j in joints[:-1]];near(scales,[expected if i in chosen else 1 for i in range(3)])
        near(cmds.xform(joints[-1],q=True,ws=True,t=True),[12,0,0])
        cmds.undo();cmds.undo();assert set(cmds.ls(uuid=True))==before
        report['cases'].append({'flexible':flexible,'scales':scales,'expected_flexible_scale':expected})
    report['passed'].append('selected-mechanical-segments-stretch-fixed-segments-and-full-undo')
    for simple,count,fk in [(True,2,False),(True,3,False),(True,4,False),(True,5,False),(False,2,True),(False,6,True),(False,50,False)]:
        cmds.file(new=True,force=True);joints=new_chain();before=set(cmds.ls(uuid=True));points=[cmds.xform(j,q=True,ws=True,t=True) for j in joints]
        result=create_simple_spline_ik(control_count=count,nodes=[joints[0]]) if simple else create_spline_ik(control_count=count,create_fk=fk,nodes=[joints[0]])
        assert len(result.controls[0])==count;assert len(result.clusters[0])==count
        assert not cmds.cycleCheck(all=True,list=True),(simple,count,cmds.cycleCheck(all=True,list=True))
        for joint,point in zip(joints,points):near(cmds.xform(joint,q=True,ws=True,t=True),point)
        end=result.controls[0][-1];cmds.setAttr(end+'.strech',5);cmds.setAttr(end+'.translateX',3)
        scales=[cmds.getAttr(j+'.scaleX') for j in joints];near(scales,[4/3]*4)
        # Native solver endpoints follow the deformed spline when all segments stretch.
        tip=cmds.xform(joints[-1],q=True,ws=True,t=True);near(tip,[12,0,0])
        cmds.setAttr(end+'.strech',1.1);near([cmds.getAttr(j+'.scaleX') for j in joints],[1.1]*4)
        cmds.setAttr(end+'.translateX',-3);compressed_ratio=curve_length(result.curves[0])/9;near([cmds.getAttr(j+'.scaleX') for j in joints],[max(1,min(1.1,compressed_ratio))]*4)
        cmds.setAttr(end+'.shortlength',.5);compressed_ratio=curve_length(result.curves[0])/9;near([cmds.getAttr(j+'.scaleX') for j in joints],[max(.5,min(1.1,compressed_ratio))]*4)
        for _ in range(5):cmds.undo()
        cmds.undo();assert set(cmds.ls(uuid=True))==before
        cmds.redo();assert len(cmds.ls(type='ikHandle'))==1
        report['cases'].append({'simple':simple,'controls':count,'fk':fk,'stretch_scales':scales,'tip':tip})
    report['passed'].append('spline-count-range-both-layouts-FK-options-clamps-native-endpoint-and-undo-redo')
    cmds.file(new=True,force=True);joints=new_chain();result=create_simple_spline_ik(control_count=3,nodes=[joints[0]])
    original=cmds.xform(joints[1],q=True,ws=True,matrix=True);control=result.controls[0][1]
    cmds.setAttr(control+'.translateY',2);assert abs(cmds.xform(joints[1],q=True,ws=True,t=True)[1])>.1
    cmds.undo();near(cmds.xform(joints[1],q=True,ws=True,matrix=True),original)
    cmds.setAttr(result.controls[0][0]+'.rotateX',20);cmds.setAttr(control+'.rotateX',15);cmds.setAttr(result.controls[0][-1]+'.rotateX',25)
    cmds.setAttr(result.controls[0][-1]+'.twistMulti',2)
    assert abs(cmds.getAttr(result.handles[0]+'.roll')-20)<1e-8;assert abs(cmds.getAttr(result.handles[0]+'.twist')-80)<1e-8
    report['passed'].append('hierarchical-spline-bending-and-summed-axial-twist-with-undo')
    cmds.file(new=True,force=True);master=cmds.createNode('transform',name='master');joints=new_chain(parent=master)
    result=create_spline_ik(control_count=4,nodes=[joints[0]],master=master)
    for axis in 'XYZ':cmds.setAttr(master+'.scale'+axis,2)
    near([cmds.getAttr(j+'.scaleX') for j in joints],[1]*4)
    near(cmds.xform(joints[-1],q=True,ws=True,t=True),[18,0,0])
    cmds.setAttr(result.controls[0][-1]+'.translateX',3);near([cmds.getAttr(j+'.scaleX') for j in joints],[1.2]*4)
    switch=result.switches[0];cmds.setAttr(switch+'.ikfk',0);near([cmds.getAttr(j+'.scaleX') for j in joints],[1]*4)
    cmds.setAttr(result.fk_controls[0][0]+'.rotateZ',30);assert abs(cmds.xform(joints[-1],q=True,ws=True,t=True)[1])>5
    report['passed'].append('uniform-master-compensation-and-independent-FK-rotation')
    before=set(cmds.ls(uuid=True));undo=cmds.undoInfo(q=True,undoName=True)
    for function,kwargs in [(create_segment_ik,dict(stretch_segments='0')),(create_segment_ik,dict(stretch_segments='')),(create_spline_ik,dict(control_count=1)),(create_simple_spline_ik,dict(control_count=6))]:
        try:function(nodes=[joints[0]],**kwargs)
        except ValueError:pass
        else:raise AssertionError('invalid input was accepted')
        assert set(cmds.ls(uuid=True))==before;assert cmds.undoInfo(q=True,undoName=True)==undo
    report['passed'].append('invalid-ranges-preserve-existing-nodes-and-undo-history')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch010.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2));maya.standalone.uninitialize()
