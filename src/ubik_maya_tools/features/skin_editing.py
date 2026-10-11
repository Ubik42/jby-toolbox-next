"""Selected-vertex weight workflows with full precision and atomic undo."""
from dataclasses import dataclass,field
import json
import math
import re

from ..core.weight_edit import number,normalize
from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from ..host.skin_weights import skin_data,validate_weight_plugs,validate_blend_plugs,write_weights
from .attachments import surface_shape
from .skinning import skin_cluster

CLIP_TAG='ubik_maya_tools.skin_weight_clipboard.v1'


@dataclass
class WeightResult(OperationResult):
    weights: dict=field(default_factory=dict)
    message: str=''


def _targets(nodes=None):
    cmds=commands(); selection=nodes if nodes is not None else cmds.ls(selection=True,long=True,flatten=True)
    if isinstance(selection,str): selection=[selection]
    if not selection: raise ValueError('用户需要选择蒙皮模型或模型顶点。')
    targets={}
    expanded=[]
    for item in selection: expanded.extend(cmds.ls(item,long=True,flatten=True) or [item])
    for item in expanded:
        match=re.fullmatch(r'(.+)\.vtx\[(\d+)\]',item)
        if '.' in item and not match: raise ValueError('工具接受模型或顶点选择，请先转换边和面选择。')
        shape=surface_shape(match[1] if match else item,('mesh',))
        from maya.api import OpenMaya as om
        s=om.MSelectionList();s.add(shape); count=om.MFnMesh(s.getDagPath(0)).numVertices
        vertices=[int(match[2])] if match else list(range(count))
        if any(v<0 or v>=count for v in vertices): raise ValueError('所选顶点编号超出模型范围。')
        targets.setdefault(shape,set()).update(vertices)
    return [(shape,sorted(vertices),skin_cluster(shape)) for shape,vertices in targets.items()]


def _rows(nodes=None):
    result=[]
    for shape,vertices,skin in _targets(nodes):
        fn,path,component,joints,values=skin_data(skin,shape,vertices)
        count=len(joints)
        result.append((shape,vertices,skin,fn,joints,[values[i:i+count] for i in range(0,len(values),count)]))
    return result


def _locked(joints):
    cmds=commands()
    return {i for i,joint in enumerate(joints) if cmds.objExists(joint+'.lockInfluenceWeights') and cmds.getAttr(joint+'.lockInfluenceWeights')}


def _result(plans,message='',changed=False):
    result=WeightResult(message=message)
    for shape,vertices,skin,fn,joints,rows in plans:
        locks=_locked(joints)
        for vertex,row in zip(vertices,rows):
            name=f'{shape}.vtx[{vertex}]'
            result.weights[name]=dict(influences=dict(zip(joints,row)),locked=[joints[i] for i in sorted(locks)],total=sum(row),count=sum(v>0 for v in row))
            if changed: result.changed.append(name)
    return result


def inspect_weights(nodes=None,positive_only=False,influences=None,name_filter=''):
    result=_result(_rows(nodes),'工具已读取每个顶点的完整权重。')
    wanted=set(resolve_nodes(influences)) if influences else set()
    available={j for data in result.weights.values() for j in data['influences']}
    if wanted-available:raise ValueError('用户指定的对象不在所选模型的影响列表中。')
    query=str(name_filter).casefold()
    for data in result.weights.values():
        data['influences']={j:w for j,w in data['influences'].items() if (not wanted or j in wanted) and (not query or query in j.casefold()) and (not positive_only or w>0.)}
        data['locked']=[j for j in data['locked'] if j in data['influences']]
    if positive_only or wanted or query:result.message='工具已筛选显示的影响对象。顶点总和与非零影响数仍按完整权重计算，场景数据保持原值。'
    return result


def _edit(label,transform,nodes=None):
    return _apply_plans(label,_rows(nodes),lambda row,joints,locks,shape,vertex:transform(row,joints,locks))


def _apply_plans(label,plans,transform,blend_weights=None,restore_selection=True):
    cmds=commands()
    for shape,vertices,skin,fn,joints,rows in plans:
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        if any(node_edit_reason(n) for n in (shape,parent,skin)):
            raise ValueError('目标模型或蒙皮来自引用或已锁定。')
        from maya.api import OpenMaya as om
        selection=om.MSelectionList();selection.add(shape)
        if om.MFnDagNode(selection.getDagPath(0)).isInstanced():
            raise ValueError('工具不支持实例模型的权重写入。')
        locks=_locked(joints)
        for i,row in enumerate(rows):
            updated=transform(list(row),joints,locks,shape,vertices[i])
            if len(updated)!=len(row): raise ValueError('权重列数不匹配。')
            if any(not math.isfinite(v) or v<0 for v in updated): raise ValueError('权重含有负数或无效数值。')
            for column,(before,after) in enumerate(zip(row,updated)):
                if before!=after:
                    if column in locks: raise ValueError('用户需要先解除目标骨骼的权重锁定。')
            rows[i]=updated
        validate_weight_plugs(fn,range(len(joints)),len(vertices),vertices)
        if blend_weights is not None:validate_blend_plugs(fn,vertices)
    with atomic_undo_group(label,restore_selection=restore_selection):
        for shape,vertices,skin,fn,joints,rows in plans:
            if blend_weights is None:write_weights(skin,shape,[v for row in rows for v in row],vertices)
            else:write_weights(skin,shape,[v for row in rows for v in row],vertices,blend_weights[shape])
    return _result(plans,'工具已写入所选顶点，其他顶点保持原值。',True)


