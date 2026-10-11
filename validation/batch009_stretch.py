"""Numeric stretch limits, elbow pin and pole-space following on real Maya nodes."""
import json,math,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk import create_ikfk_rig
report={'status':'failed','passed':[]}
def near(a,b): assert abs(a-b)<1e-6,(a,b)
def pos(n): return cmds.xform(n,q=True,ws=True,translation=True)
try:
    cmds.file(new=True,force=True); cmds.select(clear=True)
    joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
    cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    result=create_ikfk_rig(nodes=[joints[0]]); ik=result.ik_controls[0]; pole=result.pole_controls[0]; chain=result.ik_joints[0]
    cmds.setAttr(ik+'.translateX',4)
    for j in chain[:-1]: near(cmds.getAttr(j+'.scaleX'),1.2)
    cmds.setAttr(ik+'.strech',2)
    for j in chain[:-1]: near(cmds.getAttr(j+'.scaleX'),10/(2*math.sqrt(10)))
    cmds.setAttr(ik+'.shortLimit',.8); cmds.setAttr(ik+'.translateX',-4)
    for j in chain[:-1]: near(cmds.getAttr(j+'.scaleX'),.8)
    report['passed'].append('distance-over-total-length-upper-lower-clamps-and-both-bone-scales')
    cmds.xform(pole,ws=True,translation=(4,2,0)); cmds.setAttr(ik+'.lockElobow',10)
    near(cmds.getAttr(chain[0]+'.scaleX'),math.dist((0,0,0),pos(pole))/math.sqrt(10))
    near(cmds.getAttr(chain[1]+'.scaleX'),math.dist(pos(ik),pos(pole))/math.sqrt(10))
    report['passed'].append('elbow-pin-up-and-down-distances-over-independent-rest-lengths')
    cmds.setAttr(ik+'.lockElobow',0); cmds.setAttr(ik+'.translateX',0)
    before=pos(pole); cmds.setAttr(ik+'.translateY',2)
    assert math.dist(pos(pole),before)<1e-6
    cmds.setAttr(pole+'.follow',10); assert math.dist(pos(pole),before)>.1
    assert not (cmds.cycleCheck(all=True,list=True) or [])
    report['passed'].append('pole-fixed-mode-and-aim-follow-space-real-world-motion-no-cycle')
    report['status']='passed'
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-stretch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2)); maya.standalone.uninitialize()
