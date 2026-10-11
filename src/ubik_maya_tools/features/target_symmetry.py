"""Scene-persistent reference pairing and undoable blend target symmetry."""
import json,math,re
from collections import defaultdict
from dataclasses import dataclass,field
from ..host.scene import OperationResult,atomic_undo_group,commands,resolve_nodes,node_edit_reason
from .attachments import surface_shape
from .deformer_rigs import _editable,_meta,_link,_role
from .joints import positive,name_value

@dataclass
class SymmetryResult(OperationResult):
    metadata:list[str]=field(default_factory=list)
    pairs:list[tuple[int,int]]=field(default_factory=list)
    unmatched:list[str]=field(default_factory=list)
    vertices:list[str]=field(default_factory=list)

def _mesh(node):
    shape=surface_shape(node,('mesh',))
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(shape);path=selection.getDagPath(0)
    if len(om.MDagPath.getAllPathsTo(path.node()))!=1:raise ValueError('模型包含多个实例路径，请使用独立模型。')
    return shape,om.MFnMesh(path)

def _points(shape,space='world'):
    from maya.api import OpenMaya as om
    fn=_mesh(shape)[1];points=fn.getPoints(om.MSpace.kWorld if space=='world' else om.MSpace.kObject)
    return [(p.x,p.y,p.z) for p in points]

def _topology(shape):
    fn=_mesh(shape)[1];counts,indices=fn.getVertices()
    return [fn.numVertices,list(counts),list(indices)]

def _settings(axis,tolerance,space):
    positive(tolerance,'容差')
    if axis not in ('X','Y','Z'):raise ValueError('镜像轴应为 X、Y 或 Z。')
    if space not in ('world','object'):raise ValueError('坐标空间应为 world 或 object。')
    return 'XYZ'.index(axis)

def _center(shape,points,axis,use_pivot,space,checking=False):
    if use_pivot:
        parent=commands().listRelatives(shape,parent=True,fullPath=True)[0]
        return commands().xform(parent,q=True,ws=True,t=True)[axis] if space=='world' else 0.
    return 0. if checking else (min(p[axis] for p in points)+max(p[axis] for p in points))/2.

def pair_points(points,axis,center,tolerance):
    """Find an unambiguous reciprocal pair within a coordinate tolerance."""
    buckets=defaultdict(list);pairs=[];middle=[];unmatched=[];used=set()
    def key(point):return tuple(math.floor(v/tolerance) for v in point)
    for i,point in enumerate(points):buckets[key(point)].append(i)
    def nearby(point,positive):
        cell=key(point);out=[]
        for a in (-1,0,1):
            for b in (-1,0,1):
                for c in (-1,0,1):
                    for j in buckets.get((cell[0]+a,cell[1]+b,cell[2]+c),[]):
                        if (points[j][axis]>center if positive else points[j][axis]<center) and max(abs(u-v) for u,v in zip(points[j],point))<=tolerance:out.append(j)
        return out
    for i,point in enumerate(points):
        if abs(point[axis]-center)<tolerance:middle.append(i);used.add(i);continue
        if point[axis]<center:continue
        reflected=list(point);reflected[axis]=2*center-reflected[axis];candidates=nearby(reflected,False)
        if len(candidates)==1 and candidates[0] not in used:
            j=candidates[0]
            reverse=list(points[j]);reverse[axis]=2*center-reverse[axis]
            reciprocal=nearby(reverse,True)
            if reciprocal==[i]:pairs.append((i,j));used.update((i,j))
    unmatched=[i for i in range(len(points)) if i not in used]
    return pairs,middle,unmatched

