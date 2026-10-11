"""Selected native skin-paint floods in a disposable context, with one Undo."""
import math
import uuid

from ..host.scene import commands,atomic_undo_group,node_edit_reason,resolve_nodes
from ..host.skin_weights import skin_data,validate_weight_plugs
from .skin_editing import _rows,_result,_locked


def _editable_attribute(node,attribute):
    cmds=commands();plug=node+'.'+attribute
    if node_edit_reason(node) or cmds.getAttr(plug,lock=True) or cmds.listConnections(plug,source=True,destination=False):
        raise ValueError('工具需要临时修改的属性已锁定、带有输入或来自引用：'+plug)


def _set_lock(joint,value):
    cmds=commands()
    if bool(cmds.getAttr(joint+'.lockInfluenceWeights'))!=bool(value):cmds.setAttr(joint+'.lockInfluenceWeights',value)


def _compute(shape,skin,joints,weights,blend,vertices,active,locked,iterations,strength,respect_locks):
    from maya.api import OpenMaya as om
    cmds=commands();previous=cmds.currentCtx();old_namespace=cmds.namespaceInfo(currentNamespace=True,absoluteName=True)
    old_selection=cmds.ls(selection=True,long=True) or [];old_hilite=om.MGlobal.getHiliteList();was_modified=cmds.file(query=True,modified=True)
    old_modes={flag:cmds.selectMode(query=True,**{flag:True}) for flag in ('object','component','hierarchical')}
    fn=skin_data(skin,shape)[0];paint=fn.findPlug('paintWeights',False);old_cache=list(om.MFnDoubleArrayData(paint.asMObject()).array())
    old_paint=cmds.listConnections(skin+'.paintTrans',source=True,destination=False,plugs=True) or []
    namespace='ubikSmooth_'+uuid.uuid4().hex;context=namespace+'Context';created_namespace=False
    # Native floods depend on the active paint target during Redo. Only disposable nodes
    # are computed without history; original weights are committed by our MPxCommand.
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        cmds.namespace(add=namespace,parent=':');created_namespace=True;cmds.namespace(setNamespace=':'+namespace)
        root=cmds.createNode('transform',name='workspace',skipSelect=True);cmds.setAttr(root+'.visibility',False)
        proxies=[]
        for i,joint in enumerate(joints):
            proxy=cmds.createNode('joint',name=f'influence_{i:05d}',parent=root,skipSelect=True);cmds.xform(proxy,worldSpace=True,matrix=cmds.xform(joint,query=True,worldSpace=True,matrix=True));proxies.append(cmds.ls(proxy,long=True)[0])
        mesh=cmds.duplicate(shape,name=':'+namespace+':mesh',returnRootsOnly=True)[0];mesh=cmds.parent(mesh,root,absolute=True)[0]
        target=next(s for s in cmds.listRelatives(mesh,shapes=True,fullPath=True,type='mesh') or [] if not cmds.getAttr(s+'.intermediateObject'))
        cluster=cmds.skinCluster(proxies,mesh,toSelectedBones=True,name='skin',normalizeWeights=1,maximumInfluences=cmds.getAttr(skin+'.maxInfluences'),obeyMaxInfluences=bool(cmds.getAttr(skin+'.maintainMaxInfluences')),skinMethod=cmds.getAttr(skin+'.skinningMethod'))[0]
        temp,path,component,ordered,_=skin_data(cluster,target)
        if ordered!=proxies:raise RuntimeError('临时平滑蒙皮的影响物顺序与来源不同。')
        cmds.setAttr(cluster+'.normalizeWeights',0)
        temp.setWeights(path,component,om.MIntArray(range(len(joints))),om.MDoubleArray(weights),False);temp.setBlendWeights(path,component,om.MDoubleArray(blend))
        cmds.setAttr(cluster+'.normalizeWeights',1)
        for i,joint in enumerate(proxies):_set_lock(joint,i not in active)
        cmds.select([f'{target}.vtx[{v}]' for v in vertices],replace=True);cmds.artAttrSkinPaintCtx(context,whichTool='skinWeights');cmds.setToolTo(context)
        for _ in range(iterations):
            for i in active:
                cmds.connectAttr(proxies[i]+'.message',cluster+'.paintTrans',force=True)
                cmds.artAttrSkinPaintCtx(context,edit=True,paintattrselected='skinCluster.'+cluster+'.paintWeights',influence=proxies[i],selectedattroper='smooth',opacity=strength)
                cmds.artAttrSkinPaintCtx(context,edit=True,clear=True)
        for i,joint in enumerate(proxies):_set_lock(joint,bool(respect_locks and i in locked))
        cmds.skinPercent(cluster,[f'{target}.vtx[{v}]' for v in vertices],normalize=True)
        values=skin_data(cluster,target,vertices)[-1]
        if any(not math.isfinite(v) or v<0 for v in values):raise RuntimeError('Maya 原生平滑产生了无效权重。')
        return values
    finally:
        try:
            cmds.select(old_selection,replace=True) if old_selection else cmds.select(clear=True)
            cmds.setToolTo(previous)
        finally:
            try:
                current=cmds.listConnections(skin+'.paintTrans',source=True,destination=False,plugs=True) or []
                if current!=old_paint:
                    for plug in current:cmds.disconnectAttr(plug,skin+'.paintTrans')
                    for plug in old_paint:cmds.connectAttr(plug,skin+'.paintTrans')
                paint.setMObject(om.MFnDoubleArrayData().create(old_cache))
                cmds.namespace(setNamespace=old_namespace)
                if created_namespace:
                    owned=cmds.namespaceInfo(':'+namespace,listOnlyDependencyNodes=True,dagPath=True,recurse=True) or []
                    if owned:cmds.delete(owned)
                    if cmds.namespace(exists=':'+namespace):cmds.namespace(removeNamespace=':'+namespace)
                if cmds.artAttrSkinPaintCtx(context,exists=True):cmds.deleteUI(context)
                for flag,enabled in old_modes.items():
                    if enabled:cmds.selectMode(**{flag:True})
                cmds.select(old_selection,replace=True) if old_selection else cmds.select(clear=True)
            finally:
                cmds.undoInfo(stateWithoutFlush=True)
                cmds.file(modified=was_modified)
                om.MGlobal.setHiliteList(old_hilite)


