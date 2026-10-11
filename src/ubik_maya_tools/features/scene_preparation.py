"""Reversible joint, unknown-node, mesh and unused shading cleanup."""
import math
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .attachments import surface_shape
from .skin_presets import target_guard,reset_target

@dataclass
class PreparationResult(OperationResult):
    message:str=''
    details:dict=field(default_factory=dict)

def _joints(nodes):
    cmds=commands();result=resolve_nodes(nodes)
    if any(cmds.nodeType(n)!='joint' for n in result):raise ValueError('用户需要选择骨骼。')
    from maya.api import OpenMaya as om
    for n in result:
        s=om.MSelectionList();s.add(n)
        if len(om.MDagPath.getAllPathsTo(s.getDagPath(0).node()))!=1:raise ValueError('骨骼具有多个实例路径。用户需要使用独立骨骼。')
    return result

def scale_joint_positions(factor=1.,nodes=None):
    cmds=commands();joints=_joints(nodes)
    if isinstance(factor,bool) or not isinstance(factor,(int,float)) or not math.isfinite(factor):raise ValueError('位置倍率需要是有限数值。')
    values=[]
    for joint in joints:
        if node_edit_reason(joint) or any(not cmds.getAttr(joint+'.'+a,settable=True) or cmds.listConnections(joint+'.'+a,s=True,d=False) for a in ('tx','ty','tz')):raise ValueError('骨骼平移属性已锁定、带有输入或来自引用。')
        values.append(cmds.getAttr(joint+'.translate')[0])
    with atomic_undo_group('缩放骨骼本地位置'):
        for joint,value in zip(joints,values):cmds.setAttr(joint+'.translate',*[v*factor for v in value])
    return PreparationResult(changed=joints,message=f'工具已把 {len(joints)} 个骨骼的本地位置乘以 {factor:g}，骨骼缩放属性保持原值。')

def _custom_plugs(joint):
    cmds=commands()
    return [joint+'.'+a for a in cmds.listAttr(joint,userDefined=True) or [] if not cmds.attributeQuery(a,node=joint,listParent=True)]

def _attribute_reason(plug):
    cmds=commands();node,attr=plug.split('.',1);reason=node_edit_reason(node)
    if reason:return reason
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(node);stack=[om.MFnDependencyNode(selection.getDependNode(0)).findPlug(attr,False)]
    while stack:
        p=stack.pop()
        if p.isLocked:return '属性或子属性已锁定。'
        if p.connectedTo(True,True):return '属性或子属性带有连接。'
        if p.isArray:stack.extend(p.elementByPhysicalIndex(i) for i in range(p.evaluateNumElements()))
        elif p.isCompound:stack.extend(p.child(i) for i in range(p.numChildren()))
    return None

def inspect_joint_attributes(nodes=None):
    result=PreparationResult();joints=_joints(nodes)
    for joint in joints:
        for plug in _custom_plugs(joint):
            reason=_attribute_reason(plug)
            if reason:result.skipped[plug]=reason
            else:result.changed.append(plug)
    result.message=f'工具找到 {len(result.changed)} 个可删除的自定义属性，另有 {len(result.skipped)} 个属性受到保护。'
    return result

def clear_joint_attributes(nodes=None):
    cmds=commands();result=inspect_joint_attributes(nodes)
    with atomic_undo_group('清理骨骼自定义属性'):
        for plug in result.changed:cmds.deleteAttr(plug)
    result.message=f'工具已删除 {len(result.changed)} 个自定义属性，并保留 {len(result.skipped)} 个锁定、连接或引用属性。'
    return result

def inspect_unknown_nodes(nodes=None):
    cmds=commands();result=PreparationResult()
    for node in cmds.ls(type='unknown',long=True) or []:
        connections=_unknown_connections(node)
        if node_edit_reason(node,allow_locked=True) or any(node_edit_reason(p.split('.',1)[0]) for pair in connections for p in pair if p.split('.',1)[0]!=node):result.skipped[node]='节点或相连对象来自引用或受到节点锁定保护。'
        else:result.changed.append(node)
    result.message=f'工具找到 {len(result.changed)} 个可删除的未知节点，另有 {len(result.skipped)} 个引用节点。'
    return result

def _unknown_connections(node):
    cmds=commands();raw=cmds.listConnections(node,s=True,d=True,connections=True,plugs=True) or [];pairs=[]
    for own,other in zip(raw[::2],raw[1::2]):
        own=cmds.ls(own,long=True)[0];other=cmds.ls(other,long=True)[0]
        pairs.append((own,other) if cmds.isConnected(own,other) else (other,own))
    return list(dict.fromkeys(pairs))

def remove_unknown_nodes(nodes=None):
    cmds=commands();result=inspect_unknown_nodes()
    with atomic_undo_group('删除场景未知节点'):
        for node in result.changed:
            cmds.lockNode(node,lock=False)
            # Direct delete can also remove connected network nodes in Maya.
            for source,destination in _unknown_connections(node):
                locks={p:cmds.getAttr(p,lock=True) for p in (source,destination)}
                for p,locked in locks.items():
                    if locked:cmds.setAttr(p,lock=False)
                try:cmds.disconnectAttr(source,destination)
                finally:
                    for p,locked in locks.items():
                        if locked and cmds.objExists(p):cmds.setAttr(p,lock=True)
            cmds.delete(node)
    result.message=f'工具已删除 {len(result.changed)} 个未知节点。'
    return result

