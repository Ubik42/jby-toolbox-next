"""Owned live mesh overlays with reversible original display overrides."""
import json,math
from pathlib import Path
from ..host.scene import commands,atomic_undo_group,node_edit_reason,plug_edit_reason
from ..host.skin_weights import skin_data
from .skin_editing import _rows,WeightResult

TAG='ubik_maya_tools.weight_color_proxy.v1'


def _target(nodes=None):
    from maya.api import OpenMaya as om
    plans=_rows(nodes)
    if len(plans)!=1:raise ValueError('用户需要选择一个蒙皮模型或该模型的顶点。')
    shape=plans[0][0];skin=plans[0][2];cmds=commands();parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    selection=om.MSelectionList();selection.add(shape)
    if om.MFnDagNode(selection.getDagPath(0)).isInstanced():raise ValueError('权重颜色代理不支持实例模型。')
    for plug in (shape+'.overrideEnabled',shape+'.overrideShading'):
        if plug_edit_reason(plug):raise ValueError('原模型的显示属性来自引用、已锁定或带有输入。')
    return shape,skin,parent


def _identity(name):return commands().ls(name,uuid=True)[0]


def _records(source=None):
    cmds=commands();result=[]
    for record in cmds.ls(type='network',long=True) or []:
        if not cmds.objExists(record+'.ubikWeightColorTag') or cmds.getAttr(record+'.ubikWeightColorTag')!=TAG:continue
        try:data=json.loads(cmds.getAttr(record+'.data'))
        except (ValueError,TypeError):raise ValueError('权重颜色代理记录格式无效。')
        if not isinstance(data,dict) or data.get('version')!=1:raise ValueError('权重颜色代理记录格式无效。')
        if source is None or data.get('source')==source:result.append((record,data))
    if source and len(result)>1:raise ValueError('同一模型存在重复的颜色代理记录。')
    return result


def _owned(record,data):
    cmds=commands();result=[]
    if node_edit_reason(record) or plug_edit_reason(record+'.data'):raise ValueError('颜色代理记录已锁定或来自引用。')
    for identity in data.get('owned',[]):
        found=cmds.ls(identity,long=True) or []
        if len(found)!=1 or _identity(found[0])!=identity:raise ValueError('颜色代理节点已删除，记录无法完整恢复。')
        node=found[0]
        if node_edit_reason(node) or not cmds.objExists(node+'.ubikWeightColorTag') or cmds.getAttr(node+'.ubikWeightColorTag')!=TAG:raise ValueError('颜色代理节点身份无效或已锁定。')
        result.append(node)
    if len(result)!=3 or sorted(cmds.nodeType(n) for n in result)!=['mesh','transform','ubikWeightColorProxy']:raise ValueError('颜色代理节点记录不完整。')
    transform=next(n for n in result if cmds.nodeType(n)=='transform')
    if set(cmds.listRelatives(transform,allDescendents=True,fullPath=True) or [])!={n for n in result if cmds.nodeType(n)=='mesh'}:raise ValueError('颜色代理下包含其他对象，用户需要先移出这些对象。')
    for node in result:
        for target in cmds.listConnections(node,source=False,destination=True) or []:
            if _identity(target) not in data['owned'] and target!='initialShadingGroup':raise ValueError('颜色代理连接了其他对象，用户需要先解除这些连接。')
    return result


def _influence(skin,shape,influence):
    cmds=commands();fn,path,component,joints,values=skin_data(skin,shape)
    found=cmds.ls(influence,long=True) or []
    if len(found)!=1 or found[0] not in joints:raise ValueError('用户需要填写目标蒙皮中的一个影响骨骼。')
    logical=fn.indexForInfluenceObject(fn.influenceObjects()[joints.index(found[0])]);return found[0],logical,len(values)//len(joints)


def _connect(node,skin,index,count):
    cmds=commands();joint=(cmds.listConnections(f'{skin}.matrix[{index}]',source=True,destination=False) or [None])[0]
    if not joint:raise ValueError('目标影响骨骼的蒙皮连接无效。')
    for attr,source in (('sourceSkin',skin+'.message'),('sourceInfluence',joint+'.message')):
        target=node+'.'+attr
        if cmds.getAttr(target,lock=True):raise ValueError('颜色代理来源属性已锁定。')
        cmds.connectAttr(source,target,force=True)


