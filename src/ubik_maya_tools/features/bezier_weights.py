"""Seven original Bezier workflows with immutable solve input and explicit writes."""
import math
from dataclasses import dataclass
from ..core.bezier import DEFAULT_CURVE,curve_value,projected,split_distribution,distance_distribution,chain_order,topology_partition
from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from ..host.skin_weights import skin_data,write_weights,validate_weight_plugs
from .attachments import surface_shape
from .skinning import skin_cluster
from .deformers import _mesh_data
from .joints import positive

@dataclass
class WeightPlan:
    skin: str
    shape: str
    mode: str
    influences: list
    editable: list
    old: list
    points: list
    joint_points: list
    axes: list
    radius: float
    target: int|None=None
    soft: list|None=None
    adjacency: list|None=None
    seeds: list|None=None
    identity: tuple|None=None
    topology: tuple|None=None

@dataclass
class BezierResult(OperationResult):
    plan: WeightPlan|None=None

def _linear_soft(shape,radius):
    from maya.api import OpenMaya as om
    cmds=commands(); flags=['softSelectEnabled','softSelectDistance','softSelectCurve']
    old={flag:cmds.softSelect(query=True,**{flag:True}) for flag in flags}
    try:
        cmds.softSelect(softSelectEnabled=True,softSelectDistance=radius*2,softSelectCurve='0,1,1,1,0,1')
        rich=om.MGlobal.getRichSelection(); selection=rich.getSelection(); result=[2.]*cmds.polyEvaluate(shape,vertex=True)
        lists=[selection,rich.getSymmetry()]
        for selected in lists:
            it=om.MItSelectionList(selected)
            while not it.isDone():
                path,component=it.getComponent()
                if path.fullPathName()==shape and component.hasFn(om.MFn.kMeshVertComponent):
                    fn=om.MFnSingleIndexedComponent(component)
                    ids=list(range(len(result))) if fn.isComplete else list(fn.getElements())
                    for k,index in enumerate(ids):
                        weight=fn.weight(k).influence if fn.hasWeights else 1.
                        result[index]=min(result[index],2*(1-weight))
                it.next()
        if all(x==2 for x in result): raise ValueError('次级模式需要选择模型顶点。')
        return result
    finally:
        for flag,value in old.items(): cmds.softSelect(**{flag:value})

def prepare_weights(mesh='',mode='soft',target='',influences=None):
    cmds=commands()
    if mode not in {'soft','joint','spine','belt','brow','cloth','eye'}: raise ValueError('请选择有效解算模式。')
    if not mesh:
        selected=cmds.ls(selection=True,long=True,objectsOnly=True) or []
        if not selected: raise ValueError('请选择蒙皮模型。')
        mesh=selected[0]
    shape,points,adjacency=_mesh_data(mesh); skin=skin_cluster(shape)
    if node_edit_reason(shape) or node_edit_reason(skin): raise ValueError('模型或蒙皮来自引用或已锁定。')
    if len(cmds.skinCluster(skin,query=True,geometry=True) or [])!=1: raise ValueError('该蒙皮影响多个模型，请先拆分。')
    fn,path,component,joints,values=skin_data(skin,shape)
    if any(cmds.nodeType(j)!='joint' for j in joints): raise ValueError('该解算需要关节类型的影响节点。')
    editable=[i for i,j in enumerate(joints) if not cmds.getAttr(j+'.lockInfluenceWeights')]
    if influences:
        requested=resolve_nodes(influences)
        if any(j not in joints for j in requested): raise ValueError('指定骨骼不是该模型的影响骨骼。')
        editable=[joints.index(j) for j in requested]
        if any(cmds.getAttr(joints[i]+'.lockInfluenceWeights') for i in editable): raise ValueError('指定的可编辑骨骼已锁定。')
    paint=None
    if mode in {'joint','soft'}:
        candidates=resolve_nodes([target]) if target else cmds.ls(cmds.listConnections(skin+'.paintTrans',source=True,destination=False) or [],long=True) or []
        if len(candidates)!=1 or candidates[0] not in joints: raise ValueError('请指定绘制骨骼，或先在 Maya 蒙皮笔刷中选择一个影响骨骼。')
        paint=joints.index(candidates[0]); donors=[i for i in editable if i!=paint]
        if not donors or (mode=='joint' and len(donors)!=1): raise ValueError('关节模式需要一个可编辑的背景骨骼；次级模式需要至少一个背景骨骼。')
        editable=[paint]+donors
    elif len(editable)<(2 if mode in {'spine','belt','brow'} else 1):
        raise ValueError('脊椎、背带和眉毛需要至少两个可编辑骨骼；裙子和眼皮需要至少一个。')
    validate_weight_plugs(fn,editable,len(points))
    joint_points=[cmds.xform(j,query=True,worldSpace=True,translation=True) for j in joints]
    axes=[cmds.xform(j,query=True,worldSpace=True,matrix=True)[:3] for j in joints]
    radius=positive(cmds.softSelect(query=True,softSelectDistance=True),'Maya 软选择半径')
    if mode in {'belt','brow'}:
        editable=[editable[i] for i in chain_order([joint_points[i] for i in editable])]
    soft=_linear_soft(shape,radius) if mode=='soft' else None
    seeds=None
    if mode=='eye':
        from maya.api import OpenMaya as om
        mesh_fn=om.MFnMesh(path); seeds=[]
        for i in editable:
            _,face=mesh_fn.getClosestPoint(om.MPoint(*joint_points[i]),om.MSpace.kWorld)
            ids=mesh_fn.getPolygonVertices(face)
            seeds.append(min(ids,key=lambda v:(math.dist(points[v],joint_points[i]),v)))
    from maya.api import OpenMaya as om
    counts,vertices=om.MFnMesh(path).getVertices()
    identity=(cmds.ls(skin,uuid=True)[0],cmds.ls(shape,uuid=True)[0],tuple(cmds.ls(j,uuid=True)[0] for j in joints))
    return WeightPlan(skin,shape,mode,joints,editable,values,points,joint_points,axes,radius,paint,soft,adjacency,seeds,
        identity=identity,topology=(tuple(counts),tuple(vertices)))

