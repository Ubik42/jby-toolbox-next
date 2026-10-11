"""Curved/negative chains, real skin, transforms, persistence and preflight."""
import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.spline_ik import create_spline_ik,create_simple_spline_ik
from ubik_maya_tools.features.segment_ik import create_segment_ik
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'running','passed':[],'cases':[]}
def chain(prefix,points,orient=True):
    cmds.select(clear=True);joints=[cmds.joint(name=prefix+str(i),position=p) for i,p in enumerate(points)]
    if orient:cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    return cmds.ls(joints,long=True)
def near(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4
try:
    for simple in (True,False):
        cmds.file(new=True,force=True)
        joints=chain('curve_l_',[(0,0,0),(3,1,0),(6,.2,1),(9,0,0)])
        original_positions=[cmds.xform(j,q=True,ws=True,t=True) for j in joints]
        result=create_simple_spline_ik(control_count=4,nodes=[joints[0]]) if simple else create_spline_ik(control_count=4,nodes=[joints[0]])
        assert not cmds.cycleCheck(all=True,list=True)
        joint=joints[1];mesh=cmds.polyCube(name='deformation',constructionHistory=False)[0]
        cmds.xform(mesh,ws=True,t=cmds.xform(joint,q=True,ws=True,t=True));cmds.skinCluster(joint,mesh,toSelectedBones=True)
        before=cmds.xform(mesh+'.vtx[*]',q=True,ws=True,t=True);old=om.MMatrix(cmds.xform(joint,q=True,ws=True,matrix=True))
        local=[om.MPoint(*before[i:i+3])*old.inverse() for i in range(0,len(before),3)]
        cmds.setAttr(result.controls[0][1]+'.translateY',1.3);current=om.MMatrix(cmds.xform(joint,q=True,ws=True,matrix=True))
        expected=[]
        for point in local:
            point*=current;expected.extend([point.x,point.y,point.z])
        actual=cmds.xform(mesh+'.vtx[*]',q=True,ws=True,t=True);near(actual,expected);assert max(abs(a-b) for a,b in zip(before,actual))>.05
        cmds.undo();near(cmds.xform(mesh+'.vtx[*]',q=True,ws=True,t=True),before)
        report['cases'].append({'simple':simple,'skin_error':max(abs(a-b) for a,b in zip(actual,expected)),
            'creation_position_change':max(abs(a-b) for j,point in zip(joints,original_positions) for a,b in zip(cmds.xform(j,q=True,ws=True,t=True),point))})
    report['passed'].append('curved-spline-both-layouts-real-skin-deformation-and-pose-undo')
    cmds.file(new=True,force=True);joints=chain('negative_r_',[(0,0,0),(-3,0,0),(-6,0,0),(-9,0,0)],orient=False)
    result=create_simple_spline_ik(control_count=3,nodes=[joints[0]])
    near(cmds.xform(joints[-1],q=True,ws=True,t=True),[-9,0,0]);cmds.setAttr(result.controls[0][1]+'.translateY',1)
    assert abs(cmds.xform(joints[1],q=True,ws=True,t=True)[1])>.05;assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('negative-local-X-chain-solves-and-bends')
    cmds.file(new=True,force=True);cmds.namespace(add='characterA');cmds.namespace(add='characterB')
    master=cmds.createNode('transform',name='characterA:master');cmds.setAttr(master+'.translate',10,2,-3,type='double3');cmds.setAttr(master+'.rotate',10,25,30,type='double3');cmds.setAttr(master+'.scale',1.5,1.5,1.5,type='double3')
    joints=chain('characterA:spine_',[(0,0,0),(3,0,0),(6,0,0),(9,0,0)]);ids=[cmds.ls(j,uuid=True)[0] for j in joints];cmds.parent(joints[0],master,relative=True);joints=[cmds.ls(uid,long=True)[0] for uid in ids]
    other=chain('characterB:spine_',[(20,0,0),(23,0,0)]);other_matrices=[cmds.xform(j,q=True,ws=True,matrix=True) for j in other]
    result=create_spline_ik(control_count=4,master=master,nodes=[joints[0]])
    near([cmds.getAttr(j+'.scaleX') for j in joints],[1]*4)
    cmds.setAttr(result.controls[0][1]+'.translateZ',1);cmds.setAttr(result.controls[0][-1]+'.rotateX',35)
    for j,matrix in zip(other,other_matrices):near(cmds.xform(j,q=True,ws=True,matrix=True),matrix)
    cmds.setKeyframe(result.controls[0][1],attribute='translateZ');cmds.setKeyframe(result.controls[0][-1],attribute='rotateX')
    original=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints];scene=ROOT/'local/maya2025-validation/spline010.ma'
    cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(scene),open=True,force=True)
    for j,matrix in zip(joints,original):near(cmds.xform(j,q=True,ws=True,matrix=True),matrix)
    assert cmds.keyframe(result.controls[0][-1]+'.rotateX',q=True,timeChange=True)==[1.]
    report['passed'].append('namespace-rotated-scaled-parent-other-character-untouched-and-keyed-scene-reopen')
    before=set(cmds.ls(uuid=True));undo=cmds.undoInfo(q=True,undoName=True)
    try:configure_ikfk_matching(result.metadata[0])
    except ValueError:pass
    else:raise AssertionError('spline metadata accepted by RP matching')
    assert set(cmds.ls(uuid=True))==before;assert cmds.undoInfo(q=True,undoName=True)==undo
    report['passed'].append('spline-metadata-rejected-by-unrelated-seamless-match-before-edits')
    cmds.file(new=True,force=True);joints=chain('mechanical_',[(0,0,0),(3,1,0),(6,0,0)])
    result=create_segment_ik(segments=2,stretch_segments='1',create_fk=True,nodes=[joints[0]])
    configure_ikfk_matching(result.metadata[0]);cmds.setAttr(result.ik_controls[0]+'.translateY',1)
    original=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints];switch_ikfk(result.metadata[0],'fk');switch_ikfk(result.metadata[0],'ik')
    for j,matrix in zip(joints,original):near(cmds.xform(j,q=True,ws=True,matrix=True),matrix)
    report['passed'].append('selective-stretch-optional-FK-integrates-existing-seamless-match')
    cmds.file(new=True,force=True);joints=chain('locked_',[(0,0,0),(3,0,0),(6,0,0)]);cmds.setAttr(joints[1]+'.rotateX',lock=True)
    before=set(cmds.ls(uuid=True));undo=cmds.undoInfo(q=True,undoName=True)
    try:create_spline_ik(nodes=[joints[0]])
    except ValueError:pass
    else:raise AssertionError('locked joint accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.undoInfo(q=True,undoName=True)==undo
    cmds.setAttr(joints[1]+'.rotateX',lock=False);cmds.select(joints[0]);cmds.joint(name='branch',position=(0,2,0))
    before=set(cmds.ls(uuid=True))
    try:create_spline_ik(nodes=[joints[0]])
    except ValueError:pass
    else:raise AssertionError('branch accepted')
    assert set(cmds.ls(uuid=True))==before
    report['passed'].append('locked-and-branched-chains-rejected-before-scene-edits')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch010-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2));maya.standalone.uninitialize()