def create_weight_color_proxy(influence,normal_offset=-.03,nodes=None):
    cmds=commands();shape,skin,parent=_target(nodes);joint,index,count=_influence(skin,shape,influence)
    if not math.isfinite(normal_offset):raise ValueError('法线偏移需要是有限数值。')
    if _records(_identity(shape)):raise ValueError('模型已经有颜色代理，用户可以使用更新或清除工具。')
    plugin=Path(__file__).resolve().parents[1]/'host/weight_color_node.py'
    if not cmds.pluginInfo(str(plugin),query=True,loaded=True):cmds.loadPlugin(str(plugin),quiet=True)
    with atomic_undo_group('创建蒙皮权重颜色代理'):
        transform=cmds.createNode('transform',name=':ubikWeightColorProxy',skipSelect=True);proxy=cmds.createNode('mesh',name='weightColorShape',parent=transform,skipSelect=True);node=cmds.createNode('ubikWeightColorProxy',name=':ubikWeightColorCompute',skipSelect=True)
        for owned in (transform,proxy,node):cmds.addAttr(owned,longName='ubikWeightColorTag',dataType='string');cmds.setAttr(owned+'.ubikWeightColorTag',TAG,type='string')
        cmds.connectAttr(parent+'.worldMatrix[0]',transform+'.offsetParentMatrix');cmds.connectAttr(shape+'.outMesh',node+'.inputMesh');cmds.setAttr(node+'.normalOffset',normal_offset);_connect(node,skin,index,count);cmds.connectAttr(node+'.outputMesh',proxy+'.inMesh')
        cmds.setAttr(proxy+'.overrideEnabled',True);cmds.setAttr(proxy+'.overrideDisplayType',2);cmds.polyOptions(proxy,colorShadedDisplay=True,colorMaterialChannel='ambientDiffuse',materialBlend='overwrite');cmds.sets(proxy,edit=True,forceElement='initialShadingGroup')
        record=cmds.createNode('network',name=':ubikWeightColorRecord',skipSelect=True)
        for attr in ('ubikWeightColorTag','data'):cmds.addAttr(record,longName=attr,dataType='string')
        cmds.setAttr(record+'.ubikWeightColorTag',TAG,type='string');data=dict(version=1,source=_identity(shape),skin=_identity(skin),influence=_identity(joint),owned=[_identity(n) for n in (transform,proxy,node)],display={a:cmds.getAttr(shape+'.'+a) for a in ('overrideEnabled','overrideShading')})
        cmds.setAttr(record+'.data',json.dumps(data),type='string');cmds.setAttr(shape+'.overrideEnabled',True);cmds.setAttr(shape+'.overrideShading',False)
    return WeightResult(changed=[cmds.ls(transform,long=True)[0]],message=f'工具已创建 {count} 个顶点的权重颜色代理。模型变形和该骨骼的权重修改会更新显示。')


def update_weight_color_proxy(influence,normal_offset=-.03,nodes=None):
    cmds=commands();shape,skin,parent=_target(nodes);joint,index,count=_influence(skin,shape,influence);records=_records(_identity(shape))
    if not records:raise ValueError('用户需要先为这个模型创建权重颜色代理。')
    if not math.isfinite(normal_offset):raise ValueError('法线偏移需要是有限数值。')
    record,data=records[0];owned=_owned(record,data);node=next(n for n in owned if cmds.nodeType(n)=='ubikWeightColorProxy')
    if plug_edit_reason(node+'.normalOffset'):raise ValueError('颜色代理偏移属性已锁定或带有输入。')
    with atomic_undo_group('更新权重颜色代理骨骼'):
        _connect(node,skin,index,count);cmds.setAttr(node+'.normalOffset',normal_offset);data['skin']=_identity(skin);data['influence']=_identity(joint);cmds.setAttr(record+'.data',json.dumps(data),type='string')
    return WeightResult(changed=owned,message='工具已更新颜色代理的显示骨骼和法线偏移。')


def clear_weight_color_proxy(nodes=None,all_proxies=False):
    records=_records() if all_proxies else _records(_identity(_target(nodes)[0]))
    return _clear_records(records)


def _clear_records(records):
    cmds=commands();plans=[]
    for record,data in records:
        owned=_owned(record,data);found=cmds.ls(data.get('source',''),long=True) or []
        if len(found)>1 or (found and _identity(found[0])!=data['source']):raise ValueError('颜色代理原模型身份无效。')
        shape=found[0] if found else None
        for attr in ('overrideEnabled','overrideShading'):
            if set(data.get('display',{}))!={'overrideEnabled','overrideShading'} or (shape and plug_edit_reason(shape+'.'+attr)):raise ValueError('原模型显示记录无效，或者显示属性无法修改。')
        plans.append((record,data,owned,shape))
    with atomic_undo_group('清除权重颜色代理'):
        for record,data,owned,shape in plans:
            if shape:
                for attr,value in data['display'].items():cmds.setAttr(shape+'.'+attr,value)
            cmds.delete(owned+[record])
    return WeightResult(changed=[p[3] for p in plans if p[3]],message=f'工具已清除 {len(plans)} 个颜色代理，并恢复仍存在的原模型显示设置。')
