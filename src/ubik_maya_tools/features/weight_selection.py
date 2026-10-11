"""Scene-owned held sources and native topology selection workflows."""
import json
from ..core.nearest import NearestPoints
from ..core.weight_edit import number,normalize
from ..host.scene import atomic_undo_group,commands,node_edit_reason
from ..host.skin_weights import skin_data
from .skin_editing import WeightResult,_rows,_result,_targets,_apply_plans
from .weight_files import match_weights

SOURCE_TAG='ubik_maya_tools.held_weight_sources.v1'
WAVE_TAG='ubik_maya_tools.weight_wave.v1'


def _node(tag):
    cmds=commands();nodes=[n for n in cmds.ls(type='network') or [] if cmds.objExists(n+'.ubikWeightSelectionTag') and cmds.getAttr(n+'.ubikWeightSelectionTag')==tag]
    if len(nodes)>1:raise ValueError('场景含有多个相同用途的权重选择记录。')
    node=nodes[0] if nodes else None
    if node and (node_edit_reason(node) or not cmds.getAttr(node+'.data',settable=True)):raise ValueError('权重选择记录来自引用或已锁定。')
    return node


def _store(tag,data):
    cmds=commands();node=_node(tag)
    if not node:
        node=cmds.createNode('network',name=':ubikHeldWeightSources' if tag==SOURCE_TAG else ':ubikWeightWave',skipSelect=True)
        for attr in ('ubikWeightSelectionTag','data'):cmds.addAttr(node,longName=attr,dataType='string')
        cmds.setAttr(node+'.ubikWeightSelectionTag',tag,type='string')
    cmds.setAttr(node+'.data',json.dumps(data,ensure_ascii=False,allow_nan=False),type='string');return node


def _points(shape,space='world'):
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(shape);path=selection.getDagPath(0)
    if space not in {'world','object'}:raise ValueError('顶点坐标空间无效。')
    return om.MFnMesh(path).getPoints(om.MSpace.kWorld if space=='world' else om.MSpace.kObject)


def hold_weight_sources(space='object',nodes=None):
    cmds=commands();plans=_rows(nodes);sources=[]
    for shape,vertices,skin,fn,joints,rows in plans:
        matches=cmds.ls(cmds.ls(shape,uuid=True)[0],long=True) or []
        if len(matches)!=1:raise ValueError('来源模型存在实例，工具无法唯一记录模型路径。')
        points=_points(shape,space);uid=cmds.ls(shape,uuid=True)[0]
        for v in vertices:sources.append(dict(shape_uuid=uid,vertex=v,position=[points[v].x,points[v].y,points[v].z]))
    NearestPoints([e['position'] for e in sources]);_node(SOURCE_TAG)
    with atomic_undo_group('记录来源权重顶点'):_store(SOURCE_TAG,dict(version=1,space=space,sources=sources))
    return _result(plans,f'工具已记录 {len(sources)} 个来源顶点的位置。用户可以选择目标顶点，再执行最近顶点复制。')


def clear_weight_sources(nodes=None):
    node=_node(SOURCE_TAG)
    if node:
        with atomic_undo_group('清除来源权重顶点'):commands().delete(node)
    return WeightResult(changed=[node] if node else [],message='工具已清除来源顶点记录。')