def smooth_skin_weights(influences=None,iterations=1,strength=1.,respect_locks=False,nodes=None):
    """Use Maya native paint on a current-pose copy and commit selected weights."""
    cmds=commands()
    if cmds.about(batch=True):raise ValueError('原生蒙皮笔刷平滑需要在 Maya 图形会话中执行。')
    if not cmds.undoInfo(query=True,state=True):raise ValueError('用户需要启用 Maya 撤销后再执行原生平滑。')
    if isinstance(iterations,bool) or int(iterations)!=iterations or not 1<=int(iterations)<=100:raise ValueError('平滑次数需要是 1 到 100 的整数。')
    strength=float(strength)
    if not math.isfinite(strength) or not 0<strength<=1:raise ValueError('平滑强度需要大于 0 且不超过 1。')
    plans=_rows(nodes)
    if len(plans)!=1:raise ValueError('用户需要选择一个蒙皮模型或该模型的顶点。')
    shape,vertices,skin,fn,joints,rows=plans[0];parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    if any(node_edit_reason(n) for n in (shape,parent,skin)):raise ValueError('目标模型或蒙皮来自引用或已锁定。')
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(shape)
    if om.MFnDagNode(selection.getDagPath(0)).isInstanced():raise ValueError('原生平滑工具不支持实例模型。')
    validate_weight_plugs(fn,range(len(joints)),len(vertices),vertices)
    names=influences.split() if isinstance(influences,str) else list(influences or [])
    if names:
        resolved=[]
        for name in names:
            found=resolve_nodes([name])
            if len(found)!=1 or found[0] not in joints:raise ValueError('用户填写的平滑骨骼必须唯一，并且属于当前蒙皮。')
            resolved.append(found[0])
        names=resolved
        if len(set(names))!=len(names):raise ValueError('平滑骨骼列表不能重复填写同一个影响物。')
        active=[joints.index(j) for j in names]
    else:
        paths=fn.influenceObjects()
        active=sorted((i for i in range(len(joints)) if any(row[i]>0 for row in rows)),key=lambda i:paths[i].partialPathName())
    locked=_locked(joints)
    if respect_locks:active=[i for i in active if i not in locked]
    if not active:raise ValueError('所选顶点没有可平滑的影响物。')
    if not respect_locks:
        for i in locked:_editable_attribute(joints[i],'lockInfluenceWeights')
    paint=fn.findPlug('paintWeights',False);paint_trans=fn.findPlug('paintTrans',False)
    if paint.isLocked or paint.isDestination or paint_trans.isLocked:raise ValueError('蒙皮绘制缓存已锁定或带有输入。')
    full,path,component,all_joints,weights=skin_data(skin,shape);blend=list(full.getBlendWeights(path,component))
    if any(not math.isfinite(v) or v<0 for v in weights):raise ValueError('来源蒙皮包含无效权重。')
    values=_compute(shape,skin,joints,weights,blend,vertices,active,locked,int(iterations),strength,respect_locks)
    count=len(joints);by_vertex={v:values[i*count:(i+1)*count] for i,v in enumerate(vertices)}
    from .skin_editing import _apply_plans
    with atomic_undo_group('原生笔刷平滑蒙皮权重',restore_selection=False):
        try:
            if not respect_locks:
                for i in locked:_set_lock(joints[i],False)
            result=_apply_plans('写入原生平滑结果',plans,lambda row,joints,locks,shape,v:by_vertex[v],restore_selection=False)
        finally:
            if not respect_locks:
                for i in locked:_set_lock(joints[i],True)
    result=_result(_rows([f'{shape}.vtx[{v}]' for v in vertices]),changed=True)
    result.message=f'工具已对 {len(vertices)} 个顶点和 {len(active)} 个影响物执行 {int(iterations)} 次原生平滑。'
    return result
