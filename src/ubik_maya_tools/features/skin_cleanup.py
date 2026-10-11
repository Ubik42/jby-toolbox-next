"""Preflight optional source and LoD hierarchy deletion for skin workflows."""
from ..host.scene import commands,node_edit_reason

def cleanup_plan(source,targets,delete_source=False,roots=(),record=None):
    from maya.api import OpenMaya as om
    from .skinning import skin_cluster
    cmds=commands();parents=[cmds.listRelatives(t,parent=True,fullPath=True)[0] for t in targets];source_parent=cmds.listRelatives(source,parent=True,fullPath=True)[0]
    roots=list(dict.fromkeys(roots));roots=[r for r in roots if not any(r.startswith(other+'|') for other in roots if other!=r)]
    source_delete=bool(delete_source and source not in targets)
    if delete_source and source in targets:raise ValueError('用户正在处理来源模型，因此不能同时删除来源模型。')
    allowed_skins={skin_cluster(t,required=False) for t in targets}
    if source_delete:allowed_skins.add(skin_cluster(source,required=False))
    for root in roots:
        if any(p==root or p.startswith(root+'|') for p in parents+[source_parent]):raise ValueError('待删除骨骼层级包含来源或目标模型。')
        branch=[root]+(cmds.listRelatives(root,allDescendents=True,fullPath=True) or [])
        for node in branch:
            if node_edit_reason(node):raise ValueError('待删除骨骼层级含有锁定或引用节点：'+node)
            selection=om.MSelectionList();selection.add(node)
            if len(om.MDagPath.getAllPathsTo(selection.getDependNode(0)))>1:raise ValueError('待删除骨骼层级含有实例节点：'+node)
            if cmds.nodeType(node)=='joint':
                consumers=set(cmds.listConnections(node,s=False,d=True,type='skinCluster') or [])
                if consumers-allowed_skins:raise ValueError('待删除骨骼仍用于其他蒙皮模型。用户需要保留骨骼，或同时删除来源模型。')
    if source_delete:
        selection=om.MSelectionList();selection.add(source)
        if len(om.MDagPath.getAllPathsTo(selection.getDependNode(0)))>1:raise ValueError('待删除来源模型不能是实例。')
        if cmds.listRelatives(source_parent,children=True,fullPath=True,type='transform'):raise ValueError('待删除来源模型下还有子对象。用户需要先移出这些对象。')
        source_skin=skin_cluster(source)
        if len(cmds.skinCluster(source_skin,q=True,geometry=True) or [])!=1:raise ValueError('待删除来源蒙皮还用于其他模型。')
        for node in [source_parent,source,source_skin]:
            if node_edit_reason(node):raise ValueError('待删除来源模型或蒙皮已锁定或来自引用。')
        if not cmds.about(batch=True) and cmds.contextInfo(cmds.currentCtx(),c=True) in {'artAttr','artAttrSkin'}:
            painting=cmds.artAttrSkinPaintCtx(cmds.currentCtx(),q=True,paintNodeArray=True)
            if isinstance(painting,str) and source_skin in painting.split():raise ValueError('用户需要退出来源模型的权重绘制，再删除来源模型。')
    if (roots or source_delete) and record and node_edit_reason(record):raise ValueError('待清除的工具记录已锁定或来自引用。')
    return roots,source_parent if source_delete else None,record if roots or source_delete else None

def apply_cleanup(plan,unused_materials=False):
    cmds=commands();roots,source,record=plan;deleted=[]
    for node in roots+([source] if source else [])+([record] if record else []):
        if cmds.objExists(node):cmds.delete(node);deleted.append(node)
    if unused_materials:
        from .scene_preparation import clean_unused_materials
        deleted.extend(clean_unused_materials().changed)
    return deleted
