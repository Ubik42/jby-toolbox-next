"""Cluster membership, smooth falloff and mirror algorithms."""
import math

from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from .attachments import surface_shape
from .joints import positive


def deformer_node(node,kind='cluster'):
    cmds=commands(); node=resolve_nodes([node])[0]
    if cmds.nodeType(node)==kind: result=node
    else:
        shapes=cmds.listRelatives(node,shapes=True,fullPath=True) or []
        found=[]
        for item in [node]+shapes:
            found.extend(cmds.listConnections(item,source=False,destination=True,type=kind) or [])
        if cmds.attributeQuery('ubikDeformerRig',node=node,exists=True):
            for meta in cmds.listConnections(node+'.ubikDeformerRig',source=True,destination=False,type='network') or []:
                role='deformer' if kind=='cluster' else 'wire'
                if cmds.attributeQuery(role,node=meta,exists=True):
                    found.extend(n for n in cmds.listConnections(meta+'.'+role,source=True,destination=False) or [] if cmds.nodeType(n)==kind)
        found=list(dict.fromkeys(found))
        if len(found)!=1: raise ValueError(f'节点对应的 {kind} 不唯一，请直接指定变形节点。')
        result=found[0]
    if node_edit_reason(result): raise ValueError('变形节点来自引用或已锁定。')
    return result


def deformer_set(deformer):
    from maya.api import OpenMaya as om,OpenMayaAnim as oma
    selection=om.MSelectionList(); selection.add(deformer)
    try: obj=oma.MFnGeometryFilter(selection.getDependNode(0)).deformerSet
    except RuntimeError: return None
    if obj.isNull(): return None
    return om.MFnDependencyNode(obj).name()


def _mesh_data(mesh):
    from maya.api import OpenMaya as om
    shape=surface_shape(mesh,('mesh',)); selection=om.MSelectionList(); selection.add(shape)
    path=selection.getDagPath(0); fn=om.MFnMesh(path)
    points=[(p.x,p.y,p.z) for p in fn.getPoints(om.MSpace.kWorld)]
    adjacency=[]; it=om.MItMeshVertex(path)
    while not it.isDone(): adjacency.append(list(it.getConnectedVertices())); it.next()
    return shape,points,adjacency


def _members(deformer,shape):
    cmds=commands(); membership=deformer_set(deformer)
    count=cmds.polyEvaluate(shape,vertex=True)
    if membership is None:
        from maya.api import OpenMaya as om,OpenMayaAnim as oma
        selection=om.MSelectionList(); selection.add(deformer)
        fn=oma.MFnGeometryFilter(selection.getDependNode(0))
        selection.clear(); selection.add(shape)
        try: index=fn.indexForOutputShape(selection.getDependNode(0))
        except RuntimeError: return None,[False]*count
        component=fn.getComponentAtIndex(index)
        if component.isNull(): return None,[True]*count
        single=om.MFnSingleIndexedComponent(component)
        indices=set(range(count)) if single.isComplete else set(single.getElements())
        return None,[i in indices for i in range(count)]
    return membership,[cmds.sets(shape+f'.vtx[{i}]',isMember=membership) for i in range(count)]


def _weights(deformer,shape):
    cmds=commands(); membership,present=_members(deformer,shape)
    values=[(cmds.percent(deformer,shape+f'.vtx[{i}]',query=True,value=True) or [0.0])[0] if flag else 0.0 for i,flag in enumerate(present)]
    return membership,values


def _center(deformer):
    cmds=commands()
    handle=cmds.listConnections(deformer+'.matrix',source=True,destination=False) or []
    if len(handle)!=1: raise ValueError('簇的控制矩阵来源不唯一。')
    return cmds.xform(handle[0],query=True,worldSpace=True,rotatePivot=True)


def _assign(deformer,shape,values,indices=None,remove_outside=False):
    cmds=commands(); membership=deformer_set(deformer)
    active=set(range(len(values)) if indices is None else indices)
    existing,_=_members(deformer,shape)
    # Add geometry through the native command if this mesh is not yet connected.
    geometries=cmds.deformer(deformer,query=True,geometry=True) or []
    canonical=set(cmds.ls(geometries,long=True) or [])
    if shape not in canonical:
        cmds.deformer(deformer,edit=True,geometry=shape)
        membership=deformer_set(deformer)
    if membership is None:
        from maya.api import OpenMaya as om,OpenMayaAnim as oma
        selection=om.MSelectionList(); selection.add(deformer)
        fn=oma.MFnGeometryFilter(selection.getDependNode(0)); selection.clear(); selection.add(shape)
        index=fn.indexForOutputShape(selection.getDependNode(0))
        # Keep tag definitions intact; this deformer uses full membership and zero outside weights.
        cmds.setAttr(deformer+f'.input[{index}].componentTagExpression','*',type='string')
        cmds.polyEvaluate(shape,vertex=True)
        for i,value in enumerate(values):
            cmds.percent(deformer,shape+f'.vtx[{i}]',value=0.0 if remove_outside and i not in active else value)
        return
    if active:
        cmds.sets([shape+f'.vtx[{i}]' for i in sorted(active)],add=membership)
        for i in sorted(active): cmds.percent(deformer,shape+f'.vtx[{i}]',value=values[i])
    if remove_outside:
        outside=[shape+f'.vtx[{i}]' for i in range(len(values)) if i not in active]
        if outside: cmds.sets(outside,remove=membership)


