"""Native Maya mirror in an owned bind-space workspace, with selected writes."""
import math
import uuid

from ..host.scene import commands,atomic_undo_group,node_edit_reason
from ..host.skin_weights import skin_data,validate_weight_plugs,validate_blend_plugs
from .skin_editing import _rows,_targets,_apply_plans


def _matrix(values):
    from maya.api import OpenMaya as om
    if len(values)!=16 or any(not math.isfinite(v) for v in values):raise ValueError('蒙皮绑定矩阵含有无效数值。')
    matrix=om.MMatrix(values)
    if abs(matrix.det4x4())<1e-14:raise ValueError('蒙皮绑定矩阵无法求逆。')
    return matrix


def _source(shape,skin):
    from maya.api import OpenMaya as om
    cmds=commands();fn,path,component,joints,weights=skin_data(skin,shape)
    if len(fn.getOutputGeometry())!=1:raise ValueError('镜像工具需要只有一个输出模型的蒙皮。')
    index=fn.indexForOutputShape(path.node())
    plug=fn.findPlug('input',False).elementByLogicalIndex(index).child(fn.attribute('inputGeometry'))
    mesh=om.MFnMesh(plug.asMObject());output=om.MFnMesh(path)
    if mesh.numVertices!=output.numVertices or tuple(map(list,mesh.getVertices()))!=tuple(map(list,output.getVertices())):
        raise ValueError('蒙皮之后的节点改变了模型拓扑，用户需要先明确顶点编号对应关系。')
    geometry=_matrix(cmds.getAttr(skin+'.geomMatrix'));bind=[]
    for joint_path in fn.influenceObjects():
        logical=fn.indexForInfluenceObject(joint_path)
        bind.append(_matrix(cmds.getAttr(f'{skin}.bindPreMatrix[{logical}]')).inverse())
    blend=list(fn.getBlendWeights(path,component))
    if any(not math.isfinite(v) or v<0 for v in weights) or any(not math.isfinite(v) or not 0<=v<=1 for v in blend):raise ValueError('来源蒙皮包含无效权重。')
    return dict(shape=shape,skin=skin,input=plug.name(),joints=joints,weights=weights,blend=blend,geometry=list(geometry),bind=[list(m) for m in bind],count=mesh.numVertices)


