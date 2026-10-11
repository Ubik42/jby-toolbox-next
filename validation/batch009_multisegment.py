"""Independent spatial FK poses on multiple RP and spring chain lengths."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'passed','cases':[]}
for segments,spring,spatial in [(3,False,False),(3,False,True),(4,False,True),(5,False,True),(3,True,True),(4,True,True),(5,True,True)]:
    case=dict(segments=segments,spring=spring,spatial=spatial,status='failed'); report['cases'].append(case)
    try:
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='leg_l_'+str(i),position=(3*i,i%2,0)) for i in range(segments+1)]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        result=create_ikfk_rig(segments=segments,spring=spring,nodes=[joints[0]])
        configure_ikfk_matching(result.metadata[0]); switch_ikfk(result.metadata[0],'fk')
        for i,c in enumerate(result.fk_controls[0]):
            cmds.setAttr(c+'.rotate',25 if spatial and i%2==0 else 0,15 if spatial and i%2==1 else 0,[15,-20,10,5,-12,8][i],type='double3')
            if i<segments: cmds.setAttr(c+'.length',[1.3,.8,1.1,.9,1.2][i])
        before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        switch_ikfk(result.metadata[0],'ik')
        after=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        case['error']=max(abs(a-b) for old,new in zip(before,after) for a,b in zip(old,new))
        assert case['error']<1e-4
        cmds.undo(); restored=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        assert max(abs(a-b) for old,new in zip(before,restored) for a,b in zip(old,new))<1e-4
        case.update(status='passed',before=before,after=after)
    except Exception:
        case['error_detail']=traceback.format_exc(); report['status']='failed'
(ROOT/'reports/validation/batch009-multisegment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':report['status'],'cases':[{k:v for k,v in c.items() if k not in {'before','after'}} for c in report['cases']]},indent=2))
maya.standalone.uninitialize()
