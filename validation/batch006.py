"""Check FK/guide/skin coupling, real mesh poses, transformed parents and Undo."""
import json,math,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))

def run(cmds):
    from ubik_maya_tools.features.fk_skin import create_fk_skin_rig
    from maya.api import OpenMaya as om
    passed=[]; scenes={}
    def new(): cmds.file(new=True,force=True); cmds.undoInfo(state=True)
    def chain(prefix='arm_l',points=((0,0,0),(3,1,0),(6,0,0))):
        cmds.select(clear=True); joints=[cmds.joint(name=prefix+'_'+str(i),position=p) for i,p in enumerate(points)]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        return cmds.ls(joints,long=True)
    def near(a,b): assert max([abs(x-y) for x,y in zip(a,b)]+[0])<2e-4,(a,b)
    def pos(node): return cmds.xform(node,query=True,worldSpace=True,translation=True)
    def validate(result):
        for curve in result.curves:
            selection=om.MSelectionList(); selection.add(curve); fn=om.MFnNurbsCurve(selection.getDagPath(0))
            cvs=fn.cvPositions(om.MSpace.kWorld)
            members=[j for j in result.controls if j.rsplit('|',1)[-1]+'rotCurve'==curve.rsplit('|',1)[-1] or curve.rsplit('|',1)[-1].startswith(j.rsplit('|',1)[-1]+'rotCurve')]
            root=members[0]
            joints=[j for j in result.controls if j==root or j.startswith(root+'|')]
            for i,joint in enumerate(joints):
                near([cvs[i].x,cvs[i].y,cvs[i].z],pos(joint)); near(pos(result.skin_joints[joint]),pos(joint))
                _,parameter=fn.closestPoint(om.MPoint(*pos(joint)),space=om.MSpace.kWorld)
                tangent=fn.tangent(parameter,om.MSpace.kWorld).normal()
                matrix=cmds.xform(result.skin_joints[joint],query=True,worldSpace=True,matrix=True)
                x=om.MVector(*matrix[:3]).normal()
                assert x*tangent>.9999,(joint,list(x),list(tangent))
    new(); joints=chain(); original={j:cmds.xform(j,query=True,worldSpace=True,matrix=True) for j in joints}
    cmds.select(joints[0]); before=set(cmds.ls(uuid=True))
    result=create_fk_skin_rig()
    assert len(result.controls)==len(result.skin_joints)==len(result.clusters)==len(result.tangent_constraints)==3
    assert len(result.masters)==1; validate(result)
    for joint,skin in result.skin_joints.items():
        assert cmds.listConnections(skin+'.scale',source=True,destination=False)==[result.controls[joint].rsplit('|',1)[-1]]
        assert cmds.getAttr(joint+'.radius')==.01
    cmds.undo(); assert set(cmds.ls(uuid=True))==before
    for j in joints: near(cmds.xform(j,query=True,worldSpace=True,matrix=True),original[j])
    assert cmds.ls(selection=True,long=True)==[joints[0]]
    passed.append('full-node-network-rest-cv-positions-world-tangents-end-alignment-selection-and-one-undo')
    result=create_fk_skin_rig(); mid=result.controls[joints[1]]; root=result.controls[joints[0]]
    cmds.setAttr(mid+'.translateY',1.5); cmds.setAttr(root+'.rotateZ',25); validate(result)
    master=result.masters[0]; cmds.setAttr(master+'.rotx',12); cmds.setAttr(master+'.roty',8); validate(result)
    cmds.setAttr(master+'.showCon',0)
    assert all(not cmds.getAttr(cmds.listRelatives(c,shapes=True,fullPath=True)[0]+'.visibility') for j,c in result.controls.items() if c!=master)
    assert cmds.getAttr(cmds.listRelatives(master,shapes=True,fullPath=True)[0]+'.visibility')
    assert not (cmds.cycleCheck(all=True,list=True) or [])
    path=ROOT/'work/validation/batch006-fk-skin-pose.ma'; cmds.file(rename=str(path)); cmds.file(save=True,type='mayaAscii'); scenes['posed-rig']=str(path)
    passed.append('translated-and-rotated-fk-controls-guide-cvs-tangent-skin-joints-master-rotation-visibility-no-cycles')
    # A mesh rigidly weighted to the middle skin joint must follow its full world matrix.
    skin=result.skin_joints[joints[1]]; mesh=cmds.polyCube(name='skinTest',constructionHistory=False)[0]
    cmds.xform(mesh,worldSpace=True,translation=pos(skin)); cmds.skinCluster(skin,mesh,toSelectedBones=True)
    points=cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True)
    selection=om.MSelectionList(); selection.add(skin); old=selection.getDagPath(0).inclusiveMatrix()
    local=[om.MPoint(*points[i:i+3])*old.inverse() for i in range(0,len(points),3)]
    cmds.setAttr(mid+'.rotateZ',35); validate(result)
    current=selection.getDagPath(0).inclusiveMatrix()
    actual=cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True)
    expected=[]
    for point in local:
        p=point*current; expected.extend([p.x,p.y,p.z])
    near(actual,expected)
    assert any(abs(a-b)>1e-4 for a,b in zip(points,actual))
    cmds.undo(); near(cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True),points)
    assert cmds.getAttr(mid+'.scaleX',lock=True)
    cmds.setAttr(mid+'.scaleX',lock=False); cmds.setAttr(mid+'.scaleX',1.7)
    current=selection.getDagPath(0).inclusiveMatrix(); expected=[]
    for point in local:
        p=point*current; expected.extend([p.x,p.y,p.z])
    near(cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True),expected)
    assert abs(cmds.getAttr(skin+'.scaleX')-1.7)<1e-6
    cmds.undo(); near(cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True),points)
    passed.append('real-skincluster-mesh-world-matrix-deformation-control-scale-connection-and-pose-undo')
    new(); joints=chain('nsTest'); group=cmds.group(joints[0],name='scaledParent'); cmds.setAttr(group+'.rotateY',30); cmds.setAttr(group+'.scale',1.5,1.5,1.5)
    joints=cmds.ls([j.rsplit('|',1)[-1] for j in joints],long=True); result=create_fk_skin_rig(nodes=[joints[0]],align_end=False,master_rotation=False)
    validate(result); cmds.setAttr(result.controls[joints[1]]+'.translateZ',1); validate(result)
    passed.append('rotated-scaled-parent-with-optional-end-alignment-and-master-disabled')
    new(); cmds.namespace(add='character'); a=chain('character:arm'); b=chain('other',((0,0,4),(2,0,4)))
    result=create_fk_skin_rig(nodes=[a[0],a[1],b[0]])
    assert len(result.curves)==2 and len(result.skin_joints)==5; validate(result)
    cmds.undo(); assert not cmds.ls(type='tangentConstraint')
    passed.append('two-joint-chain-multiple-roots-overlap-selection-and-namespace')
    new(); joints=chain(); cmds.select(joints[0]); cmds.joint(name='branch',position=(0,0,3)); before=set(cmds.ls(uuid=True))
    try: create_fk_skin_rig(nodes=[joints[0]])
    except ValueError: pass
    else: raise AssertionError('Branch accepted')
    assert set(cmds.ls(uuid=True))==before
    new(); joints=chain(); cmds.setAttr(joints[1]+'.rotateX',lock=True); before=set(cmds.ls(uuid=True))
    try: create_fk_skin_rig(nodes=[joints[0]])
    except ValueError: pass
    else: raise AssertionError('Locked joint accepted')
    assert set(cmds.ls(uuid=True))==before
    passed.append('branch-and-locked-joint-preflight-with-no-partial-network')
    return passed,scenes

def main():
    import maya.standalone
    maya.standalone.initialize(name='python'); report={'batch':'006-fk-single-joint-skin-rig','status':'failed'}
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True); assert report['maya_version']=='2025'
        report['passed'],report['scenes']=run(cmds); report['status']='passed'
    except Exception: report['error']=traceback.format_exc(); raise
    finally:
        (ROOT/'reports/validation/batch006.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True); maya.standalone.uninitialize()
if __name__=='__main__': main()
