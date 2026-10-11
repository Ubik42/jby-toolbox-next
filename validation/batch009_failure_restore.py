"""A foreign root rotation driver must cause safe explicit/callback restoration."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'failed','passed':[]}
try:
    cmds.file(new=True,force=True); cmds.select(clear=True)
    joints=[cmds.joint(name='arm_l_'+str(i),position=(3*i,i%2,0)) for i in range(4)]
    cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    result=create_ikfk_rig(segments=3,spring=True,nodes=[joints[0]])
    configure_ikfk_matching(result.metadata[0]); switch_ikfk(result.metadata[0],'fk')
    for i,c in enumerate(result.fk_controls[0]):
        cmds.setAttr(c+'.rotate',25 if i%2==0 else 0,15 if i%2==1 else 0,[15,-20,10,5][i],type='double3')
        if i<3: cmds.setAttr(c+'.length',[1.3,.8,1.1][i])
    root=result.bind_joints[0][0]; rotation=cmds.getAttr(root+'.rotate')[0]
    for src in cmds.listConnections(root+'.rotate',source=True,destination=False,plugs=True) or []: cmds.disconnectAttr(src,root+'.rotate')
    compose=cmds.createNode('composeMatrix',name='foreignRotation'); cmds.setAttr(compose+'.inputRotate',*rotation,type='double3')
    decompose=cmds.createNode('decomposeMatrix',name='foreignRotationResult'); cmds.connectAttr(compose+'.outputMatrix',decompose+'.inputMatrix')
    cmds.connectAttr(decompose+'.outputRotate',root+'.rotate')
    before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
    controls=result.ik_controls+result.pole_controls+result.ik_joints[0]+result.handles
    attrs=['translate','rotate','preferredAngle','length0','length1','length2','strech','shortLimit','springRestPoleVector','ikBlend']
    saved={c+'.'+a:cmds.getAttr(c+'.'+a) for c in controls for a in attrs if cmds.objExists(c+'.'+a)}
    for callback in [False,True]:
        try: switch_ikfk(result.metadata[0],'ik',_compress_job=callback)
        except ValueError as exc: report.setdefault('reasons',[]).append(str(exc))
        else: raise AssertionError('Foreign driver allowed a changed pose')
        assert max(abs(a-b) for j,m in zip(joints,before) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))<1e-4
        assert all(cmds.getAttr(p)==v for p,v in saved.items())
        assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==0
        report['passed'].append(('callback' if callback else 'explicit')+'-restores-pose-preferences-rest-vector-and-controls')
    report['status']='passed'
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-failure-restore.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    maya.standalone.uninitialize()