def solve_weights(plan,curve=DEFAULT_CURVE,radius=1.):
    positive(radius,'半径比例'); curve=tuple(tuple(p) for p in curve); curve_value(.5,curve)
    width=len(plan.influences); output=list(plan.old); indices=plan.editable
    owners=None
    if plan.mode=='eye':
        active=[v for v in range(len(plan.points)) if sum(plan.old[v*width+i] for i in indices)>.0001]
        owners=topology_partition(plan.adjacency,plan.seeds,active)
    for v,point in enumerate(plan.points):
        old=[plan.old[v*width+i] for i in indices]; total=sum(old)
        if plan.mode in {'joint','soft'}:
            if plan.mode=='joint':
                axis=[(a+b)*.5 for a,b in zip(plan.axes[indices[0]],plan.axes[indices[1]])]
                value=curve_value(projected(point,plan.joint_points[indices[0]],axis)/(plan.radius*radius*2)+.5,curve)
            else: value=1-curve_value(plan.soft[v]/radius,curve)
            target=min(total,max(0.,value)); residual=total-target; donor_total=sum(old[1:])
            new=[target]+[residual*(w/donor_total if donor_total>1e-12 else 1/(len(indices)-1)) for w in old[1:]]
        elif plan.mode in {'spine','belt','brow'}:
            projections=[]
            for a,b in zip(indices,indices[1:]):
                p1,p2=plan.joint_points[a],plan.joint_points[b]
                if plan.mode=='spine': origin=p2; axis=[(x+y)*.5 for x,y in zip(plan.axes[a],plan.axes[b])]
                else:
                    if plan.mode=='brow': p2=[p2[0],p1[1],p1[2]]
                    origin=[(x+y)*.5 for x,y in zip(p1,p2)]; axis=[y-x for x,y in zip(p1,p2)]
                    length=math.sqrt(sum(x*x for x in axis))
                    if length<1e-8: raise ValueError('相邻骨骼位置重合；眉毛模式还需要不同的 X 位置。')
                    axis=[x/length for x in axis]
                projections.append(projected(point,origin,axis))
            new=split_distribution(projections,total,curve,plan.radius*radius*2)
        elif plan.mode=='cloth': new=distance_distribution([math.dist(point,plan.joint_points[i]) for i in indices],total,curve,plan.radius*radius,old)
        else:
            if v not in owners: continue
            new=[total if i==owners[v] else 0. for i in range(len(indices))]
        for i,value in zip(indices,new): output[v*width+i]=value
    return output

def apply_bezier_weights(mesh='',mode='soft',target='',influences=None,curve=DEFAULT_CURVE,radius=1.,plan=None):
    cmds=commands()
    with atomic_undo_group('Bezier 蒙皮权重解算'):
        plan=plan or prepare_weights(mesh,mode,target,influences)
        fn,path,_,joints,current=skin_data(plan.skin,plan.shape)
        if joints!=plan.influences or len(current)!=len(plan.old): raise ValueError('模型拓扑或影响骨骼已改变，请重新开始解算。')
        identity=(cmds.ls(plan.skin,uuid=True)[0],cmds.ls(plan.shape,uuid=True)[0],tuple(cmds.ls(j,uuid=True)[0] for j in joints))
        from maya.api import OpenMaya as om
        counts,vertices=om.MFnMesh(path).getVertices()
        if identity!=plan.identity or (tuple(counts),tuple(vertices))!=plan.topology:
            raise ValueError('模型、蒙皮或拓扑已改变，请重新开始解算。')
        if node_edit_reason(plan.skin) or node_edit_reason(plan.shape): raise ValueError('模型或蒙皮已锁定。')
        if plan.mode in {'joint','soft'} and not target:
            painted=cmds.ls(cmds.listConnections(plan.skin+'.paintTrans',source=True,destination=False) or [],long=True) or []
            if painted!=[plan.influences[plan.target]]: raise ValueError('Maya 当前绘制骨骼已改变，请重新开始解算。')
        validate_weight_plugs(fn,plan.editable,len(plan.points))
        width=len(joints); editable=set(plan.editable)
        if any(abs(value-plan.old[k])>1e-8 for k,value in enumerate(current) if k%width not in editable):
            raise ValueError('其他骨骼的权重已改变，请重新开始解算。')
        # A locked influence outside the cached group must remain at its current value.
        if any(cmds.getAttr(plan.influences[i]+'.lockInfluenceWeights') for i in plan.editable if i!=plan.target): raise ValueError('骨骼锁定状态已改变，请重新开始解算。')
        values=solve_weights(plan,curve,radius); write_weights(plan.skin,plan.shape,values)
    return BezierResult(changed=[plan.shape],plan=plan)
