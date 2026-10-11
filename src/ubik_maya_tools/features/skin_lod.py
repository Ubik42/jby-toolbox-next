"""Persistent hierarchy mappings and explicit LoD skin weight transfers."""
import json,os,tempfile
from dataclasses import dataclass,field
from pathlib import Path
from ..host.scene import commands,atomic_undo_group,resolve_nodes,node_edit_reason,plug_edit_reason
from ..host.skin_weights import skin_data,validate_weight_plugs,validate_blend_plugs,write_weights
from ..core.weight_edit import normalize
from .weight_selection import _node
from .skin_editing import _rows,_locked,WeightResult
from .skin_rebinding import _joints,_highlight_bookend
from .attachments import surface_shape
from .skinning import skin_cluster

TAG='ubik_maya_tools.skin_lod.v1';FORMAT='ubik_maya_lod_bones'


@dataclass
class LodResult(WeightResult):
    mappings:dict=field(default_factory=dict)


def _identity(node):return dict(uuid=commands().ls(node,uuid=True)[0],path=node)


def _resolve(item,matching='identity'):
    cmds=commands()
    if not isinstance(item,dict) or not isinstance(item.get('uuid'),str) or not isinstance(item.get('path'),str):raise ValueError('LoD 节点记录格式无效。')
    found=cmds.ls(item['uuid'],long=True) or []
    if found and (len(found)!=1 or cmds.ls(found[0],uuid=True)[0]!=item['uuid']):raise ValueError('LoD 节点身份无效。')
    if not found and matching=='name':
        found=cmds.ls(item['path'],long=True) or []
        if not found:found=cmds.ls(item['path'].rsplit('|',1)[-1],long=True) or []
    if len(found)!=1:raise ValueError('记录的 LoD 节点已删除，或者名称无法唯一匹配。')
    return found[0]


def _source(source):
    cmds=commands();shape=surface_shape(source,('mesh',));skin=skin_cluster(shape)
    if len(cmds.skinCluster(skin,q=True,geometry=True) or [])!=1:raise ValueError('LoD 工具要求来源蒙皮只影响一个模型。')
    return shape,skin,skin_data(skin,shape)[3]


def _load():
    node=_node(TAG)
    if not node:raise ValueError('用户需要先记录 LoD 来源模型和骨骼映射。')
    try:data=json.loads(commands().getAttr(node+'.data'))
    except (ValueError,TypeError) as error:raise ValueError('LoD 场景记录格式无效。') from error
    if not isinstance(data,dict) or data.get('version')!=1 or not isinstance(data.get('pairs'),list) or not data['pairs']:raise ValueError('LoD 场景记录格式无效。')
    shape,skin,joints=_source(_resolve(data.get('source')));mapping={}
    for pair in data['pairs']:
        if not isinstance(pair,dict):raise ValueError('LoD 骨骼映射格式无效。')
        root=_resolve(pair.get('root'));receiver=_resolve(pair.get('receiver'))
        if root in mapping:raise ValueError('LoD 映射包含重复骨骼。')
        mapping[root]=receiver
    _validate(mapping,joints)
    return node,shape,skin,joints,mapping


def _validate(mapping,joints):
    if not mapping:raise ValueError('用户需要至少一个 LoD 骨骼映射。')
    _joints(list(mapping));_joints(list(dict.fromkeys(mapping.values())))
    for root,receiver in mapping.items():
        if any(receiver==r or receiver.startswith(r+'|') for r in mapping):raise ValueError('接收骨骼不能位于待移除的骨骼层次中。')


def _store(shape,mapping):
    cmds=commands();node=_node(TAG)
    if not node:
        node=cmds.createNode('network',name=':ubikLodBones',skipSelect=True)
        for attr in ('ubikWeightSelectionTag','data'):cmds.addAttr(node,longName=attr,dataType='string')
        cmds.setAttr(node+'.ubikWeightSelectionTag',TAG,type='string')
    data=dict(version=1,source=_identity(shape),pairs=[dict(root=_identity(root),receiver=_identity(receiver)) for root,receiver in mapping.items()])
    cmds.setAttr(node+'.data',json.dumps(data,ensure_ascii=False),type='string');return node


