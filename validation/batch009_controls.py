"""Full segment range, pole twist, changing global scale and rejected input."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'passed','cases':[]}
for name,segments,spring in [('one-segment-FK',1,False),('ten-segment-spring',10,True),('pole-twist',2,False),('changing-master-scale',2,False)]:
    case={'name':name,'status':'failed'}; report['cases'].append(case)
    try:
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='arm_l_'+str(i),position=(3*i,i%2,0)) for i in range(segments+1)]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        master=''
        if name=='changing-master-scale':
            ids=[cmds.ls(j,uuid=True)[0] for j in joints]; master=cmds.createNode('transform',name='master')
            cmds.parent(joints[0],master,relative=True); joints=[cmds.ls(uid,long=True)[0] for uid in ids]
        result=create_ikfk_rig(segments=segments,spring=spring,master=master,nodes=[joints[0]])
        configure_ikfk_matching(result.metadata[0])
        if name=='pole-twist': cmds.setAttr(result.pole_controls[0]+'.twsit',40)
        if master:
            cmds.setAttr(master+'.scale',2.5,2.5,2.5,type='double3'); cmds.setAttr(result.ik_controls[0]+'.translateY',1)
        else:
            switch_ikfk(result.metadata[0],'fk')
            for i,c in enumerate(result.fk_controls[0]):
                cmds.setAttr(c+'.rotate',25 if spring and i%2==0 else 0,15 if spring and i%2==1 else 0,[15,-20,10,5,-12,8][i%6],type='double3')
                if i<segments: cmds.setAttr(c+'.length',[1.3,.8,1.1,.9,1.2][i%5])
        before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
        if master: switch_ikfk(result.metadata[0],'fk')
        switch_ikfk(result.metadata[0],'ik')
        case['matrix_error']=max(abs(a-b) for j,m in zip(joints,before) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))
        assert case['matrix_error']<1e-4
        cmds.undo(); assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==0
        cmds.redo(); assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==10
        case['status']='passed'
    except Exception: case['error']=traceback.format_exc(); report['status']='failed'
try:
    cmds.file(new=True,force=True); cmds.select(clear=True)
    root=cmds.joint(name='root'); cmds.joint(name='child',position=(3,0,0)); cmds.select(root); cmds.joint(name='otherChild',position=(0,3,0))
    before=set(cmds.ls(uuid=True)); undo=cmds.undoInfo(q=True,undoName=True)
    for kwargs in [dict(segments=11),dict(segments=2),dict(radius=0)]:
        try: create_ikfk_rig(nodes=[root],**kwargs)
        except ValueError: pass
        else: raise AssertionError('Invalid range/branch/radius accepted')
        assert set(cmds.ls(uuid=True))==before and cmds.undoInfo(q=True,undoName=True)==undo
    report['cases'].append(dict(name='invalid-range-branch-radius-preserve-scene-and-undo',status='passed'))
except Exception: report['status']='failed'; report['input_error']=traceback.format_exc()
(ROOT/'reports/validation/batch009-controls.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2)); maya.standalone.uninitialize()