def create_symmetry_map(base='',axis='X',tolerance=.001,use_pivot=True,space='world',prefix='targetSymmetry'):
    cmds=commands();index=_settings(axis,tolerance,space);name_value(prefix)
    if not base:
        selection=resolve_nodes()
        if len(selection)!=1:raise ValueError('请选择一个基础模型。')
        base=selection[0]
    shape=_mesh(base)[0];_editable(shape);points=_points(shape,space);center=_center(shape,points,index,use_pivot,space)
    pairs,middle,unmatched=pair_points(points,index,center,tolerance);result=SymmetryResult(pairs=pairs,unmatched=[shape+f'.vtx[{i}]' for i in unmatched])
    with atomic_undo_group('建立目标模型对称关系'):
        existing=[n for n in cmds.listConnections(shape+'.message',s=False,d=True,type='network') or [] if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='target-symmetry-v1']
        if any(node_edit_reason(n) for n in existing):raise ValueError('已有对称记录来自引用或已锁定。')
        if existing:cmds.delete(existing)
        meta=_meta(prefix,'target-symmetry-v1');_link(meta,'base',shape);cmds.addAttr(meta,longName='data',dataType='string')
        data=dict(axis=axis,tolerance=tolerance,use_pivot=use_pivot,space=space,center=center,points=points,topology=_topology(shape),pairs=pairs,middle=middle,unmatched=unmatched)
        cmds.setAttr(meta+'.data',json.dumps(data,separators=(',',':')),type='string');result.metadata=[meta];result.changed=[meta]
        if unmatched:result.skipped[shape]=f'{len(unmatched)} 个顶点没有明确的对称对应点；其余顶点可以操作。'
    return result

def _map(base):
    cmds=commands()
    if base:
        node=resolve_nodes([base])[0]
        if cmds.nodeType(node)=='network':candidates=[node]
        else:candidates=cmds.listConnections(_mesh(node)[0]+'.message',s=False,d=True,type='network') or []
    else:candidates=cmds.ls(type='network') or []
    candidates=[n for n in candidates if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='target-symmetry-v1']
    if len(candidates)!=1:raise ValueError('请先建立对称关系。场景有多个关系时，请载入对应基础模型或记录节点。')
    meta=candidates[0];data=json.loads(cmds.getAttr(meta+'.data'));shapes=_role(meta,'base')
    if len(shapes)!=1:raise ValueError('对称记录的基础模型已丢失。')
    shape=shapes[0];points=_points(shape,data['space'])
    if _topology(shape)!=data['topology'] or len(points)!=len(data['points']) or any(max(abs(a-b) for a,b in zip(p,q))>data['tolerance']*.1 for p,q in zip(points,data['points'])):raise ValueError('基础模型的形状、变换或拓扑已改变，请重新建立对称关系。')
    return meta,shape,data

def _targets(items,data,writing=False):
    cmds=commands();selected=cmds.ls(sl=True,long=True,flatten=True) if items is None else cmds.ls(items,long=True,flatten=True)
    if not selected:raise ValueError('请选择目标模型或模型顶点。')
    targets={}
    for item in selected:
        object_name=item.split('.',1)[0];shape=_mesh(object_name)[0]
        if _topology(shape)!=data['topology']:raise ValueError('目标模型与基础模型的顶点编号和多边形拓扑应一致。')
        if writing:_editable(shape)
        if '.' in item:
            match=re.fullmatch(r'.+\.vtx\[(\d+)\]',item)
            if not match:raise ValueError('组件选择应为模型顶点。')
            indices=[int(match.group(1))]
        else:indices=list(range(len(data['points'])))
        targets.setdefault(shape,set()).update(indices)
    return targets

def _write(shape,index,point,space):
    cmds=commands();plug=shape+f'.pnts[{index}]'
    if any(cmds.getAttr(p,lock=True) or cmds.listConnections(p,s=True,d=False) for p in [shape+'.pnts',plug]+[plug+'.pnt'+a for a in 'xyz']):raise ValueError('目标顶点已锁定或存在输入连接。')
    cmds.xform(shape+f'.vtx[{index}]',translation=point,**({'worldSpace':True} if space=='world' else {'objectSpace':True}))

def check_target_symmetry(axis='X',tolerance=.001,use_pivot=True,space='world',items=None):
    cmds=commands();index=_settings(axis,tolerance,space);targets=resolve_nodes(items);result=SymmetryResult()
    for node in targets:
        shape=_mesh(node)[0];points=_points(shape,space);center=_center(shape,points,index,use_pivot,space,checking=True)
        pairs,middle,unmatched=pair_points(points,index,center,tolerance);result.pairs.extend(pairs);result.unmatched.extend(shape+f'.vtx[{i}]' for i in unmatched)
    with atomic_undo_group('选择不对称顶点',restore_selection=False):
        if result.unmatched:cmds.select(result.unmatched,replace=True)
        else:cmds.select(targets,replace=True)
    result.changed=result.unmatched or targets;return result

