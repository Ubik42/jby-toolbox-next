"""Editable reference controls: keyed matching, Undo/Redo and shot reopen."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig,role_nodes
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'failed','passed':[]}
try:
    cmds.file(new=True,force=True); cmds.select(clear=True)
    joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
    cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    result=create_ikfk_rig(nodes=[joints[0]]); configure_ikfk_matching(result.metadata[0])
    asset=ROOT/'local/maya2025-validation/ikfk-reference-asset.ma'
    cmds.file(rename=str(asset)); cmds.file(save=True,type='mayaAscii',force=True)
    cmds.file(new=True,force=True); cmds.file(str(asset),reference=True,namespace='characterA')
    meta='characterA:'+result.metadata[0]; ik=role_nodes(meta,'ikControl')[0]; switch=role_nodes(meta,'switch')[0]; bind=role_nodes(meta,'bind')
    assert cmds.referenceQuery(switch,isNodeReferenced=True)
    cmds.setAttr(ik+'.translateY',.8)
    before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in bind]
    def check():
        assert max(abs(a-b) for j,m in zip(bind,before) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))<1e-4
    switch_ikfk(meta,'fk',key=True); check()
    report['passed'].append('editable-reference-controls-keyed-IK-to-FK')
    cmds.undo(); assert cmds.getAttr(switch+'.ikfk')==10; check()
    cmds.redo(); assert cmds.getAttr(switch+'.ikfk')==0; check()
    report['passed'].append('reference-match-undo-redo')
    switch_ikfk(meta,'ik',key=True); check()
    shot=ROOT/'local/maya2025-validation/ikfk-reference-shot.ma'
    cmds.file(rename=str(shot)); cmds.file(save=True,type='mayaAscii',force=True)
    cmds.file(new=True,force=True); cmds.file(str(shot),open=True,force=True); check()
    assert cmds.getAttr(switch+'.ikfk')==10
    report['passed'].append('reference-edits-and-animation-reopen-with-pose')
    before_nodes=set(cmds.ls(uuid=True)); cmds.setAttr(ik+'.rotateX',lock=True)
    try: switch_ikfk(meta,'ik')
    except ValueError: pass
    else: raise AssertionError('Locked reference rotation accepted')
    assert set(cmds.ls(uuid=True))==before_nodes; check()
    report['passed'].append('locked-reference-plug-rejected-before-new-nodes')
    report['status']='passed'
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-reference.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    maya.standalone.uninitialize()
