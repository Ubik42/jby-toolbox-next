"""All seven weight modes, protected mass, bulk command Undo/Redo and deformation."""
import json,math,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
def run(cmds):
    from ubik_maya_tools.features.bezier_weights import apply_bezier_weights
    from ubik_maya_tools.host.skin_weights import skin_data
    from ubik_maya_tools.core.bezier import curve_value,topology_partition
    from maya.api import OpenMaya as om
    passed=[]
    def near(a,b): assert len(a)==len(b) and max([abs(x-y) for x,y in zip(a,b)]+[0])<1e-6,(a,b)
    def fixture():
        cmds.file(new=True,force=True); cmds.undoInfo(state=True)
        mesh=cmds.polyPlane(name='weightsMesh',width=8,height=4,subdivisionsX=4,subdivisionsY=2,constructionHistory=False)[0]
        joints=[]
        for i,p in enumerate([(-3,0,0),(0,0,0),(3,0,0),(0,0,-2)]):
            cmds.select(clear=True); joints.append(cmds.joint(name='joint'+str(i),position=p))
        skin=cmds.skinCluster(joints,mesh,toSelectedBones=True)[0]
        for i in range(15): cmds.skinPercent(skin,mesh+f'.vtx[{i}]',transformValue=[(j,.2 if k==3 else .8/3) for k,j in enumerate(joints)])
        cmds.setAttr(joints[-1]+'.lockInfluenceWeights',1); cmds.softSelect(softSelectDistance=2.)
        shape=cmds.listRelatives(mesh,shapes=True,noIntermediate=True,fullPath=True)[0]
        return mesh,shape,skin,joints
    def read(skin,shape): return skin_data(skin,shape)[-1]
    assert abs(curve_value(.2125,((0.,0.),(.2,.7),(.8,.3),(1.,1.)))-.353125)<1e-8
    assert curve_value(-1)==0 and curve_value(2)==1
    passed.append('cubic-inverse-known-polynomial-values-and-bounded-endpoints')
    for mode in ['spine','belt','brow','cloth','eye']:
        mesh,shape,skin,joints=fixture(); old=read(skin,shape); cmds.select(mesh)
        result=apply_bezier_weights(mode=mode); values=read(skin,shape)
        assert any(abs(a-b)>1e-5 for a,b in zip(old,values)),mode
        for v in range(15):
            assert abs(values[v*4+3]-.2)<1e-6
            assert abs(sum(values[v*4:v*4+4])-1)<1e-6
            assert min(values[v*4:v*4+4])>=0
        if mode=='eye': assert all(sum(x>1e-6 for x in values[v*4:v*4+3])==1 for v in range(15))
        assert cmds.ls(selection=True)==[mesh]
        cmds.undo(); near(read(skin,shape),old); cmds.redo(); near(read(skin,shape),values); cmds.undo()
        passed.append(mode+'-numeric-weights-preserved-locked-mass-selection-bulk-undo-and-redo')
    mesh,shape,skin,joints=fixture(); cmds.setAttr(joints[0]+'.lockInfluenceWeights',1); cmds.setAttr(joints[2]+'.lockInfluenceWeights',1)
    old=read(skin,shape); cmds.select(mesh); result=apply_bezier_weights(mode='joint',target=joints[0]); values=read(skin,shape)
    positions=cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True)
    for v in range(15):
        x=(positions[v*3]+3)/4+.5; x=max(0,min(1,x)); target=min(.8*2/3,x*x*(3-2*x))
        near(values[v*4:v*4+4],[target,.8*2/3-target,.8/3,.2])
    cmds.setAttr(joints[0]+'.translateY',1)
    moved=cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True)
    for v in range(15): assert abs(moved[v*3+1]-values[v*4])<1e-6
    cmds.undo(); cmds.undo(); near(read(skin,shape),old)
    cmds.connectAttr(joints[0]+'.message',skin+'.paintTrans',force=True)
    apply_bezier_weights(mode='joint'); near(read(skin,shape),values)
    near(cmds.getAttr(skin+'.paintWeights'),values[::4])
    cmds.undo(); near(read(skin,shape),old); near(cmds.getAttr(skin+'.paintWeights'),old[::4])
    passed.append('joint-projection-explicit-and-native-painted-target-paint-buffer-one-donor-real-deformation-and-undo')
    mesh,shape,skin,joints=fixture(); old=read(skin,shape); cmds.select(mesh+'.vtx[7]')
    settings={f:cmds.softSelect(query=True,**{f:True}) for f in ['softSelectEnabled','softSelectDistance','softSelectCurve']}
    points=cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True)
    result=apply_bezier_weights(mode='soft',target=joints[0]); values=read(skin,shape)
    assert result.plan.soft[7]==0, result.plan.soft
    assert abs(values[7*4]-.8)<1e-6
    near(cmds.xform(mesh+'.vtx[*]',query=True,worldSpace=True,translation=True),points)
    for f,value in settings.items(): assert cmds.softSelect(query=True,**{f:True})==value
    assert cmds.ls(selection=True)==[mesh+'.vtx[7]']
    cmds.undo(); near(read(skin,shape),old)
    passed.append('native-rich-soft-selection-no-geometry-moves-preserved-settings-weights-and-undo')
    before=read(skin,shape)
    try: apply_bezier_weights(mode='cloth',radius=0)
    except ValueError: pass
    else: raise AssertionError('Zero radius accepted')
    near(read(skin,shape),before)
    try: topology_partition([[1],[0],[3],[2]],[0],[0,1,2,3])
    except ValueError: pass
    else: raise AssertionError('Unreachable topology accepted')
    passed.append('invalid-radius-and-disconnected-eye-topology-terminate-without-weight-change')
    mesh,shape,skin,joints=fixture()
    cmds.select(clear=True); extra=cmds.joint(name='extra',position=(50,0,0))
    cmds.skinCluster(skin,edit=True,addInfluence=extra,weight=0)
    cmds.skinCluster(skin,edit=True,removeInfluence=joints[1])
    fn,path,component,names,old=skin_data(skin,shape)
    logical=[fn.indexForInfluenceObject(p) for p in fn.influenceObjects()]
    assert logical!=list(range(len(names))),logical
    cmds.select(mesh); result=apply_bezier_weights(mode='cloth'); values=read(skin,shape)
    protected=names.index(cmds.ls(joints[3],long=True)[0]); width=len(names)
    near(values[protected::width],old[protected::width]); cmds.undo(); near(read(skin,shape),old)
    editable=result.plan.editable[0]; index=logical[editable]
    cmds.setAttr(skin+f'.weightList[0].weights[{index}]',lock=True)
    try: apply_bezier_weights(mode='cloth',plan=result.plan)
    except ValueError: pass
    else: raise AssertionError('Locked API plug accepted')
    near(read(skin,shape),old)
    passed.append('sparse-influence-logical-indices-protected-mass-undo-and-cached-weight-plug-lock-preflight')
    mesh,shape,skin,joints=fixture(); cmds.select(mesh); plan=apply_bezier_weights(mode='cloth').plan
    mesh,shape,skin,joints=fixture(); cmds.select(mesh); before=read(skin,shape)
    try: apply_bezier_weights(mode='cloth',plan=plan)
    except ValueError: pass
    else: raise AssertionError('Replacement scene with same node names accepted')
    near(read(skin,shape),before)
    passed.append('same-named-replacement-scene-uuid-preflight-prevents-stale-live-write')
    mesh,shape,skin,joints=fixture(); cmds.select(mesh)
    for joint in joints[:2]: cmds.setAttr(joint+'.lockInfluenceWeights',True)
    old=read(skin,shape)
    for mode in ['cloth','eye']:
        apply_bezier_weights(mode=mode); near(read(skin,shape),old); cmds.undo(); near(read(skin,shape),old)
    passed.append('cloth-and-eye-retain-original-support-for-one-editable-influence')
    return passed
def main():
    import maya.standalone
    maya.standalone.initialize(name='python'); report={'batch':'007-bezier-weight-system','status':'failed'}
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True); report['passed']=run(cmds); report['status']='passed'
    except Exception: report['error']=traceback.format_exc(); raise
    finally:
        (ROOT/'reports/validation/batch007.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True); maya.standalone.uninitialize()
if __name__=='__main__': main()
