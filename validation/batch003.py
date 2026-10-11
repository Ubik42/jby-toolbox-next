"""Validate joint transforms, FK evaluation, curve data and atomic Undo."""
import json
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def run(cmds):
    from ubik_maya_tools.features.fk import create_fk_controls
    from ubik_maya_tools.features.joints import insert_joints,mirror_joints,joints_from_curve,rebuild_joint_curve
    from ubik_maya_tools.host.scene import atomic_undo_group
    passed=[]
    scenes={}
    def snapshot(label):
        path=ROOT/'work/validation'/('batch003-'+label+'.ma')
        cmds.file(rename=str(path)); cmds.file(save=True,type='mayaAscii')
        scenes[label]=str(path)
    def reset():
        cmds.file(new=True,force=True); cmds.undoInfo(state=True)
    def matrix(n): return cmds.xform(n,query=True,worldSpace=True,matrix=True)
    def position(n): return cmds.xform(n,query=True,worldSpace=True,translation=True)
    def near(a,b): assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
    def chain():
        cmds.select(clear=True)
        return [cmds.joint(name=n,position=p) for n,p in [('arm_l_root',(2,3,1)),('arm_l_mid',(6,4,1)),('arm_l_end',(9,5,2))]]

    reset(); chain_nodes=chain()
    cmds.joint(chain_nodes[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    before=[matrix(n) for n in chain_nodes]
    cmds.select(chain_nodes[0])
    result=create_fk_controls(hierarchy=True)
    assert len(result.changed)==2 and len(result.constraints)==2 and len(result.masters)==1
    for n,m in zip(chain_nodes,before): near(matrix(n),m)
    root_control=result.changed[0]; child_control=result.changed[1]
    assert child_control.startswith(root_control+'|')
    assert cmds.getAttr(root_control+'.translateX',lock=True)
    assert cmds.getAttr(cmds.listRelatives(root_control,shapes=True,fullPath=True)[0]+'.overrideColor')==22
    assert cmds.ls(selection=True)==[chain_nodes[0]]
    cmds.setAttr(root_control+'.rotateZ',30)
    assert max(abs(a-b) for a,b in zip(position(chain_nodes[1]),before[1][12:15]))>0.1
    cmds.setAttr(root_control+'.rotateZ',0)
    master=result.masters[0]
    cmds.setAttr(master+'.roty',12)
    for group in result.offsets.values(): assert abs(cmds.getAttr(group+'.rotateY')-12)<1e-5
    cmds.setAttr(master+'.showCon',0)
    assert not cmds.getAttr(cmds.listRelatives(root_control,shapes=True,fullPath=True)[0]+'.visibility')
    assert cmds.getAttr(cmds.listRelatives(master,shapes=True,fullPath=True)[0]+'.visibility')
    assert not (cmds.cycleCheck(all=True,list=True) or [])
    snapshot('fk')
    cmds.undo(); cmds.undo(); cmds.undo(); cmds.undo(); cmds.undo()
    assert not cmds.objExists('arm_l_rootCon')
    for n,m in zip(chain_nodes,before): near(matrix(n),m)
    passed.append('hierarchical-fk-zero-pose-control-motion-master-rotation-visibility-no-cycles-and-undo')

    reset(); cmds.namespace(add='char'); root=cmds.joint(name='char:joint',position=(1,2,3))
    cmds.setAttr(root+'.jointOrient',10,20,30)
    before=matrix(root); cmds.select(root)
    result=create_fk_controls(hierarchy=False)
    near(matrix(root),before)
    assert ':jointCon' in result.changed[0]
    assert not result.masters
    cmds.undo(); near(matrix(root),before)
    blocker=cmds.createNode('transform',name='driver'); cmds.connectAttr(blocker+'.rotateX',root+'.rotateX')
    scene=set(cmds.ls());
    try: create_fk_controls(nodes=[root])
    except ValueError: pass
    else: raise AssertionError('Connected joint accepted')
    assert scene==set(cmds.ls())
    passed.append('independent-fk-namespace-joint-orient-and-connected-input-preflight')

    reset(); a,b,c=chain()
    branch=cmds.createNode('joint',name='arm_l_branch',parent=a)
    cmds.setAttr(branch+'.translate',0,4,2)
    group=cmds.group(a,name='skeletonGroup')
    cmds.setAttr(group+'.rotate',12,20,5); cmds.setAttr(group+'.scale',1.5,1.5,1.5)
    joints=[cmds.ls(n,long=True)[0] for n in [a,b,c,branch]]
    before=[matrix(n) for n in joints]
    result=create_fk_controls(nodes=[joints[0]],hierarchy=True,include_ends=True)
    assert len(result.changed)==4
    for node,m in zip(joints,before): near(matrix(node),m)
    assert not (cmds.cycleCheck(all=True,list=True) or [])
    cmds.undo()
    for node,m in zip(joints,before): near(matrix(node),m)
    passed.append('branched-fk-end-controls-scaled-rotated-parent-zero-pose-and-undo')

    reset(); a,b,c=chain(); initial=matrix(b); end_initial=matrix(c)
    cmds.select([a,b]); result=insert_joints(count=2)
    assert len(result.changed)==4
    bpath=cmds.ls(b,long=True)[0]
    near(matrix(bpath),initial); near(matrix(c),end_initial)
    near(position(result.changed[0]),[2+(6-2)/3,3+(4-3)/3,1])
    assert cmds.ls(selection=True)==[a,b]
    cmds.undo(); assert not cmds.objExists('arm_l_root_insert_1')
    near(matrix(b),initial)
    extra=cmds.createNode('joint',name='branch',parent=a)
    try: insert_joints(nodes=[a])
    except ValueError: pass
    else: raise AssertionError('Branch insertion accepted')
    passed.append('adjacent-bone-subdivision-child-world-transform-selection-undo-and-branch-preflight')

    reset(); a,b,c=chain(); cmds.select([a,b])
    for plane,axis in [('YZ',0),('XY',2),('XZ',1)]:
        result=mirror_joints(plane=plane,behavior=(plane!='XY'))
        assert len(result.changed)==3
        for old,new in zip([a,b,c],result.changed):
            p=position(old); p[axis]*=-1; near(position(new),p)
        assert cmds.ls(selection=True)==[a,b], (plane,cmds.ls(selection=True),[a,b])
        cmds.undo(); assert not cmds.objExists('arm_r_root')
        assert cmds.ls(selection=True)==[a,b]
    passed.append('all-mirror-planes-behavior-orient-overlapping-root-selection-and-undo')

    reset(); curve=cmds.curve(name='path',degree=1,point=[(0,0,0),(1,0,0),(10,0,0)])
    cmds.setAttr(curve+'.translateY',3); cmds.setAttr(curve+'.scaleX',2)
    shape=cmds.listRelatives(curve,shapes=True,fullPath=True)[0]
    data=cmds.xform(shape+'.cv[*]',query=True,objectSpace=True,translation=True)
    cmds.select(curve)
    for mode,expected_count in [('arc',5),('parameter',5),('cv',3)]:
        result=joints_from_curve(mode=mode,segments=4,prefix='sample')
        assert len(result.changed)==expected_count
        near(position(result.changed[0]),[0,3,0]); near(position(result.changed[-1]),[20,3,0])
        if mode=='arc':
            for i,node in enumerate(result.changed): near(position(node),[i*5,3,0])
        assert cmds.xform(shape+'.cv[*]',query=True,objectSpace=True,translation=True)==data
        assert cmds.ls(selection=True)==[curve]
        cmds.undo(); assert not cmds.objExists('sample_01')
    passed.append('curve-cv-parameter-world-arc-spacing-orientation-source-preservation-and-undo')

    reset(); curve=cmds.curve(name='rebuildPath',degree=3,point=[(0,0,0),(1,2,0),(4,3,0),(7,1,0),(10,0,0)])
    shape=cmds.listRelatives(curve,shapes=True,fullPath=True)[0]
    data=cmds.xform(shape+'.cv[*]',query=True,objectSpace=True,translation=True)
    cmds.select(curve)
    for linear in [True,False]:
        result=rebuild_joint_curve(spacing=2.0,linear=linear,create_joints=True,prefix='rebuilt')
        assert len(result.changed)>2
        assert cmds.getAttr(shape+'.degree')==(1 if linear else 3)
        near(position(result.changed[1]),[0,0,0])
        near(position(result.changed[-1]),[10,0,0])
        if not linear: snapshot('rebuilt-curve-joints')
        cmds.undo(); assert not cmds.objExists('rebuilt_01')
        assert cmds.xform(shape+'.cv[*]',query=True,objectSpace=True,translation=True)==data
    passed.append('linear-and-cubic-rebuild-cv-chains-endpoints-and-full-undo')

    reset(); original=set(cmds.ls())
    try:
        with atomic_undo_group('测试回退'):
            cmds.createNode('transform',name='partialWrite')
            raise RuntimeError('injected failure')
    except RuntimeError: pass
    assert set(cmds.ls())==original
    passed.append('failed-write-rolls-back-only-own-undo-chunk')
    return passed,scenes


def main():
    import maya.standalone
    report={'batch':'003-fk-and-joint-tools','status':'failed'}
    maya.standalone.initialize(name='python')
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True)
        assert report['maya_version']=='2025'
        report['passed'],report['scene']=run(cmds)
        report['status']='passed'
    except Exception:
        report['error']=traceback.format_exc()
        raise
    finally:
        (ROOT/'reports/validation/batch003.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
        maya.standalone.uninitialize()


if __name__=='__main__': main()
