"""Probe independent FK poses rather than only round-tripping an IK pose."""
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
    for segments,spring in [(2,False),(3,True),(3,False)]:
        cmds.file(new=True,force=True); cmds.select(clear=True)
        points=[(0,0,0),(3,1,0),(6,0,0),(8,1,0)][:segments+1]
        joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate(points)]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        result=create_ikfk_rig(segments=segments,spring=spring,nodes=[joints[0]]); meta=result.metadata[0]
        configure_ikfk_matching(meta); switch_ikfk(meta,'fk')
        for i,c in enumerate(result.fk_controls[0]):
            cmds.setAttr(c+'.rotateZ',[15,-20,10,5][i])
            if i<segments: cmds.setAttr(c+'.length',[1.3,.8,1.1][i])
        before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        try: switch_ikfk(meta,'ik')
        except ValueError as exc:
            after=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
            assert max(abs(a-b) for old,new in zip(before,after) for a,b in zip(old,new))<1e-4
            report['cases'].append(dict(segments=segments,spring=spring,status='matching-incomplete-rolled-back',reason=str(exc)))
            raise
        after=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        error=max(abs(a-b) for old,new in zip(before,after) for a,b in zip(old,new))
        case=dict(segments=segments,spring=spring,status='passed',error=error,before=before,after=after); report['cases'].append(case)
        assert error<1e-4,case
        cmds.undo(); restored=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        assert max(abs(a-b) for old,new in zip(before,restored) for a,b in zip(old,new))<1e-4
    report['status']='passed'
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-poses.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':report['status'],'cases':[{k:v for k,v in c.items() if k not in {'before','after'}} for c in report['cases']]},indent=2))
    maya.standalone.uninitialize()
