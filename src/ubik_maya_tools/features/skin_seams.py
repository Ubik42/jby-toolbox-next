"""Persistent seam target lists and atomic native skin transfer."""
import json
from ..host.scene import commands,atomic_undo_group,resolve_nodes
from .skin_presets import source_data,mesh_list,influence_guard,target_guard,reset_target,bind_one,paint_snapshot,finish_paint
from .skin_editing import WeightResult
from .weight_selection import _node
from .skin_rebinding import _highlight_bookend
from .skinning import SkinResult

TAG='ubik_maya_tools.skin_seams.v1'


def _identity(node):return dict(uuid=commands().ls(node,uuid=True)[0],path=node)


def _resolve(item):
    if not isinstance(item,dict) or not isinstance(item.get('uuid'),str):raise ValueError('接缝模型记录格式无效。')
    found=commands().ls(item['uuid'],long=True) or []
    if len(found)!=1 or commands().ls(found[0],uuid=True)[0]!=item['uuid']:raise ValueError('记录的接缝模型已删除或身份无效。')
    return found[0]


def _load():
    record=_node(TAG)
    if not record:raise ValueError('用户需要先记录接缝来源模型。')
    try:data=json.loads(commands().getAttr(record+'.data'))
    except (ValueError,TypeError) as error:raise ValueError('接缝模型记录格式无效。') from error
    if not isinstance(data,dict) or data.get('version')!=1 or not isinstance(data.get('targets'),list):raise ValueError('接缝模型记录格式无效。')
    source,skin,joints=source_data(_resolve(data.get('source')));targets=mesh_list([_resolve(t) for t in data['targets']]) if data['targets'] else []
    if source in targets or len(targets)!=len(data['targets']):raise ValueError('接缝模型记录包含来源模型或重复目标。')
    return record,source,skin,joints,targets


def _store(source,targets):
    cmds=commands();record=_node(TAG)
    if not record:
        record=cmds.createNode('network',name=':ubikSeamMeshes',skipSelect=True)
        for attr in ('ubikWeightSelectionTag','data'):cmds.addAttr(record,longName=attr,dataType='string')
        cmds.setAttr(record+'.ubikWeightSelectionTag',TAG,type='string')
    cmds.setAttr(record+'.data',json.dumps(dict(version=1,source=_identity(source),targets=[_identity(t) for t in targets]),ensure_ascii=False),type='string');return record


def set_seam_source(source='',nodes=None):
    if not source:source=resolve_nodes(nodes)[0]
    source,skin,joints=source_data(source);targets=[]
    if _node(TAG):targets=_load()[-1]
    if source in targets:raise ValueError('接缝来源模型已经在目标列表中，用户需要先移除该条目。')
    with atomic_undo_group('记录接缝来源模型'):_store(source,targets)
    return inspect_seam_targets()


def add_seam_targets(targets=None,nodes=None):
    record,source,skin,joints,previous=_load();added=mesh_list(targets if targets else nodes)
    if source in added:raise ValueError('来源模型不能加入接缝目标列表。')
    result=list(dict.fromkeys(previous+added))
    with atomic_undo_group('添加接缝目标模型'):_store(source,result)
    return inspect_seam_targets()


def remove_seam_targets(targets=None,nodes=None):
    record,source,skin,joints,previous=_load();removed=mesh_list(targets if targets else nodes)
    if any(t not in previous for t in removed):raise ValueError('用户选择的模型不在接缝目标列表中。')
    with atomic_undo_group('移除接缝目标条目'):_store(source,[t for t in previous if t not in removed])
    return inspect_seam_targets()


def clear_seam_targets(clear_source=False,nodes=None):
    record=_node(TAG)
    if record:
        source=_load()[1] if not clear_source else None
        with atomic_undo_group('清除接缝模型记录'):
            if clear_source:commands().delete(record)
            else:_store(source,[])
    return WeightResult(message='工具已清除接缝目标列表。'+('来源记录也已清除。' if clear_source else '工具保留来源记录。'))


def inspect_seam_targets(nodes=None):
    record,source,skin,joints,targets=_load()
    return WeightResult(changed=targets,message=f'接缝来源为 {source}，目标列表包含 {len(targets)} 个模型。')


def make_seam_skin(reset_targets=True,clear_targets=True,nodes=None,delete_source=False,clean_materials=False):
    cmds=commands();record,source,source_skin,joints,targets=_load()
    if not targets:raise ValueError('用户需要先添加接缝目标模型。')
    influence_guard(joints)
    source_history=set(cmds.listHistory(source,pruneDagObjects=True) or [])
    for shape in targets:
        target_guard(shape,reset=reset_targets,allow_skin=True)
        if reset_targets:
            shared=source_history.intersection(cmds.listHistory(shape,pruneDagObjects=True) or [])
            if any('geometryFilter' in (cmds.nodeType(n,inherited=True) or []) for n in shared):raise ValueError('目标模型与来源模型共享变形历史，工具无法删除这段历史。')
    from .skin_cleanup import cleanup_plan,apply_cleanup
    cleanup=cleanup_plan(source,targets,delete_source,record=record)
    result=SkinResult();highlight=cmds.ls(hilite=True,long=True) or []
    selected=cmds.ls(sl=True,long=True) or []
    with atomic_undo_group('批量绑定接缝模型',restore_selection=False):
        painting=paint_snapshot()
        _highlight_bookend(highlight)
        for shape in targets:
            if reset_targets:shape=reset_target(shape)
            parent,skin,created=bind_one(shape,joints,3,.03,0,source_skin,True);result.changed.append(parent);result.clusters[parent]=skin
            if created:result.created.append(skin)
        if clear_targets:_store(source,[])
        cmds.select(selected,replace=True) if selected else cmds.select(clear=True);finish_paint(painting);_highlight_bookend(highlight)
        apply_cleanup(cleanup,clean_materials)
    result.message=f'工具已绑定 {len(result.changed)} 个接缝模型，并完成所选清理。'
    return result