def _index(joint,joints):
    names=resolve_nodes([joint]) if joint else []
    if len(names)!=1 or names[0] not in joints: raise ValueError('用户需要指定当前蒙皮的一个影响骨骼。')
    return joints.index(names[0])


def set_weight(joint='',value=.35,mode='set',nodes=None):
    value=number(value)
    if mode not in {'set','add','subtract'}: raise ValueError('权重设置方式无效。')
    def edit(row,joints,locked):
        i=_index(joint,joints)
        row[i]=value if mode=='set' else min(1.,max(0.,row[i]+(value if mode=='add' else -value)))
        return row
    return _edit('设置顶点权重',edit,nodes)


def normalize_weights(nodes=None):
    return _edit('归一化顶点权重',lambda row,joints,locked:normalize(row,locked),nodes)


def prune_weights(threshold=.04,nodes=None):
    threshold=number(threshold)
    def edit(row,joints,locked):
        row=[0. if i not in locked and v<threshold else v for i,v in enumerate(row)]
        return normalize(row,locked)
    return _edit('裁剪顶点权重',edit,nodes)


def swap_weights(first='',second='',normalized=True,nodes=None):
    def edit(row,joints,locked):
        a,b=_index(first,joints),_index(second,joints)
        if a==b: raise ValueError('用户需要指定两个不同的影响骨骼。')
        if a in locked or b in locked: raise ValueError('交换骨骼的权重已经锁定。')
        row[a],row[b]=row[b],row[a]
        return normalize(row,locked) if normalized else row
    return _edit('交换骨骼权重',edit,nodes)


def _clipboard():
    cmds=commands(); found=[]
    for node in cmds.ls(type='network') or []:
        if cmds.objExists(node+'.ubikWeightClipTag') and cmds.getAttr(node+'.ubikWeightClipTag')==CLIP_TAG: found.append(node)
    if len(found)>1: raise ValueError('场景含有多个权重剪贴板，用户需要保留一个剪贴板。')
    return found[0] if found else None


def copy_vertex_weights(nodes=None):
    cmds=commands();plans=_rows(nodes)
    if sum(len(p[1]) for p in plans)!=1: raise ValueError('用户需要只选择一个来源顶点。')
    shape,vertices,skin,fn,joints,rows=plans[0]
    data=dict(version=1,source=f'{shape}.vtx[{vertices[0]}]',influences=[dict(uuid=cmds.ls(j,uuid=True)[0],path=j,weight=v) for j,v in zip(joints,rows[0])])
    clip=_clipboard()
    if clip and (node_edit_reason(clip) or not cmds.getAttr(clip+'.data',settable=True)):
        raise ValueError('场景权重剪贴板来自引用或已锁定。')
    with atomic_undo_group('复制顶点权重'):
        if not clip:
            clip=cmds.createNode('network',name=':ubikWeightClipboard',skipSelect=True)
            for attr in ('ubikWeightClipTag','data'):cmds.addAttr(clip,longName=attr,dataType='string')
            cmds.setAttr(clip+'.ubikWeightClipTag',CLIP_TAG,type='string')
        cmds.setAttr(clip+'.data',json.dumps(data,ensure_ascii=False,allow_nan=False),type='string')
    return _result(plans,'工具已把一个顶点的完整权重保存到当前场景的剪贴板。')


def paste_vertex_weights(normalized=False,nodes=None):
    cmds=commands();clip=_clipboard()
    if not clip: raise ValueError('当前场景没有权重剪贴板，用户需要先复制一个顶点。')
    data=json.loads(cmds.getAttr(clip+'.data'))
    if data.get('version')!=1 or not isinstance(data.get('influences'),list): raise ValueError('权重剪贴板格式无效。')
    entries=data['influences']
    if len({e['uuid'] for e in entries})!=len(entries): raise ValueError('权重剪贴板含有重复骨骼。')
    weights={e['uuid']:number(e['weight'],0.,1e10) for e in entries}
    def edit(row,joints,locked):
        ids=[cmds.ls(j,uuid=True)[0] for j in joints]
        if any(v>0 and uid not in ids for uid,v in weights.items()):
            raise ValueError('目标蒙皮缺少剪贴板中的非零权重骨骼，用户需要先添加这些影响骨骼。')
        updated=[weights.get(uid,0.) for uid in ids]
        if any(abs(updated[i]-row[i])>1e-12 for i in locked): raise ValueError('剪贴板会改变锁定骨骼的权重。')
        for i in locked:updated[i]=row[i]
        return normalize(updated,locked) if normalized else updated
    return _edit('粘贴顶点权重',edit,nodes)


def check_influence_count(maximum=4,nodes=None):
    if isinstance(maximum,bool) or int(maximum)!=maximum or maximum<1: raise ValueError('最大影响骨骼数必须为正整数。')
    plans=_rows(nodes);result=_result(plans)
    excess=[v for v,data in result.weights.items() if data['count']>maximum]
    result.message=f'工具已检查 {len(result.weights)} 个顶点，其中 {len(excess)} 个顶点超过 {maximum} 个影响骨骼。'
    result.skipped={v:'影响骨骼数超过限制。' for v in excess}
    if excess:
        with atomic_undo_group('记录超限权重顶点'):
            node=commands().sets(excess,name=':ubikOverInfluenceVertices')
        result.changed.append(node)
    return result