def _workspace(source,plane,inverse):
    """Everything lives in a unique namespace; native commands own all Undo edits."""
    from maya.api import OpenMaya as om
    cmds=commands();namespace='ubikMirror_'+uuid.uuid4().hex;previous=cmds.namespaceInfo(currentNamespace=True,absoluteName=True);cmds.namespace(add=namespace,parent=':')
    try:
        cmds.namespace(setNamespace=':'+namespace)
        root=cmds.createNode('transform',name='workspace',skipSelect=True);cmds.setAttr(root+'.visibility',False)
        proxies=[]
        for i,(joint,matrix) in enumerate(zip(source['joints'],source['bind'])):
            proxy=cmds.createNode('joint',name=f'influence_{i:05d}',parent=root,skipSelect=True);cmds.xform(proxy,worldSpace=True,matrix=matrix)
            for attr in ('side','type','otherType'):
                if cmds.nodeType(joint)=='joint' and cmds.objExists(joint+'.'+attr):
                    value=cmds.getAttr(joint+'.'+attr)
                    if attr=='otherType':cmds.setAttr(proxy+'.'+attr,value or '',type='string')
                    else:cmds.setAttr(proxy+'.'+attr,value)
            proxies.append(cmds.ls(proxy,long=True)[0])
        duplicate=cmds.duplicate(source['shape'],name=':'+namespace+':mesh',returnRootsOnly=True)[0]
        duplicate=cmds.parent(duplicate,root,absolute=True)[0];cmds.xform(duplicate,worldSpace=True,matrix=source['geometry'])
        shapes=cmds.listRelatives(duplicate,shapes=True,fullPath=True,type='mesh') or []
        shape=next(s for s in shapes if not cmds.getAttr(s+'.intermediateObject'))
        cmds.setAttr(shape+'.inMesh',lock=False)
        cmds.connectAttr(source['input'],shape+'.inMesh',force=True)
        cmds.polyEvaluate(shape,vertex=True)
        cmds.disconnectAttr(source['input'],shape+'.inMesh')
        if source['count']:
            cmds.setAttr(shape+f".pnts[0:{source['count']-1}]",*([0.,0.,0.]*source['count']),type='float3',size=source['count'])
        cluster=cmds.skinCluster(proxies,duplicate,toSelectedBones=True,name='skin',normalizeWeights=cmds.getAttr(source['skin']+'.normalizeWeights'),maximumInfluences=len(proxies),obeyMaxInfluences=False,skinMethod=cmds.getAttr(source['skin']+'.skinningMethod'))[0]
        fn,path,component,ordered,_=skin_data(cluster,shape)
        if ordered!=proxies:raise RuntimeError('临时蒙皮的骨骼顺序与来源不同。')
        # API writes affect only disposable nodes. Original writes use the native Undo command.
        fn.setWeights(path,component,om.MIntArray(range(len(ordered))),om.MDoubleArray(source['weights']),False)
        fn.setBlendWeights(path,component,om.MDoubleArray(source['blend']))
        cmds.copySkinWeights(sourceSkin=cluster,destinationSkin=cluster,mirrorMode=plane,mirrorInverse=inverse,influenceAssociation='oneToOne',surfaceAssociation='closestComponent',normalize=True)
        fn,path,component,joints,weights=skin_data(cluster,shape)
        return weights,list(fn.getBlendWeights(path,component))
    finally:
        cmds.namespace(setNamespace=previous)
        owned=cmds.namespaceInfo(':'+namespace,listOnlyDependencyNodes=True,dagPath=True,recurse=True) or []
        if owned:cmds.delete(owned)
        if cmds.namespace(exists=':'+namespace):cmds.namespace(removeNamespace=':'+namespace)


def mirror_skin_weights(plane='YZ',direction='positive_to_negative',selected_only=False,mirror_blend=True,nodes=None):
    from maya.api import OpenMaya as om
    cmds=commands()
    if plane not in {'YZ','XZ','XY'} or direction not in {'positive_to_negative','negative_to_positive'}:raise ValueError('镜像平面或复制方向无效。')
    targets=_targets(nodes)
    if len(targets)!=1:raise ValueError('用户需要选择一个蒙皮模型或该模型的一组顶点。')
    shape,vertices,skin=targets[0]
    if not selected_only:
        nodes=[shape]
    else:nodes=[f'{shape}.vtx[{v}]' for v in vertices]
    plans=_rows(nodes);shape,vertices,skin,fn,joints,rows=plans[0]
    parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    if any(node_edit_reason(n) for n in (shape,parent,skin)):raise ValueError('目标模型或蒙皮来自引用或已锁定。')
    selection=om.MSelectionList();selection.add(shape)
    if om.MFnDagNode(selection.getDagPath(0)).isInstanced():raise ValueError('镜像工具不支持实例模型。')
    validate_weight_plugs(fn,range(len(joints)),len(vertices),vertices)
    if mirror_blend:validate_blend_plugs(fn,vertices)
    source=_source(shape,skin);count=len(joints)
    with atomic_undo_group('按绑定姿态镜像蒙皮权重'):
        weights,blend=_workspace(source,plane,direction=='negative_to_positive')
        def transform(row,joints,locked,shape,vertex):return weights[vertex*count:(vertex+1)*count]
        result=_apply_plans('写入镜像顶点权重',plans,transform,{shape:[blend[v] for v in vertices]} if mirror_blend else None)
    for vertex,data in zip(vertices,result.weights.values()):data['blend']=blend[vertex] if mirror_blend else source['blend'][vertex]
    result.message=f'工具已按 {plane} 平面镜像 {len(result.changed)} 个顶点，原场景姿态和时间保持原值。';return result
