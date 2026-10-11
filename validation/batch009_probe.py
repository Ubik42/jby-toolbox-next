import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'failed','cases':[]}
try:
    for segments,spring,fk in [(2,False,True),(1,False,False),(3,True,True),(3,False,True)]:
        cmds.file(new=True,force=True); cmds.select(clear=True)
        points=[(0,0,0),(3,1,0),(6,0,0),(8,1,0)][:segments+1]
        joints=[cmds.joint(name='leg_l_'+str(i),position=p) for i,p in enumerate(points)]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        before=set(cmds.ls(uuid=True)); result=create_ikfk_rig(segments=segments,spring=spring,create_fk=fk,nodes=[joints[0]])
        case={'segments':segments,'spring':spring,'fk':fk,'metadata':result.metadata,'positions':[cmds.xform(j,q=True,ws=True,t=True) for j in joints],'cycles':cmds.cycleCheck(all=True,list=True) or []}
        assert not case['cycles'],case
        for actual,expected in zip(case['positions'],points): assert max(abs(a-b) for a,b in zip(actual,expected))<1e-5,case
        cmds.undo(); case['undo_extra']=[cmds.ls(uid) for uid in set(cmds.ls(uuid=True))-before]; assert set(cmds.ls(uuid=True))==before,case
        if fk:
            result=create_ikfk_rig(segments=segments,spring=spring,nodes=[joints[0]])
            configure_ikfk_matching(result.metadata[0]); cmds.setAttr(result.ik_controls[0]+'.translateY',1)
            original=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
            switch_ikfk(result.metadata[0],mode='fk'); case['ik_to_fk_error']=max(abs(a-b) for j,m in zip(joints,original) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))
            from ubik_maya_tools.features.ikfk import role_nodes
            case['guide_before']=cmds.xform(role_nodes(result.metadata[0],'matchGuides')[-1],q=True,ws=True,matrix=True)
            switch_ikfk(result.metadata[0],mode='ik'); case['fk_to_ik_error']=max(abs(a-b) for j,m in zip(joints,original) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))
            case['before_matrices']=original; case['after_matrices']=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
            case['ik_control_after']=cmds.xform(result.ik_controls[0],q=True,ws=True,matrix=True); case['handle_after']=cmds.xform(result.handles[0],q=True,ws=True,matrix=True)
            report['cases'].append(case)
            assert case['ik_to_fk_error']<1e-4 and case['fk_to_ik_error']<1e-4,case
        else: report['cases'].append(case)
    report['status']='passed'
except Exception: report['error']=traceback.format_exc(); raise
finally:
    (ROOT/'reports/validation/batch009-build-probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2)); maya.standalone.uninitialize()
