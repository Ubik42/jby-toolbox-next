"""Check numeric weights, actual skin/cluster motion and complete Undo."""
import json
import math
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))


def run(cmds):
    from ubik_maya_tools.features.skinning import copy_skin_weights,skin_cluster
    from ubik_maya_tools.features.deformers import edit_cluster_falloff,mirror_cluster_weights,copy_cluster_weights,_weights,PointIndex
    passed=[]; scenes={}
    def reset(): cmds.file(new=True,force=True); cmds.undoInfo(state=True)
    def mesh(name,sx=2): return cmds.polyPlane(name=name,width=4,height=4,subdivisionsX=sx,subdivisionsY=2,constructionHistory=False)[0]
    def near(a,b): assert len(a)==len(b) and max([abs(x-y) for x,y in zip(a,b)]+[0])<1e-5,(a,b)
    def positions(n): return cmds.xform(n+'.vtx[*]',query=True,worldSpace=True,translation=True)
    def snap(label):
        path=ROOT/'work/validation'/('batch005-'+label+'.ma'); cmds.file(rename=str(path)); cmds.file(save=True,type='mayaAscii'); scenes[label]=str(path)
    def weights(skin,node,joints):
        return [cmds.skinPercent(skin,node+f'.vtx[{i}]',query=True,transform=j) for i in range(cmds.polyEvaluate(node,vertex=True)) for j in joints]

    reset(); source=mesh('source'); existing=cmds.duplicate(source,name='existing')[0]; fresh=cmds.duplicate(source,name='fresh')[0]
    cmds.select(clear=True); a=cmds.joint(name='a',position=(-2,0,0)); cmds.select(clear=True); b=cmds.joint(name='b',position=(2,0,0))
    src=cmds.skinCluster([a,b],source,toSelectedBones=True)[0]
    dst=cmds.skinCluster([b,a],existing,toSelectedBones=True)[0]
    for i in range(cmds.polyEvaluate(source,vertex=True)):
        x=cmds.pointPosition(source+f'.vtx[{i}]',world=True)[0]; weight=(x+2)/4
        cmds.skinPercent(src,source+f'.vtx[{i}]',transformValue=[(a,1-weight),(b,weight)])
        cmds.skinPercent(dst,existing+f'.vtx[{i}]',transformValue=[(a,0),(b,1)])
    old=weights(dst,existing,[a,b]); group=cmds.group(existing,fresh,name='targets')
    cmds.select([source,group]); selection=cmds.ls(selection=True,long=True)
    result=copy_skin_weights(); assert len(result.changed)==2 and len(result.created)==1
    fresh_skin=skin_cluster(cmds.listRelatives(fresh,shapes=True,noIntermediate=True,fullPath=True)[0])
    expected=weights(src,source,[a,b]); near(weights(dst,existing,[a,b]),expected); near(weights(fresh_skin,fresh,[a,b]),expected)
    assert cmds.ls(selection=True,long=True)==selection
    cmds.setAttr(a+'.translateY',2)
    near(positions(source),positions(existing)); near(positions(source),positions(fresh))
    snap('skin-transfer-deformation'); cmds.undo(); cmds.undo()
    near(weights(dst,existing,[a,b]),old)
    assert not cmds.objExists(fresh_skin)
    passed.append('group-transfer-influence-name-order-unbound-bind-numeric-weights-actual-deformation-selection-and-undo')

    cmds.select(group); result=copy_skin_weights(source=source,bind_missing=False)
    assert len(result.changed)==1 and result.skipped; cmds.undo()
    cmds.setAttr(a+'.lockInfluenceWeights',1); before=set(cmds.ls())
    try: copy_skin_weights(source=source,nodes=[existing])
    except ValueError: pass
    else: raise AssertionError('Locked influence accepted')
    assert set(cmds.ls())==before; cmds.setAttr(a+'.lockInfluenceWeights',0)
    passed.append('skip-unbound-target-and-locked-influence-preflight')

    reset(); obj=mesh('clusterMesh',4)
    cluster,handle=cmds.cluster(obj+'.vtx[*]',name='sourceCluster')
    shape=cmds.listRelatives(obj,shapes=True,noIntermediate=True,fullPath=True)[0]
    cmds.select(handle); original=_weights(cluster,shape)[1]
    result=edit_cluster_falloff(obj,radius=2.0)
    values=_weights(cluster,shape)[1]; points=positions(obj)
    for i,weight in enumerate(values):
        d=math.sqrt(sum(x*x for x in points[i*3:i*3+3])); t=max(0,min(1,(d-.4)/1.6)); assert abs(weight-(1-t*t*(3-2*t)))<1e-5
    center=next(i for i in range(len(values)) if points[i*3:i*3+3]==[0.0,0.0,0.0])
    assert values[center]==1
    cmds.setAttr(handle+'.translateY',2)
    displaced=positions(obj)
    assert abs(displaced[center*3+1]-2)<1e-5
    snap('cluster-falloff-deformation'); cmds.undo(); cmds.undo(); near(_weights(cluster,shape)[1],original)
    assert cmds.ls(selection=True)==[handle]
    passed.append('smoothstep-falloff-membership-numeric-weights-actual-cluster-motion-and-undo')

    result=edit_cluster_falloff(obj,radius=1,mouth=True)
    assert result.changed
    values=_weights(cluster,shape)[1]; assert values[center]==1 and min(values)==0
    cmds.undo(); near(_weights(cluster,shape)[1],original)
    passed.append('mouth-topology-growth-and-undo')

    for i in range(cmds.polyEvaluate(obj,vertex=True)):
        x=points[i*3]; cmds.percent(cluster,obj+f'.vtx[{i}]',value=.2+(.5 if x>0 else 0))
    before=_weights(cluster,shape)[1]
    result=mirror_cluster_weights(obj,nodes=[handle]); values=_weights(cluster,shape)[1]
    for i in range(len(values)):
        if points[i*3]<0: assert abs(values[i]-.7)<1e-5
    cmds.undo(); near(_weights(cluster,shape)[1],before)
    result=mirror_cluster_weights(obj,direction='negative_to_positive',nodes=[cluster]); values=_weights(cluster,shape)[1]
    for i in range(len(values)):
        if points[i*3]>0: assert abs(values[i]-.2)<1e-5
    cmds.undo(); near(_weights(cluster,shape)[1],before)
    target,target_handle=cmds.cluster(obj+'.vtx[*]',name='targetCluster')
    original_target=_weights(target,shape)[1]
    copy_cluster_weights(obj,handle,target_handle,mirror=False)
    near(_weights(target,shape)[1],before)
    cmds.undo(); near(_weights(target,shape)[1],original_target)
    copy_cluster_weights(obj,handle,target_handle,mirror=True)
    mirrored=_weights(target,shape)[1]
    for i in range(len(mirrored)):
        if points[i*3]<0: assert abs(mirrored[i]-.7)<1e-5
    cmds.undo(); near(_weights(target,shape)[1],original_target)
    passed.append('cluster-mirror-both-directions-copy-and-mirror-copy-snapshot-values-and-undo')

    tree_points=[(1,2,3),(-2,0,4),(0,1,0),(5,5,5)]
    tree=PointIndex(tree_points)
    for p in [(0,0,0),(-1,2,3),(4,4,4)]:
        assert tree.nearest(p)==min(range(4),key=lambda i:math.dist(p,tree_points[i]))
    try: edit_cluster_falloff(obj,radius=-1,nodes=[cluster])
    except ValueError: pass
    else: raise AssertionError('Invalid radius accepted')
    passed.append('nearest-vertex-index-and-invalid-radius-preflight')
    for tags in [False,True]:
        reset(); obj=mesh('partialMesh',4)
        cluster,handle=cmds.cluster(obj+'.vtx[7]',useComponentTags=tags)
        shape=cmds.listRelatives(obj,shapes=True,noIntermediate=True,fullPath=True)[0]
        before=_weights(cluster,shape)[1]
        assert sum(before)==1,before
        cmds.select(handle); edit_cluster_falloff(obj,radius=2)
        assert sum(_weights(cluster,shape)[1])>1
        cmds.undo(); near(_weights(cluster,shape)[1],before)
    passed.append('partial-component-tag-and-legacy-set-membership-expansion-and-undo')
    return passed,scenes


def main():
    import maya.standalone
    maya.standalone.initialize(name='python'); report={'batch':'005-skinning-and-weight-transfer','status':'failed'}
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True); assert report['maya_version']=='2025'
        report['passed'],report['scenes']=run(cmds); report['status']='passed'
    except Exception:
        report['error']=traceback.format_exc(); raise
    finally:
        (ROOT/'reports/validation/batch005.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True); maya.standalone.uninitialize()


if __name__=='__main__': main()