def add_lod_bones(source='',bones=None,nodes=None):
    cmds=commands();record=_node(TAG)
    if record:
        record,shape,skin,joints,mapping=_load()
        if source and _source(source)[0]!=shape:raise ValueError('用户需要先清除旧映射，再记录其他来源模型。')
    else:
        if not source:raise ValueError('用户需要先载入 LoD 来源模型。')
        shape,skin,joints=_source(source);mapping={}
    roots=_joints(bones if bones else nodes);all_roots=set(mapping)|set(roots)
    for root in roots:
        if root in mapping:continue
        parent=cmds.listRelatives(root,parent=True,fullPath=True) or []
        while parent and (cmds.nodeType(parent[0])!='joint' or any(parent[0]==r or parent[0].startswith(r+'|') for r in all_roots)):parent=cmds.listRelatives(parent[0],parent=True,fullPath=True) or []
        if not parent:raise ValueError('骨骼没有保留的父骨骼，用户需要选择其他移除范围。')
        mapping[root]=parent[0]
    _validate(mapping,joints)
    with atomic_undo_group('添加 LoD 骨骼映射'):_store(shape,mapping)
    return inspect_lod_bones()


def set_lod_receiver(receiver='',bones=None,nodes=None):
    record,shape,skin,joints,mapping=_load();receiver=_joints([receiver])[0];roots=_joints(bones if bones else nodes)
    if any(r not in mapping for r in roots):raise ValueError('用户需要先把这些骨骼加入 LoD 映射。')
    mapping.update({root:receiver for root in roots});_validate(mapping,joints)
    with atomic_undo_group('修改 LoD 接收骨骼'):_store(shape,mapping)
    return inspect_lod_bones()


def remove_lod_bones(bones=None,nodes=None):
    record,shape,skin,joints,mapping=_load();roots=_joints(bones if bones else nodes)
    if any(root not in mapping for root in roots):raise ValueError('用户选择的骨骼不在 LoD 映射中。')
    for root in roots:del mapping[root]
    with atomic_undo_group('移除 LoD 骨骼映射'):
        if mapping:_store(shape,mapping)
        else:commands().delete(record)
    return inspect_lod_bones() if mapping else WeightResult(changed=roots,message='工具已移除全部 LoD 骨骼映射。')


def clear_lod_bones(nodes=None):
    record=_node(TAG)
    if record:
        with atomic_undo_group('清除 LoD 骨骼映射'):commands().delete(record)
    return WeightResult(changed=[record] if record else [],message='工具已清除 LoD 来源和骨骼映射。')


def inspect_lod_bones(nodes=None):
    record,shape,skin,joints,mapping=_load();result=LodResult(message=f'LoD 来源为 {shape}，共有 {len(mapping)} 项映射。工具会处理整个模型。')
    for root,receiver in mapping.items():result.mappings[root]=dict(receiver=receiver,descendants=sum(j.startswith(root+'|') for j in joints))
    return result


def save_lod_bones(path='',overwrite=False,nodes=None):
    record,shape,skin,joints,mapping=_load();destination=Path(path).expanduser().resolve()
    if not str(path).strip() or not destination.parent.is_dir() or destination.is_dir():raise ValueError('用户需要填写有效的 LoD 保存路径。')
    if destination.exists() and not overwrite:raise ValueError('LoD 文件已存在，用户需要选择新路径或允许覆盖。')
    data=json.loads(commands().getAttr(record+'.data'));data['format']=FORMAT;temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=destination.parent,prefix='.ubik_lod_',suffix='.tmp',delete=False) as stream:
            temporary=Path(stream.name);stream.write(json.dumps(data,ensure_ascii=False,indent=2));stream.flush();os.fsync(stream.fileno())
        if overwrite:os.replace(temporary,destination)
        else:os.link(temporary,destination);temporary.unlink()
    finally:
        if temporary and temporary.exists():temporary.unlink()
    return WeightResult(message=f'工具已保存 {len(mapping)} 项 LoD 映射到 {destination}。')


