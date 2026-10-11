"""Skin transfer with explicit source, target hierarchy and influence matching."""
from dataclasses import dataclass,field

from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from .attachments import surface_shape


@dataclass
class SkinResult(OperationResult):
    clusters: dict[str,str]=field(default_factory=dict)
    created: list[str]=field(default_factory=list)


def mesh_targets(nodes=None,descendants=True):
    cmds=commands(); shapes=[]
    for node in resolve_nodes(nodes):
        if cmds.nodeType(node)=='mesh': candidates=[node]
        else:
            candidates=cmds.listRelatives(node,shapes=True,fullPath=True,type='mesh') or []
            if descendants: candidates+=cmds.listRelatives(node,allDescendents=True,type='mesh',fullPath=True) or []
        for shape in candidates:
            if not cmds.getAttr(shape+'.intermediateObject'):
                shapes.append(surface_shape(shape,('mesh',)))
    if not shapes: raise ValueError('所选范围没有有效的模型。')
    return list(dict.fromkeys(shapes))


def skin_cluster(shape,required=True):
    cmds=commands()
    clusters=[n for n in dict.fromkeys(cmds.listHistory(shape,pruneDagObjects=True) or []) if cmds.nodeType(n)=='skinCluster']
    if len(clusters)>1: raise ValueError(f'模型含有多个 skinCluster，请先明确要处理的蒙皮：{shape}')
    if not clusters and required: raise ValueError(f'模型没有蒙皮：{shape}')
    return clusters[0] if clusters else None


def copy_skin_weights(source='',descendants=True,bind_missing=True,association='name',surface='closestPoint',nodes=None):
    """Transfer to all selected meshes; bind missing skins to source influences."""
    cmds=commands()
    if association not in {'name','oneToOne','closestJoint','label'} or surface not in {'closestPoint','closestComponent','rayCast'}:
        raise ValueError('请选择有效的表面与骨骼匹配方式。')
    if not source:
        selection=resolve_nodes(nodes)
        if len(selection)<2: raise ValueError('请先选择来源模型，再选择目标模型或组。')
        source,nodes=selection[0],selection[1:]
    source_shape=surface_shape(source,('mesh',)); source_skin=skin_cluster(source_shape)
    if len(cmds.skinCluster(source_skin,query=True,geometry=True) or [])!=1:
        raise ValueError('来源蒙皮影响多个模型，请拆分后复制权重。')
    influences=cmds.ls(cmds.skinCluster(source_skin,query=True,influence=True),long=True) or []
    if not influences: raise ValueError('来源蒙皮没有影响骨骼。')
    plans=[]; result=SkinResult()
    for shape in mesh_targets(nodes,descendants):
        if shape==source_shape:
            result.skipped[shape]='来源模型已保留。'; continue
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        surface_shape(parent,('mesh',))
        cluster=skin_cluster(shape,required=False)
        if cluster and len(cmds.skinCluster(cluster,query=True,geometry=True) or [])!=1:
            raise ValueError('目标蒙皮影响多个模型，请拆分后复制权重。')
        if node_edit_reason(shape) or node_edit_reason(parent) or (cluster and node_edit_reason(cluster)):
            raise ValueError(f'目标模型或蒙皮来自引用或已锁定：{shape}')
        if not cluster and not bind_missing:
            result.skipped[shape]='目标没有蒙皮，自动绑定已关闭。'; continue
        target_influences=cmds.skinCluster(cluster,query=True,influence=True) if cluster else influences
        for joint in target_influences:
            if cmds.objExists(joint+'.lockInfluenceWeights') and cmds.getAttr(joint+'.lockInfluenceWeights'):
                raise ValueError(f'影响骨骼权重已经锁定：{joint}')
        if cluster:
            for plug in cmds.ls(cluster+'.weightList[*].weights[*]',flatten=True) or []:
                if cmds.getAttr(plug,lock=True) or cmds.listConnections(plug,source=True,destination=False):
                    raise ValueError('目标权重含有锁定或输入连接。')
        plans.append((shape,parent,cluster))
    if not plans: return result
    with atomic_undo_group('复制蒙皮权重'):
        for shape,parent,cluster in plans:
            if not cluster:
                cluster=cmds.skinCluster(influences,parent,toSelectedBones=True,
                    name=':'+parent.rsplit('|',1)[-1]+'_skin',
                    skinMethod=cmds.getAttr(source_skin+'.skinningMethod'),
                    normalizeWeights=cmds.getAttr(source_skin+'.normalizeWeights'),
                    maximumInfluences=cmds.getAttr(source_skin+'.maxInfluences'),
                    obeyMaxInfluences=bool(cmds.getAttr(source_skin+'.maintainMaxInfluences')))[0]
                result.created.append(cluster)
            match=[association] if association=='closestJoint' else [association,'closestJoint']
            cmds.copySkinWeights(sourceSkin=source_skin,destinationSkin=cluster,noMirror=True,
                                  surfaceAssociation=surface,influenceAssociation=match,normalize=True)
            result.changed.append(parent); result.clusters[parent]=cluster
    return result