def select_mirrored_vertices(base='',items=None):
    cmds=commands();meta,shape,data=_map(base);targets=_targets(items,data);lookup={i:j for a,b in data['pairs'] for i,j in ((a,b),(b,a))};result=SymmetryResult(metadata=[meta])
    for target,indices in targets.items():result.vertices.extend(target+f'.vtx[{lookup.get(i,i)}]' for i in sorted(indices))
    with atomic_undo_group('镜像顶点选择',restore_selection=False):cmds.select(result.vertices,replace=True)
    result.changed=result.vertices[:];return result

def select_moved_vertices(base='',tolerance=.001,use_alternate=True,items=None):
    from .target_operations import revert_reference
    positive(tolerance,'改动容差');cmds=commands();meta,shape,data=_map(base);targets=_targets(items,data);reference=_points(revert_reference(meta,shape) if use_alternate else shape,'object');result=SymmetryResult(metadata=[meta])
    for target in targets:
        result.vertices.extend(target+f'.vtx[{i}]' for i,p in enumerate(_points(target,'object')) if max(abs(a-b) for a,b in zip(p,reference[i]))>tolerance)
    with atomic_undo_group('选择改动顶点',restore_selection=False):cmds.select(result.vertices,replace=True) if result.vertices else cmds.select(clear=True)
    result.changed=result.vertices[:];return result

def _mirror(base,direction,flip,items):
    if direction not in ('negative_to_positive','positive_to_negative'):raise ValueError('请选择负侧到正侧或正侧到负侧。')
    cmds=commands();meta,shape,data=_map(base);targets=_targets(items,data,writing=True);axis='XYZ'.index(data['axis']);space=data['space'];result=SymmetryResult(metadata=[meta])
    plans=[]
    for target,selected in targets.items():
        if target==shape:raise ValueError('请编辑独立目标模型，以保留基础模型的对称记录。')
        points=_points(target,space);middle=_center(target,points,axis,True,space) if data['use_pivot'] else 0.;changes={}
        for positive_index,negative_index in data['pairs']:
            source,destination=(negative_index,positive_index) if direction=='negative_to_positive' else (positive_index,negative_index)
            if source not in selected:continue
            reflected=list(points[source]);reflected[axis]=2*middle-reflected[axis];changes[destination]=reflected
            if flip:
                reflected=list(points[destination]);reflected[axis]=2*middle-reflected[axis];changes[source]=reflected
        for i in data['middle']:
            if i in selected:
                point=list(points[i]);point[axis]=2*middle-point[axis] if flip else middle;changes[i]=point
        for i in data['unmatched']:
            if i in selected:result.skipped[target+f'.vtx[{i}]']='基础模型未找到明确的对应点。'
        plans.append((target,changes))
    with atomic_undo_group('翻转目标模型' if flip else '镜像目标模型'):
        for target,changes in plans:
            for i,point in changes.items():_write(target,i,point,space);result.vertices.append(target+f'.vtx[{i}]')
    result.changed=result.vertices[:];return result

def mirror_target(base='',direction='negative_to_positive',items=None):return _mirror(base,direction,False,items)
def flip_target(base='',direction='negative_to_positive',items=None):return _mirror(base,direction,True,items)

def reset_target(base='',items=None):
    from .target_operations import revert_reference
    meta,shape,data=_map(base);targets=_targets(items,data,writing=True);reference=revert_reference(meta,shape);points=_points(reference,'object');result=SymmetryResult(metadata=[meta])
    with atomic_undo_group('恢复目标模型基础形态'):
        for target,indices in targets.items():
            if target in (shape,reference):raise ValueError('请选择独立目标模型。')
            for i in sorted(indices):_write(target,i,points[i],'object');result.vertices.append(target+f'.vtx[{i}]')
    result.changed=result.vertices[:];return result
