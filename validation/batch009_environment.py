"""Hand mode and namespaced chains under moved, rotated, uniformly scaled parents."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'passed','cases':[]}
for hand,parent_scale in [(False,1),(True,1),(True,1.5)]:
    case={'hand_mode':hand,'parent_scale':parent_scale,'status':'failed'}; report['cases'].append(case)
    try:
        cmds.file(new=True,force=True); cmds.namespace(add='characterA'); cmds.namespace(add='characterB')
        parent=cmds.createNode('transform',name='characterA:master')
        cmds.setAttr(parent+'.translate',10,2,-3,type='double3'); cmds.setAttr(parent+'.rotate',10,25,30,type='double3')
        cmds.setAttr(parent+'.scale',parent_scale,parent_scale,parent_scale,type='double3')
        cmds.select(clear=True)
        joints=[cmds.joint(name='characterA:arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        identities=[cmds.ls(j,uuid=True)[0] for j in joints]
        cmds.parent(joints[0],parent,relative=True); joints=[cmds.ls(uid,long=True)[0] for uid in identities]
        cmds.select(clear=True); other=cmds.joint(name='characterB:arm_l_0',position=(20,0,0))
        other_matrix=cmds.xform(other,q=True,ws=True,matrix=True)
        before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        result=create_ikfk_rig(hand_mode=hand,master=parent,nodes=[joints[0]])
        after=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        case['creation_error']=max(abs(a-b) for old,new in zip(before,after) for a,b in zip(old,new))
        assert case['creation_error']<1e-5
        configure_ikfk_matching(result.metadata[0])
        cmds.setAttr(result.ik_controls[0]+'.translateY',.7)
        expected=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        switch_ikfk(result.metadata[0],'fk'); switch_ikfk(result.metadata[0],'ik')
        actual=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        case['roundtrip_error']=max(abs(a-b) for old,new in zip(expected,actual) for a,b in zip(old,new))
        assert case['roundtrip_error']<1e-4
        assert cmds.xform(other,q=True,ws=True,matrix=True)==other_matrix
        cmds.undo(); assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==0
        cmds.redo(); assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==10
        case['status']='passed'
    except Exception: case['error']=traceback.format_exc(); report['status']='failed'
(ROOT/'reports/validation/batch009-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
maya.standalone.uninitialize()
