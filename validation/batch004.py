"""Surface deformation, transform correctness, ownership and Undo checks."""
import json
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def run(cmds):
    from ubik_maya_tools.features.attachments import create_rivet,tracking_joints,attach_follicles
    checks=[]; scenes={}
    def reset(): cmds.file(new=True,force=True); cmds.undoInfo(state=True)
    def pos(n): return cmds.xform(n,query=True,worldSpace=True,translation=True)
    def near(a,b): assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
    def snap(label):
        path=ROOT/'work/validation'/('batch004-'+label+'.ma'); cmds.file(rename=str(path)); cmds.file(save=True,type='mayaAscii'); scenes[label]=str(path)

    reset(); plane=cmds.polyPlane(name='mesh',width=4,height=4,subdivisionsX=1,subdivisionsY=1,constructionHistory=False)[0]
    cmds.setAttr(plane+'.translate',3,2,1); cmds.setAttr(plane+'.rotateY',30); cmds.setAttr(plane+'.scale',1.5,2,0.7)
    cmds.select(plane+'.e[0]',plane+'.e[2]')
    before=cmds.ls(selection=True,long=True,flatten=True)
    result=create_rivet(); driver=result.changed[0]
    posi=next(n for n in result.network if cmds.nodeType(n)=='pointOnSurfaceInfo')
    near(pos(driver),cmds.getAttr(posi+'.position')[0])
    matrix=cmds.xform(driver,query=True,worldSpace=True,matrix=True)
    normal=cmds.getAttr(posi+'.normalizedNormal')[0]
    near(matrix[4:7],normal)
    assert cmds.ls(selection=True,long=True,flatten=True)==before
    old=pos(driver); cmds.move(0,1,0,plane+'.vtx[*]',relative=True,objectSpace=True)
    new=pos(driver); assert new[1]>old[1]+1.9
    snap('rivet'); cmds.undo(); cmds.undo()
    assert not cmds.objExists('rivet')
    checks.append('edge-rivet-scaled-rotated-source-frame-deformation-selection-and-undo')

    reset(); surface=cmds.nurbsPlane(name='surface',width=4,lengthRatio=1,patchesU=2,patchesV=2,constructionHistory=False)[0]
    cmds.setAttr(surface+'.translate',2,1,4); cmds.setAttr(surface+'.rotateX',25)
    cmds.select(surface+'.uv[0.25][0.6]')
    result=create_rivet(name='surfaceRivet')
    shape=cmds.listRelatives(surface,shapes=True,fullPath=True)[0]
    from maya.api import OpenMaya as om
    surface_selection=om.MSelectionList(); surface_selection.add(shape)
    surface_fn=om.MFnNurbsSurface(surface_selection.getDagPath(0))
    p=surface_fn.getPointAtParam(.25,.6,om.MSpace.kWorld); expected=[p.x,p.y,p.z]
    near(pos(result.changed[0]),expected)
    old=pos(result.changed[0]); cmds.move(0,2,0,surface+'.cv[*][*]',relative=True,worldSpace=True)
    near(pos(result.changed[0]),[old[0],old[1]+2,old[2]])
    cmds.undo(); cmds.undo(); assert not cmds.objExists('surfaceRivet')
    checks.append('nurbs-parameter-rivet-world-surface-and-cv-deformation')

    reset(); plane=cmds.polyPlane(name='trackMesh',width=4,height=4,subdivisionsX=1,subdivisionsY=1,constructionHistory=False)[0]
    cmds.setAttr(plane+'.translate',2,3,4); cmds.setAttr(plane+'.rotateZ',15)
    cmds.select(plane+'.vtx[0]',plane+'.vtx[3]')
    initial=cmds.ls(selection=True,long=True,flatten=True)
    result=tracking_joints(radius=.5)
    assert len(result.changed)==2
    for joint,vertex in zip(result.changed,[plane+'.vtx[0]',plane+'.vtx[3]']): near(pos(joint),cmds.pointPosition(vertex,world=True))
    cmds.move(0,2,0,plane+'.vtx[0]',relative=True,objectSpace=True)
    near(pos(result.changed[0]),cmds.pointPosition(plane+'.vtx[0]',world=True))
    assert cmds.ls(selection=True,long=True,flatten=True)==initial
    snap('tracking-joints'); cmds.undo(); cmds.undo(); assert not cmds.objExists('track_joint_01')
    checks.append('uv-vertex-tracking-joints-live-deformation-radius-selection-and-undo')

    reset(); plane=cmds.polyPlane(name='follicleMesh',width=8,height=8,subdivisionsX=2,subdivisionsY=2,constructionHistory=False)[0]
    cmds.polyUVSet(plane,rename=True,uvSet='map1',newUVSet='attachUV')
    cmds.setAttr(plane+'.translate',5,2,3); cmds.setAttr(plane+'.scale',2,1,1)
    target=cmds.createNode('transform',name='target'); cmds.setAttr(target+'.translate',6,4,3); cmds.setAttr(target+'.rotate',10,20,30)
    cmds.select(target); original=cmds.xform(target,query=True,worldSpace=True,matrix=True)
    result=attach_follicles(plane,keep_position=True)
    near(cmds.xform(target,query=True,worldSpace=True,matrix=True),original)
    driver=result.drivers[0]; near(pos(driver),[6,2,3])
    cmds.setAttr(plane+'.translateY',5); near(pos(target),[6,7,3])
    assert not cmds.cycleCheck(all=True,list=True)
    snap('follicle'); cmds.undo(); cmds.undo()
    assert not cmds.objExists('target_attachment')
    near(cmds.xform(target,query=True,worldSpace=True,matrix=True),original)
    result=attach_follicles(plane,keep_position=False)
    near(pos(target),[6,2,3]); near(cmds.xform(target,query=True,worldSpace=True,rotation=True),[10,20,30])
    cmds.undo(); near(cmds.xform(target,query=True,worldSpace=True,matrix=True),original)
    checks.append('mesh-follicle-closest-world-point-maintain-offset-snap-source-motion-no-cycles-and-undo')

    reset(); surface=cmds.nurbsPlane(name='follicleSurface',axis=(0,1,0),width=4,lengthRatio=1,patchesU=3,patchesV=2,constructionHistory=False)[0]
    cmds.rebuildSurface(surface,rebuildType=0,keepRange=2,spansU=3,spansV=2,degreeU=3,degreeV=3,constructionHistory=False,replaceOriginal=True)
    cmds.setAttr(surface+'.translate',3,4,2)
    target=cmds.createNode('transform',name='surfaceTarget'); cmds.setAttr(target+'.translate',3,5,2)
    cmds.select(target); result=attach_follicles(surface,keep_position=False)
    near(pos(target),[3,4,2])
    cmds.move(0,1,0,surface+'.cv[*][*]',relative=True,worldSpace=True)
    near(pos(target),[3,5,2]); cmds.undo(); cmds.undo(); assert not cmds.objExists('surfaceTarget_attachment')
    checks.append('nurbs-follicle-nearest-point-and-live-surface-deformation')

    reset(); a=cmds.polyPlane(name='a',constructionHistory=False)[0]; b=cmds.polyPlane(name='b',constructionHistory=False)[0]
    before=set(cmds.ls())
    for function in [lambda:create_rivet(items=[a+'.e[0]',b+'.e[0]']),lambda:attach_follicles(a,nodes=[a]),lambda:tracking_joints(items=[a+'.vtx[0]'],uv_set='missing')]:
        try: function()
        except ValueError: pass
        else: raise AssertionError('Invalid attachment accepted')
        assert set(cmds.ls())==before
    target=cmds.createNode('transform',name='lockedTarget'); cmds.setAttr(target+'.translateX',lock=True)
    try: attach_follicles(a,nodes=[target])
    except ValueError: pass
    else: raise AssertionError('Locked target accepted')
    instance=cmds.instance(a,name='instanceA')[0]; before=set(cmds.ls())
    try: create_rivet(items=[instance+'.e[0]',instance+'.e[2]'])
    except ValueError: pass
    else: raise AssertionError('Instanced source accepted')
    assert set(cmds.ls())==before
    checks.append('different-mesh-edges-source-cycle-missing-uv-locked-target-and-instance-preflight')
    return checks,scenes


def main():
    import maya.standalone
    maya.standalone.initialize(name='python'); report={'batch':'004-attachments-and-drawn-joints','status':'failed'}
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True); assert report['maya_version']=='2025'
        report['passed'],report['scenes']=run(cmds); report['status']='passed'
    except Exception:
        report['error']=traceback.format_exc(); raise
    finally:
        (ROOT/'reports/validation/batch004.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True); maya.standalone.uninitialize()


if __name__=='__main__': main()