def _mouth_region(points,adjacency,center,radius):
    seed=min(range(len(points)),key=lambda i:math.dist(center,points[i]))
    lengths=[]; current=seed
    for step in range(4):
        neighbors=adjacency[current]
        if not neighbors: raise ValueError('嘴巴模式需要连续的模型拓扑。')
        distances=[math.dist(points[current],points[n]) for n in neighbors]
        lengths.extend([min(distances),max(distances)])
        current=neighbors[distances.index(min(distances) if step==2 else max(distances))]
    mean=sum(lengths)/len(lengths)
    if mean<=1e-8: raise ValueError('模型包含重合拓扑边。')
    loops=int(radius*1.1/mean)+1
    region={seed}; frontier={seed}
    for _ in range(min(loops,len(points))):
        frontier={n for i in frontier for n in adjacency[i]}-region
        region|=frontier
        if not frontier: break
    return region


def edit_cluster_falloff(mesh,radius=0.5,mouth=False,nodes=None):
    cmds=commands(); positive(radius,'影响半径')
    shape,points,adjacency=_mesh_data(mesh)
    clusters=list(dict.fromkeys(deformer_node(n) for n in resolve_nodes(nodes)))
    plans=[]
    for cluster in clusters:
        center=_center(cluster)
        region=_mouth_region(points,adjacency,center,radius) if mouth else {i for i,p in enumerate(points) if math.dist(p,center)<radius*1.1}
        weights=[]
        for p in points:
            t=max(0.0,min(1.0,(math.dist(p,center)-radius*.2)/(radius*.8)))
            weights.append(1-t*t*(3-2*t))
        deformer_set(cluster)
        plans.append((cluster,region,weights))
    result=OperationResult()
    with atomic_undo_group('编辑簇距离权重'):
        for cluster,region,weights in plans:
            _assign(cluster,shape,weights,region,remove_outside=True); result.changed.append(cluster)
    return result


class PointIndex:
    """Balanced k-d tree; independent of third-party packages in Maya."""
    def __init__(self,points):
        self.points=points
        def build(indices,depth):
            if not indices: return None
            axis=depth%3; indices.sort(key=lambda i:points[i][axis]); mid=len(indices)//2
            return (indices[mid],axis,build(indices[:mid],depth+1),build(indices[mid+1:],depth+1))
        self.root=build(list(range(len(points))),0)
    def nearest(self,point):
        best=[float('inf'),0]
        def visit(node):
            if node is None: return
            index,axis,left,right=node; p=self.points[index]
            distance=sum((a-b)**2 for a,b in zip(p,point))
            if distance<best[0] or (distance==best[0] and index<best[1]): best[:]=[distance,index]
            delta=point[axis]-p[axis]
            visit(left if delta<0 else right)
            if delta*delta<=best[0]: visit(right if delta<0 else left)
        visit(self.root); return best[1]


def mirror_cluster_weights(mesh,axis='X',direction='positive_to_negative',nodes=None):
    cmds=commands()
    if axis not in {'X','Y','Z'} or direction not in {'positive_to_negative','negative_to_positive'}: raise ValueError('请选择镜像轴和方向。')
    shape,points,_=_mesh_data(mesh); component='XYZ'.index(axis); index=PointIndex(points)
    clusters=list(dict.fromkeys(deformer_node(n) for n in resolve_nodes(nodes)))
    plans=[]
    for cluster in clusters:
        _,values=_weights(cluster,shape); new=list(values); targets=[]
        for i,p in enumerate(points):
            if (p[component]<-.001 if direction=='positive_to_negative' else p[component]>.001):
                mirrored=list(p); mirrored[component]*=-1
                new[i]=values[index.nearest(mirrored)]; targets.append(i)
        plans.append((cluster,new,targets))
    result=OperationResult()
    with atomic_undo_group('镜像簇权重'):
        for cluster,values,targets in plans:
            _assign(cluster,shape,values,targets); result.changed.append(cluster)
    return result


def copy_cluster_weights(mesh,source,target,mirror=True,axis='X'):
    cmds=commands()
    if axis not in {'X','Y','Z'}: raise ValueError('请选择有效镜像轴。')
    source=deformer_node(source); target=deformer_node(target)
    if source==target: raise ValueError('来源簇与目标簇应不同。')
    shape,points,_=_mesh_data(mesh); membership,weights=_weights(source,shape)
    index=PointIndex(points); values=[]; component='XYZ'.index(axis)
    center=_center(source); reflected=list(center); reflected[component]*=-1
    _,present=_members(source,shape)
    radius=max((math.dist(center,p) for i,p in enumerate(points) if present[i]),default=0)*1.05
    for p in points:
        sampled=list(p)
        if mirror: sampled[component]*=-1
        values.append(weights[index.nearest(sampled)] if not mirror or math.dist(p,reflected)<=radius+1e-8 else 0.0)
    result=OperationResult()
    with atomic_undo_group('拷贝簇权重'):
        _assign(target,shape,values); result.changed.append(target)
    return result
