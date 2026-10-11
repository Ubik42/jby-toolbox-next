"""Scene-owned joint records and full-precision selected automatic rebinds."""
import json
import math
from ..host.scene import commands,atomic_undo_group,resolve_nodes,node_edit_reason
from ..host.skin_weights import skin_data,validate_weight_plugs
from ..host.skin_workspace import temporary_skin_workspace
from .skin_editing import _rows,_result,_apply_plans,_locked,WeightResult
from .weight_selection import _node

TAG='ubik_maya_tools.rebind_joints.v1'


def _joints(names=None):
    from maya.api import OpenMaya as om
    cmds=commands();names=names.split() if isinstance(names,str) else list(names or cmds.ls(selection=True,long=True,type='joint') or []);result=[]
    for name in names:
        found=resolve_nodes([name])
        if len(found)!=1 or cmds.nodeType(found[0])!='joint':raise ValueError('用户需要填写或选择有效的骨骼。')
        selection=om.MSelectionList();selection.add(found[0])
        if om.MFnDagNode(selection.getDagPath(0)).isInstanced():raise ValueError('重新绑定骨骼不能是实例。')
        result.append(found[0])
    if not result or len(set(result))!=len(result):raise ValueError('骨骼列表需要至少一个骨骼，并且不能重复。')
    return result


def _store(joints):
    cmds=commands();node=_node(TAG)
    if not node:
        node=cmds.createNode('network',name=':ubikRebindJoints',skipSelect=True)
        for attr in ('ubikWeightSelectionTag','data'):cmds.addAttr(node,longName=attr,dataType='string')
        cmds.setAttr(node+'.ubikWeightSelectionTag',TAG,type='string')
    cmds.setAttr(node+'.data',json.dumps(dict(version=1,joints=[dict(uuid=cmds.ls(j,uuid=True)[0],path=j) for j in joints]),ensure_ascii=False),type='string');return node


def hold_rebind_joints(joints=None,nodes=None):
    selected=_joints(joints if joints else nodes);_node(TAG)
    with atomic_undo_group('记录重新绑定骨骼'):node=_store(selected)
    return WeightResult(changed=[node],message=f'工具已记录 {len(selected)} 个骨骼。用户可以选择模型顶点，再执行重新绑定。')


def clear_rebind_joints(nodes=None):
    node=_node(TAG)
    if node:
        with atomic_undo_group('清除重新绑定骨骼记录'):commands().delete(node)
    return WeightResult(changed=[node] if node else [],message='工具已清除重新绑定骨骼记录。')


def _recorded():
    cmds=commands();node=_node(TAG)
    if not node:raise ValueError('用户需要先记录重新绑定骨骼，或者在参数中填写骨骼列表。')
    try:data=json.loads(cmds.getAttr(node+'.data'))
    except (ValueError,TypeError):raise ValueError('重新绑定骨骼记录格式无效。')
    if not isinstance(data,dict) or data.get('version')!=1 or not isinstance(data.get('joints'),list) or not data['joints']:raise ValueError('重新绑定骨骼记录格式无效。')
    names=[]
    for item in data['joints']:
        if not isinstance(item,dict) or not isinstance(item.get('uuid'),str):raise ValueError('重新绑定骨骼记录身份无效。')
        found=cmds.ls(item['uuid'],long=True) or []
        if len(found)!=1 or (cmds.ls(found[0],uuid=True) or [None])[0]!=item['uuid']:raise ValueError('记录的骨骼已删除或无法唯一找到。')
        names.append(found[0])
    return _joints(names)