def load_lod_bones(path='',source='',matching='identity',nodes=None):
    if matching not in {'identity','name'}:raise ValueError('LoD 节点匹配方式无效。')
    file=Path(path).expanduser()
    if not str(path).strip() or not file.is_file() or file.stat().st_size>1048576:raise ValueError('用户需要选择不超过 1 MiB 的 LoD 映射文件。')
    raw=file.read_bytes()
    if raw.removeprefix(b'\xef\xbb\xbf').lstrip().startswith(b'{'):
        data=json.loads(raw.decode('utf-8-sig'))
        if not isinstance(data,dict) or data.get('format')!=FORMAT or data.get('version')!=1 or not isinstance(data.get('pairs'),list) or not 1<=len(data['pairs'])<=512:raise ValueError('LoD JSON 映射格式无效。')
        shape,skin,joints=_source(source or _resolve(data.get('source'),matching));mapping={}
        for pair in data['pairs']:
            if not isinstance(pair,dict):raise ValueError('LoD 映射格式无效。')
            root=_resolve(pair.get('root'),matching);receiver=_resolve(pair.get('receiver'),matching)
            if root in mapping:raise ValueError('LoD 映射包含重复骨骼。')
            mapping[root]=receiver
    else:
        from ..core.bone_list import read_legacy_bone_list
        if not source:raise ValueError('载入旧 BoneList 文件时，用户需要指定来源模型。')
        shape,skin,joints=_source(source);mapping={_joints([root])[0]:_joints([receiver])[0] for root,receiver in read_legacy_bone_list(raw).items()}
    _validate(mapping,joints);_node(TAG)
    with atomic_undo_group('载入 LoD 骨骼映射'):_store(shape,mapping)
    return inspect_lod_bones()


def _destinations(joints,mapping):
    result={}
    for joint in joints:
        roots=[r for r in mapping if joint==r or joint.startswith(r+'|')]
        if roots:result[joint]=mapping[max(roots,key=len)]
    return result


def _paint_bookend(phase,skin,shape,joint,context):
    cmds=commands();plugin=Path(__file__).resolve().parents[1]/'host/lod_paint_command.py'
    if not cmds.pluginInfo(str(plugin),q=True,loaded=True):cmds.loadPlugin(str(plugin),quiet=True)
    cmds.ubikLodPaintState(phase,cmds.ls(skin,uuid=True)[0],cmds.ls(shape,uuid=True)[0],context,cmds.ls(joint,uuid=True)[0])


