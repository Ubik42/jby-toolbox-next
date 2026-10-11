"""Independent native expression arithmetic and snapshot-based reversion."""
import math
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group
from .target_symmetry import SymmetryResult,_mesh,_points,_topology,_map,_targets,_write
from .deformer_rigs import _role,_link

def _reference(base):
    if not base:return _map('')[1]
    node=resolve_nodes([base])[0]
    return _map(node)[1] if commands().nodeType(node)=='network' else _mesh(node)[0]

def _matching(reference,node):
    shape=_mesh(node)[0]
    if _topology(shape)!=_topology(reference):raise ValueError('模型的顶点编号和多边形连接关系应与基础模型一致。')
    return shape

def _combine(operation,base,source,target):
    reference=_reference(base);cmds=commands()
    if not source or not target:
        selection=resolve_nodes()
        if len(selection)!=2:raise ValueError('请先选择来源模型，再选择目标模型，或载入这两个模型。')
        source=source or selection[0];target=target or selection[1]
    source=_matching(reference,source);target=_matching(reference,target)
    if len({reference,source,target})!=3:raise ValueError('基础、来源与目标应为三个独立模型。')
    from .deformer_rigs import _editable
    _editable(target);base_points=_points(reference,'object');source_points=_points(source,'object');target_points=_points(target,'object')
    plans=[]
    for b,s,t in zip(base_points,source_points,target_points):
        plans.append(s if operation=='copy' else tuple(v+(1 if operation=='add' else -1)*(u-r) for r,u,v in zip(b,s,t)))
    result=SymmetryResult()
    with atomic_undo_group('复制目标形态' if operation=='copy' else '相加目标形态' if operation=='add' else '相减目标形态'):
        for i,p in enumerate(plans):_write(target,i,p,'object');result.vertices.append(target+f'.vtx[{i}]')
    result.changed=result.vertices[:];return result

def copy_target_shape(base='',source='',target=''):return _combine('copy',base,source,target)
def add_target_shape(base='',source='',target=''):return _combine('add',base,source,target)
def subtract_target_shape(base='',source='',target=''):return _combine('subtract',base,source,target)

def configure_revert_base(base='',alternate='',clear=False):
    cmds=commands();meta,reference,data=_map(base)
    if node_edit_reason(meta):raise ValueError('对称记录来自引用或已锁定。')
    shape=_matching(reference,alternate) if alternate and not clear else None
    if not clear and shape is None:raise ValueError('请载入替代恢复模型，或勾选恢复原基础模型。')
    if shape==reference:shape=None
    with atomic_undo_group('设置目标恢复基础模型'):
        if not cmds.attributeQuery('revertBase',node=meta,exists=True):cmds.addAttr(meta,longName='revertBase',attributeType='message')
        for plug in cmds.listConnections(meta+'.revertBase',s=True,d=False,plugs=True) or []:cmds.disconnectAttr(plug,meta+'.revertBase')
        if shape:cmds.connectAttr(shape+'.message',meta+'.revertBase',force=True)
    return SymmetryResult(metadata=[meta],changed=[meta])

def revert_reference(meta,reference):
    cmds=commands()
    shapes=_role(meta,'revertBase') if cmds.attributeQuery('revertBase',node=meta,exists=True) else []
    if not shapes:return reference
    return _matching(reference,shapes[0])

@dataclass
class RevertPlan:
    metadata:str
    reference:str
    reference_points:list
    topology:list
    selected:tuple
    points:dict
    indices:dict
    latest:dict=field(default_factory=dict)

@dataclass
class RevertResult(SymmetryResult):
    plan:RevertPlan|None=None

def _same(a,b):return len(a)==len(b) and all(max(abs(x-y) for x,y in zip(p,q))<1e-7 for p,q in zip(a,b))

def revert_target(base='',retention=0.,items=None,plan=None):
    """Retention 1 preserves the initial target; 0 restores the reference."""
    if not math.isfinite(retention) or not -.5<=retention<=1.5:raise ValueError('保留比例应在 -0.5 到 1.5 之间。')
    cmds=commands();meta,original,data=_map(base);reference=revert_reference(meta,original);targets=_targets(items,data,writing=True)
    if reference in targets or original in targets:raise ValueError('请选择独立目标模型，避免修改恢复基础。')
    selected=tuple((k,tuple(sorted(v))) for k,v in targets.items());reference_points=_points(reference,'object')
    if plan:
        if meta!=plan.metadata or reference!=plan.reference or selected!=plan.selected or not _same(reference_points,plan.reference_points):raise ValueError('来源或选择已改变，请重新开始比例调整。')
        for target in targets:
            if _topology(target)!=plan.topology or not _same(_points(target,'object'),plan.latest[target]):raise ValueError('目标形态已被其他操作修改，请重新开始比例调整。')
    else:
        points={target:_points(target,'object') for target in targets}
        plan=RevertPlan(meta,reference,reference_points,data['topology'],selected,points,targets,dict(points))
    result=RevertResult(metadata=[meta],plan=plan);updates={}
    for target,indices in targets.items():
        updates[target]={i:tuple(b+(v-b)*retention for b,v in zip(reference_points[i],plan.points[target][i])) for i in indices}
    with atomic_undo_group('按比例恢复目标形态'):
        for target,changes in updates.items():
            for i,p in changes.items():_write(target,i,p,'object');result.vertices.append(target+f'.vtx[{i}]')
    # Only advance the snapshot after the entire native write succeeds.
    plan.latest={target:_points(target,'object') for target in targets};result.changed=result.vertices[:];return result

def select_target_side(base='',side='negative',items=None):
    if side not in ('negative','positive','all'):raise ValueError('请选择负侧、正侧或全部顶点。')
    cmds=commands();meta,reference,data=_map(base);targets=_targets(items,data);axis='XYZ'.index(data['axis']);result=SymmetryResult(metadata=[meta])
    for target in targets:
        for i,p in enumerate(data['points']):
            delta=p[axis]-data['center']
            if side=='all' or abs(delta)<data['tolerance'] or (delta<0 if side=='negative' else delta>0):result.vertices.append(target+f'.vtx[{i}]')
    with atomic_undo_group('选择目标一侧顶点',restore_selection=False):cmds.select(result.vertices,replace=True)
    result.changed=result.vertices[:];return result