def _proxies(joints,root):
    """Preserve ancestors, selected joint descendants, and their current matrices."""
    cmds=commands();paths=set(joints)
    for joint in joints:paths.update(cmds.listRelatives(joint,allDescendents=True,fullPath=True,type='joint') or [])
    for path in list(paths):
        parent=cmds.listRelatives(path,parent=True,fullPath=True) or []
        while parent:paths.add(parent[0]);parent=cmds.listRelatives(parent[0],parent=True,fullPath=True) or []
    result={}
    for i,path in enumerate(sorted(paths,key=lambda p:(p.count('|'),p))):
        parent=cmds.listRelatives(path,parent=True,fullPath=True) or []
        proxy=cmds.createNode('joint' if cmds.nodeType(path)=='joint' else 'transform',name=f'node_{i:05d}',parent=result.get(parent[0],root) if parent else root,skipSelect=True)
        matrix=cmds.xform(path,query=True,worldSpace=True,matrix=True)
        if any(not math.isfinite(v) for v in matrix):raise ValueError('骨骼或父级变换包含无效数值。')
        cmds.xform(proxy,worldSpace=True,matrix=matrix);result[path]=cmds.ls(proxy,long=True)[0]
    return result


def _mesh(shape,root,name):
    from maya.api import OpenMaya as om
    cmds=commands();mesh=cmds.createNode('transform',name=name,parent=root,skipSelect=True)
    source_parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    cmds.xform(mesh,worldSpace=True,matrix=cmds.xform(source_parent,query=True,worldSpace=True,matrix=True))
    selection=om.MSelectionList();selection.add(shape);selection.add(mesh)
    copied=om.MFnMesh().copy(selection.getDagPath(0).node(),selection.getDagPath(1).node())
    target=om.MFnDagNode(copied).fullPathName()
    return mesh,target


def _highlight_bookend(highlight):
    from pathlib import Path
    cmds=commands()
    if cmds.about(batch=True):return
    plugin=Path(__file__).resolve().parents[1]/'host/hilite_command.py'
    if not cmds.pluginInfo(str(plugin),query=True,loaded=True):cmds.loadPlugin(str(plugin),quiet=True)
    cmds.ubikPreserveHilite(*highlight)