def apply_lod_weights(target='',remove_unused=True,nodes=None,delete_bones=False,delete_source=False,clean_materials=False):
    from maya.api import OpenMaya as om
    cmds=commands();record,source,source_skin,source_joints,mapping=_load();shape=surface_shape(target,('mesh',)) if target else source;parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];skin=skin_cluster(shape,required=False)
    s=om.MSelectionList();s.add(shape)
    if om.MFnDagNode(s.getDagPath(0)).isInstanced():raise ValueError('LoD 目标模型不能是实例。')
    if any(node_edit_reason(n) for n in (shape,parent)+( (skin,) if skin else ())):raise ValueError('LoD 目标模型或蒙皮已锁定或来自引用。')
    if skin:
        if len(cmds.skinCluster(skin,q=True,geometry=True) or [])!=1:raise ValueError('LoD 目标蒙皮需要只影响一个模型。')
        fn,path,comp,joints,values=skin_data(skin,shape);validate_weight_plugs(fn,range(len(joints)),len(values)//len(joints))
        original_joints=list(joints);original_values=list(values)
        original_blend=list(fn.getBlendWeights(path,comp))
        if shape!=source:validate_blend_plugs(fn,range(len(values)//len(joints)))
        if _locked(joints):raise ValueError('目标蒙皮含有已锁定影响骨骼，用户需要先解锁。')
        if fn.findPlug('paintWeights',False).isLocked or fn.findPlug('paintWeights',False).isDestination or fn.findPlug('paintTrans',False).isLocked:raise ValueError('目标蒙皮绘制缓存已锁定或带有输入。')
    required=list(dict.fromkeys(source_joints+list(mapping.values())))
    for joint in required:
        if node_edit_reason(joint) or (cmds.objExists(joint+'.liw') and (cmds.getAttr(joint+'.liw') or plug_edit_reason(joint+'.liw'))):raise ValueError('LoD 影响骨骼已锁定、来自引用或带有输入。')
    from .skin_cleanup import cleanup_plan,apply_cleanup
    cleanup=cleanup_plan(source,[shape],delete_source,list(mapping) if delete_bones else [],record)
    highlight=cmds.ls(hilite=True,long=True) or [];selected=cmds.ls(sl=True,long=True) or []
    painted=cmds.ls(cmds.listConnections(skin+'.paintTrans',s=True,d=False) or [],long=True) if skin and not cmds.about(batch=True) else []
    context=cmds.currentCtx() if painted else None
    with atomic_undo_group('按骨骼映射生成 LoD 蒙皮',restore_selection=False):
        if painted:_paint_bookend('begin',skin,shape,painted[0],context)
        _highlight_bookend(highlight)
        if skin and shape!=source:write_weights(skin,shape,original_values,blend_weights=original_blend)
        if not skin:skin=cmds.skinCluster(source_joints,parent,toSelectedBones=True,maximumInfluences=3,normalizeWeights=1,obeyMaxInfluences=True,skinMethod=cmds.getAttr(source_skin+'.skinningMethod'))[0]
        existing=skin_data(skin,shape)[3]
        for joint in required:
            if joint not in existing:cmds.skinCluster(skin,e=True,addInfluence=joint,weight=0,lockWeights=False)
        if shape!=source:
            cmds.copySkinWeights(sourceSkin=source_skin,destinationSkin=skin,noMirror=True,influenceAssociation='name');cmds.skinPercent(skin,shape,pruneWeights=.04,normalize=True)
        fn,path,comp,joints,values=skin_data(skin,shape);destinations=_destinations(joints,mapping);index={j:i for i,j in enumerate(joints)};output=[]
        if shape==source:
            original_index={j:i for i,j in enumerate(original_joints)}
            values=[original_values[v*len(original_joints)+original_index[j]] if j in original_index else 0. for v in range(len(original_values)//len(original_joints)) for j in joints]
        for v in range(len(values)//len(joints)):
            row=values[v*len(joints):(v+1)*len(joints)];result=list(row)
            for joint,receiver in destinations.items():result[index[receiver]]+=row[index[joint]];result[index[joint]]=0.
            output.extend(normalize(result,set()))
        write_weights(skin,shape,output,blend_weights=list(fn.getBlendWeights(path,comp)) if shape!=source else None)
        if remove_unused:
            zeros=[j for i,j in enumerate(joints) if all(value==0. for value in output[i::len(joints)])]
            for joint in zeros:cmds.skinCluster(skin,e=True,removeInfluence=joint)
        if painted:
            surviving=skin_data(skin,shape)[3];joint=destinations.get(painted[0],painted[0])
            if joint not in surviving:joint=surviving[0]
            _paint_bookend('end',skin,shape,joint,context)
        cmds.select(selected,replace=True) if selected else cmds.select(clear=True);_highlight_bookend(highlight)
        apply_cleanup(cleanup,clean_materials)
    return WeightResult(changed=[parent],message=f'工具已转移 {len(destinations)} 个影响骨骼的权重，目标为 {parent}。工具已完成所选清理。')