def copy_nearest_weights(matching='identity',normalized=False,max_distance=0.,keep_sources=True,nodes=None):
    cmds=commands();max_distance=number(max_distance,0.,1e10);node=_node(SOURCE_TAG)
    if not node:raise ValueError('用户需要先记录一个或多个来源顶点。')
    data=json.loads(cmds.getAttr(node+'.data'))
    if data.get('version')!=1 or not isinstance(data.get('sources'),list):raise ValueError('来源顶点记录格式无效。')
    sources=data['sources'];search=NearestPoints([e['position'] for e in sources]);cache={};live=[]
    for entry in sources:
        shapes=cmds.ls(entry['shape_uuid'],long=True) or []
        if len(shapes)!=1 or type(entry['vertex']) is not int or entry['vertex']<0:raise ValueError('来源模型或顶点已经失效。')
        shape=shapes[0]
        if shape not in cache:
            from .skinning import skin_cluster
            fn,path,component,joints,values=skin_data(skin_cluster(shape),shape)
            identities=[dict(uuid=cmds.ls(j,uuid=True)[0],path=j) for j in joints];cache[shape]=(joints,values,identities)
        joints,values,identities=cache[shape];v=entry['vertex'];count=len(joints)
        if (v+1)*count>len(values):raise ValueError('来源顶点编号超出模型范围。')
        live.append((identities,values[v*count:(v+1)*count]))
    targets=_rows(nodes);mapping={};valid=[];skipped={}
    for shape,vertices,skin,fn,joints,rows in targets:
        points=_points(shape,data.get('space','object'));pairs=[]
        for v,row in zip(vertices,rows):
            i,distance=search.nearest((points[v].x,points[v].y,points[v].z))
            if max_distance and distance>max_distance:skipped[f'{shape}.vtx[{v}]']='最近来源顶点超过距离限制。';continue
            mapping[shape,v]=i;pairs.append((v,row))
        if pairs:valid.append((shape,[v for v,row in pairs],skin,fn,joints,[row for v,row in pairs]))
    if not valid:return WeightResult(skipped=skipped,message=f'工具已跳过 {len(skipped)} 个超过距离限制的目标顶点，场景权重保持原值。')
    influence_cache={}
    def transform(row,joints,locked,shape,vertex):
        entries,weights=live[mapping[shape,vertex]];values=match_weights(entries,weights,joints,matching,influence_cache)
        for i in locked:
            if abs(row[i]-values[i])>1e-12:raise ValueError('最近顶点复制会改变锁定权重。')
            values[i]=row[i]
        return normalize(values,locked) if normalized else values
    with atomic_undo_group('复制最近顶点并处理来源记录'):
        result=_apply_plans('复制最近顶点权重',valid,transform)
        if not keep_sources:cmds.delete(node)
    result.skipped=skipped;result.message=f'工具已复制 {len(result.changed)} 个目标顶点，跳过 {len(skipped)} 个超过距离限制的顶点。';return result


def select_skin_influences(nonzero_only=False,nodes=None):
    plans=_rows(nodes);selected=[]
    for shape,vertices,skin,fn,joints,rows in plans:
        selected.extend(j for i,j in enumerate(joints) if not nonzero_only or any(row[i]>0 for row in rows))
    selected=list(dict.fromkeys(selected))
    with atomic_undo_group('选择蒙皮影响骨骼',restore_selection=False):commands().select(selected,replace=True) if selected else commands().select(clear=True)
    return WeightResult(changed=selected,message=f'工具已选择 {len(selected)} 个影响骨骼。')


def select_weight_vertices(mode='grow',nodes=None):
    cmds=commands()
    if mode not in {'grow','shrink','element','ring','wave','reset_wave'}:raise ValueError('顶点选择方式无效。')
    if mode=='reset_wave':
        node=_node(WAVE_TAG)
        if node:
            with atomic_undo_group('清除权重波纹记录'):cmds.delete(node)
        return WeightResult(message='工具已清除波纹选择的历史记录。')
    targets=_targets(nodes);vertices=[f'{s}.vtx[{v}]' for s,vs,k in targets for v in vs]
    wave=_node(WAVE_TAG) if mode=='wave' else None;visited=json.loads(cmds.getAttr(wave+'.data')) if wave else {}
    with atomic_undo_group('选择权重顶点',restore_selection=False):
        cmds.select(vertices,replace=True)
        if mode=='grow':cmds.GrowPolygonSelectionRegion()
        elif mode=='shrink':cmds.ShrinkPolygonSelectionRegion()
        elif mode=='ring':cmds.ConvertSelectionToContainedEdges();cmds.SelectContiguousEdges();cmds.ConvertSelectionToVertices()
        elif mode=='element':
            previous=set()
            while True:
                current=set(cmds.ls(selection=True,long=True,flatten=True) or [])
                if current==previous:break
                previous=current;cmds.GrowPolygonSelectionRegion()
        else:
            for shape,vs,k in targets:
                uid=cmds.ls(shape,uuid=True)[0];visited[uid]=sorted(set(visited.get(uid,[]))|set(vs))
            cmds.GrowPolygonSelectionRegion();remove=[]
            for uid,vs in visited.items():
                shapes=cmds.ls(uid,long=True) or []
                if len(shapes)==1:remove.extend(f'{shapes[0]}.vtx[{v}]' for v in vs if cmds.objExists(f'{shapes[0]}.vtx[{v}]'))
            if remove:cmds.select(remove,deselect=True)
            _store(WAVE_TAG,visited)
        selected=cmds.filterExpand(cmds.ls(selection=True,long=True,flatten=True) or [],selectionMask=31,expand=True) or []
    return WeightResult(changed=selected,message=f'工具已选择 {len(selected)} 个模型顶点。')
