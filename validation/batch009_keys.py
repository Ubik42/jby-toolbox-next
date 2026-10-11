"""Two keyed FK poses must survive playback after IK matching and Undo/Redo."""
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
    for segments,spring,spatial in [(2,False,False),(3,False,False),(3,True,True)]:
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0),(8,1,0)][:segments+1])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        result=create_ikfk_rig(segments=segments,spring=spring,nodes=[joints[0]])
        configure_ikfk_matching(result.metadata[0]); switch=result.switch_controls[0]
        poses={}; errors={}
        for time,angles,lengths in [(1,[15,-20,10,5],[1.3,.8,1.1]),(20,[-8,17,-12,4],[.9,1.2,.8])]:
            cmds.currentTime(time)
            cmds.setAttr(switch+'.ikfk',0); cmds.setAttr(switch+'.ikfkSwitch',1)
            for i,c in enumerate(result.fk_controls[0]):
                cmds.setAttr(c+'.rotate',25 if spatial and i%2==0 else 0,15 if spatial and i%2==1 else 0,angles[i],type='double3')
                cmds.setKeyframe(c,attribute=['rotateX','rotateY','rotateZ'])
                if i<segments:
                    cmds.setAttr(c+'.length',lengths[i]); cmds.setKeyframe(c,attribute='length')
            poses[time]=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
            switch_ikfk(result.metadata[0],'ik',key=True)
            assert cmds.getAttr(switch+'.ikfk')==10
            if time==20:
                report.setdefault('undo_diagnostics',[]).append({'segments':segments,'spring':spring,'undo_name':cmds.undoInfo(q=True,undoName=True),'keys_before':cmds.keyframe(switch,attribute='ikfk',q=True,valueChange=True)})
                cmds.undo(); assert cmds.getAttr(switch+'.ikfk')==0
                report['undo_diagnostics'][-1]['redo_name']=cmds.undoInfo(q=True,redoName=True)
                cmds.redo()
                report['undo_diagnostics'][-1]['after_redo']=cmds.getAttr(switch+'.ikfk')
                report['undo_diagnostics'][-1]['keys_after_redo']=cmds.keyframe(switch,attribute='ikfk',q=True,valueChange=True)
                assert cmds.getAttr(switch+'.ikfk')==10
        for time in [1,20,1]:
            cmds.currentTime(time)
            actual=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
            error=max(abs(a-b) for old,new in zip(poses[time],actual) for a,b in zip(old,new))
            errors[time]=error; assert error<1e-4,(segments,time,error)
            assert cmds.getAttr(switch+'.ikfk')==10
        for i in range(segments): assert cmds.keyframe(result.ik_controls[0],attribute=f'length{i}',q=True,timeChange=True)==[1.,20.]
        if spring:
            for i in range(3): assert cmds.keyframe(result.handles[0],attribute=f'springRestPoleVector{i}',q=True,timeChange=True)==[1.,20.]
        report['cases'].append(dict(segments=segments,spring=spring,spatial=spatial,status='passed',pose_errors=errors,undo_redo=True))
    report['status']='passed'
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-keys.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    maya.standalone.uninitialize()