def _compute(shape,skin,original,joints,vertices,full_weights,maximum):
    from maya.api import OpenMaya as om
    cmds=commands();all_joints=list(dict.fromkeys(original+joints));count=len(original)
    with temporary_skin_workspace(skin,shape,'ubikRebind') as (namespace,root):
        proxies=_proxies(all_joints,root);mesh,target=_mesh(shape,root,':'+namespace+':binding')
        new_skin=cmds.skinCluster([proxies[j] for j in joints],mesh,toSelectedBones=True,name='automatic',maximumInfluences=maximum,normalizeWeights=1,obeyMaxInfluences=True,bindMethod=1)[0]
        fn,path,comp,ordered,weights=skin_data(new_skin,target,vertices);reverse={p:j for j,p in proxies.items()}
        bound=[reverse[p] for p in ordered];rows=[weights[i:i+len(bound)] for i in range(0,len(weights),len(bound))]
        destination,dest_shape=_mesh(shape,root,':'+namespace+':destination')
        dst=cmds.skinCluster([proxies[j] for j in all_joints],destination,toSelectedBones=True,name='destinationSkin',maximumInfluences=cmds.getAttr(skin+'.maxInfluences'),normalizeWeights=0,obeyMaxInfluences=bool(cmds.getAttr(skin+'.maintainMaxInfluences')),skinMethod=cmds.getAttr(skin+'.skinningMethod'),bindMethod=0)[0]
        fn,path,component,ordered,_=skin_data(dst,dest_shape);identities=[reverse[p] for p in ordered];old_index={j:i for i,j in enumerate(original)}
        baseline=[full_weights[v*count+old_index[j]] if j in old_index else 0. for v in range(len(full_weights)//count) for j in identities]
        fn.setWeights(path,component,om.MIntArray(range(len(ordered))),om.MDoubleArray(baseline),False);cmds.setAttr(dst+'.normalizeWeights',cmds.getAttr(skin+'.normalizeWeights'))
        for vertex,row in zip(vertices,rows):cmds.skinPercent(dst,f'{dest_shape}.vtx[{vertex}]',transformValue=[(proxies[j],value) for j,value in zip(bound,row)],zeroRemainingInfluences=True)
        values=skin_data(dst,dest_shape,vertices)[-1]
        if any(not math.isfinite(v) or v<0 for v in values):raise ValueError('自动重新绑定产生了无效权重。')
        return identities,[values[i:i+len(identities)] for i in range(0,len(values),len(identities))]


def rebind_selected_weights(joints=None,max_influences=4,keep_joints=True,add_missing=True,nodes=None):
    from maya.api import OpenMaya as om
    cmds=commands()
    if isinstance(max_influences,bool) or int(max_influences)!=max_influences or not 1<=int(max_influences)<=64:raise ValueError('自动绑定最大影响数需要是 1 到 64 的整数。')
    joints=_joints(joints) if joints else _recorded();record=_node(TAG);plans=_rows(nodes)
    if len(plans)!=1:raise ValueError('用户需要选择一个蒙皮模型或该模型的顶点。')
    shape,vertices,skin,fn,original,rows=plans[0];parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    if any(node_edit_reason(n) for n in (shape,parent,skin)):raise ValueError('目标模型或蒙皮来自引用或已锁定。')
    selection=om.MSelectionList();selection.add(shape)
    if om.MFnDagNode(selection.getDagPath(0)).isInstanced():raise ValueError('重新绑定不支持实例模型。')
    validate_weight_plugs(fn,range(len(original)),len(vertices),vertices)
    paint=fn.findPlug('paintWeights',False)
    if paint.isLocked or paint.isDestination or fn.findPlug('paintTrans',False).isLocked:raise ValueError('目标蒙皮绘制缓存已锁定或带有输入。')
    missing=[j for j in joints if j not in original]
    if missing and not add_missing:raise ValueError('目标蒙皮缺少指定骨骼，用户需要启用新增影响骨骼选项。')
    for joint in missing:
        if node_edit_reason(joint) or (cmds.objExists(joint+'.liw') and (cmds.getAttr(joint+'.liw') or cmds.getAttr(joint+'.liw',lock=True) or cmds.listConnections(joint+'.liw',source=True,destination=False))):raise ValueError('需要新增的影响骨骼来自引用或带有锁定属性。')
    full=skin_data(skin,shape)[-1];identities,computed=_compute(shape,skin,original,joints,vertices,full,int(max_influences));index={j:i for i,j in enumerate(identities)}
    for row,desired in zip(rows,computed):
        for i in _locked(original):
            if abs(row[i]-desired[index[original[i]]])>1e-12:raise ValueError('重新绑定会改变已锁定骨骼的权重，用户需要先解锁。')
            desired[index[original[i]]]=row[i]
    selected=cmds.ls(selection=True,long=True) or [];highlight=cmds.ls(hilite=True,long=True) or []
    with atomic_undo_group('按记录骨骼重新绑定所选顶点',restore_selection=False):
        _highlight_bookend(highlight)
        for joint in missing:cmds.skinCluster(skin,edit=True,addInfluence=joint,weight=0,lockWeights=False)
        fn,path,component,ordered,after_add=skin_data(skin,shape);old_index={j:i for i,j in enumerate(original)};width=len(ordered)
        baseline=[full[v*len(original)+old_index[j]] if j in old_index else 0. for v in range(len(full)//len(original)) for j in ordered]
        desired={v:[row[index[j]] for j in ordered] for v,row in zip(vertices,computed)}
        changed={v for v in range(len(full)//len(original)) if after_add[v*width:(v+1)*width]!=baseline[v*width:(v+1)*width]}
        changed.update(vertices)
        write_plan=_rows([f'{shape}.vtx[{v}]' for v in sorted(changed)])
        _apply_plans('提交局部重新绑定权重',write_plan,lambda row,joints,locks,shape,v:desired.get(v,baseline[v*width:(v+1)*width]),restore_selection=False)
        if keep_joints:_store(joints)
        elif record:cmds.delete(record)
        cmds.select(selected,replace=True) if selected else cmds.select(clear=True)
        _highlight_bookend(highlight)
    result=_result(_rows([f'{shape}.vtx[{v}]' for v in vertices]),changed=True)
    result.message=f'工具已重新绑定 {len(vertices)} 个顶点，使用 {len(joints)} 个骨骼，并新增 {len(missing)} 个蒙皮影响物。';return result