def _mesh_plans(nodes,remove_deformers):
    cmds=commands();result=PreparationResult();plans=[]
    for node in resolve_nodes(nodes):
        try:shape=surface_shape(node,('mesh',))
        except ValueError:result.skipped[node]='对象需要具有一个独立模型形状。';continue
        if shape in plans:continue
        uv=cmds.polyUVSet(shape,q=True,allUVSets=True) or []
        if len(uv)!=1:result.skipped[node]=f'模型有 {len(uv)} 个 UV 集，工具要求一个 UV 集。';continue
        parent,skin=target_guard(shape,reset=remove_deformers,allow_skin=True)
        if not remove_deformers:
            for history in cmds.listHistory(shape,pruneDagObjects=True) or []:
                if node_edit_reason(history):raise ValueError('模型历史含有锁定或引用节点。')
                if 'geometryFilter' in (cmds.nodeType(history,inherited=True) or []) and len(cmds.deformer(history,q=True,geometry=True) or [])>1:raise ValueError('模型变形器也影响其他模型，工具无法独立烘焙这段历史。')
        plans.append(shape)
    result.changed=[cmds.listRelatives(s,parent=True,fullPath=True)[0] for s in plans]
    return plans,result

def inspect_mesh_preparation(remove_deformers=False,nodes=None):
    plans,result=_mesh_plans(nodes,remove_deformers);cmds=commands()
    for shape in plans:result.details[shape]=dict(uv_sets=cmds.polyUVSet(shape,q=True,allUVSets=True),history=cmds.listHistory(shape,pruneDagObjects=True) or [],mode='all-history' if remove_deformers else 'non-deformer-history')
    result.message=f'工具找到 {len(plans)} 个可整理模型，并跳过 {len(result.skipped)} 个对象。'
    return result

def prepare_meshes(remove_deformers=False,nodes=None):
    cmds=commands();plans,result=_mesh_plans(nodes,remove_deformers)
    with atomic_undo_group('整理模型法线与历史'):
        for shape in plans:
            parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
            if remove_deformers:shape=reset_target(shape)
            else:
                # Bake first so Maya freeze redo cannot leave an orphan transformGeometry.
                cmds.bakePartialHistory(parent,prePostDeformers=True)
                locks={a:cmds.getAttr(parent+'.'+a,lock=True) for a in ('tx','ty','tz','rx','ry','rz','sx','sy','sz')}
                if cmds.listRelatives(parent,children=True,type='transform') or any(cmds.listConnections(parent+'.'+a,s=True,d=False) for a in locks):result.details[parent]='工具保留带有输入或子对象的变换。'
                else:
                    for a,locked in locks.items():
                        if locked:cmds.setAttr(parent+'.'+a,lock=False)
                    try:
                        try:cmds.makeIdentity(parent,apply=True,t=True,r=True,s=True,normal=0)
                        except RuntimeError:
                            from .skinning import skin_cluster
                            if not skin_cluster(shape,required=False):raise
                            result.details[parent]='Maya 保留无法冻结的蒙皮模型变换。'
                    finally:
                        for a,locked in locks.items():
                            if locked:cmds.setAttr(parent+'.'+a,lock=True)
            cmds.polySoftEdge(shape,angle=180,constructionHistory=False)
            if remove_deformers:cmds.delete(parent,constructionHistory=True)
            else:cmds.bakePartialHistory(parent,prePostDeformers=True)
    result.message=f'工具已整理 {len(plans)} 个模型，跳过 {len(result.skipped)} 个对象。'
    if result.details:result.message+=f'工具保留了 {len(result.details)} 个无法冻结的模型变换。'
    return result

def _shading_types():
    cmds=commands();types=[]
    for node_type in cmds.allNodeTypes() or []:
        if node_type.endswith(' (abstract)'):continue
        paths=[p for value in cmds.getClassification(node_type) or [] for p in value.split(':')]
        if any(p.split('/')[0] in {'shader','texture','utility'} or p.startswith('drawdb/shader/operation/') or (p.startswith('rendernode/') and set(p.split('/')[1:]).intersection({'shader','texture','utility'})) for p in paths):types.append(node_type)
    return types

def clean_unused_materials(nodes=None):
    cmds=commands();result=PreparationResult();types=_shading_types();candidates=set(cmds.ls(materials=True) or [])|set(cmds.ls(textures=True) or [])|set(cmds.ls(type='shadingEngine') or [])
    if types:candidates.update(cmds.ls(type=types) or [])
    candidates.update(cmds.ls(type='materialInfo') or [])
    defaults=set(cmds.ls(defaultNodes=True) or []);inventories={'defaultShaderList1','defaultTextureList1','defaultRenderUtilityList1','renderPartition'}|set(cmds.ls(type='lightLinker') or []);keep=set()
    for node in candidates:
        if node in defaults or node_edit_reason(node):keep.add(node);continue
        if cmds.nodeType(node)=='shadingEngine' and cmds.sets(node,q=True):keep.add(node);continue
        if any(n not in candidates and n not in inventories for n in cmds.listConnections(node,s=False,d=True) or []):keep.add(node)
    stack=list(keep)
    while stack:
        node=stack.pop()
        for upstream in cmds.listConnections(node,s=True,d=False) or []:
            if upstream in candidates and upstream not in keep:keep.add(upstream);stack.append(upstream)
        for metadata in cmds.listConnections(node,s=False,d=True,type='materialInfo') or []:
            if metadata not in keep:keep.add(metadata);stack.append(metadata)
    unused=sorted(candidates-keep)
    with atomic_undo_group('清理未使用材质网络'):
        if unused:cmds.delete(unused)
    result.changed=unused;result.message=f'工具已删除 {len(unused)} 个未使用材质、贴图、着色组和渲染辅助节点。'
    return result
