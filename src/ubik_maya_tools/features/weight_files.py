"""Versioned JSON vertex data and explicit influence matching."""
import json
import os
from pathlib import Path
import tempfile

from ..core.weight_edit import number,normalize
from ..core.legacy_vertex_file import legacy_meshes,MAX_BYTES
from ..host.scene import commands
from .skin_editing import WeightResult,_rows,_result,_apply_plans

FORMAT='ubik_maya_vertex_weights'


def read_weight_file(path):
    if not str(path).strip():raise ValueError('用户需要选择权重文件。')
    source=Path(path).expanduser()
    with source.open('rb') as stream:
        is_json=stream.read(4096).lstrip().startswith((b'{',b'\xef\xbb\xbf'))
        stream.seek(0)
        raw=stream.read() if is_json else stream.read(MAX_BYTES+1)
    if not is_json:
        data=dict(format=FORMAT,version=1,meshes=legacy_meshes(raw),source_format='skinMagic.VertexWeight')
    else:data=json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data,dict) or data.get('format')!=FORMAT or data.get('version')!=1 or not isinstance(data.get('meshes'),list) or not data['meshes']:
        raise ValueError('工具需要版本 1 的统一 JSON 权重文件。')
    for mesh in data['meshes']:
        if not isinstance(mesh,dict) or not isinstance(mesh.get('path'),str) or not isinstance(mesh.get('influences'),list) or not isinstance(mesh.get('rows'),list):raise ValueError('权重文件的模型记录无效。')
        identities=[];vertices=set()
        for influence in mesh['influences']:
            if not isinstance(influence,dict) or not isinstance(influence.get('uuid'),str) or not isinstance(influence.get('path'),str):raise ValueError('权重文件的骨骼记录无效。')
            identities.append(influence['uuid'])
        if len(set(identities))!=len(identities):raise ValueError('权重文件含有重复影响骨骼。')
        for row in mesh['rows']:
            if not isinstance(row,dict) or type(row.get('vertex')) is not int or row['vertex']<0 or row['vertex'] in vertices or not isinstance(row.get('weights'),list) or len(row['weights'])!=len(identities):raise ValueError('权重文件的顶点或权重列数无效。')
            vertices.add(row['vertex']);row['weights']=[number(v,0.,1e10) for v in row['weights']]
    return data


def export_weights(path='',overwrite=False,nodes=None):
    if not str(path).strip():raise ValueError('用户需要填写权重保存路径。')
    destination=Path(path).expanduser().resolve()
    if not destination.parent.is_dir() or destination.is_dir():raise ValueError('保存路径的文件夹不存在，或保存目标是文件夹。')
    if destination.exists() and not overwrite:raise ValueError('权重文件已经存在。用户可以勾选覆盖已有文件，或选择其他文件名。')
    cmds=commands();plans=_rows(nodes);meshes=[]
    for shape,vertices,skin,fn,joints,rows in plans:
        for row in rows:
            for value in row:number(value,0.,1e10)
        meshes.append(dict(path=shape,uuid=cmds.ls(shape,uuid=True)[0],influences=[dict(uuid=cmds.ls(j,uuid=True)[0],path=j) for j in joints],rows=[dict(vertex=v,weights=row) for v,row in zip(vertices,rows)]))
    _save_data(destination,dict(format=FORMAT,version=1,meshes=meshes),overwrite)
    result=_result(plans,f'工具已将 {sum(len(p[1]) for p in plans)} 个顶点的完整权重保存到 {destination}。')
    return result


def _save_data(destination,data,overwrite):
    if not destination.parent.is_dir() or destination.is_dir():raise ValueError('保存路径的文件夹不存在，或保存目标是文件夹。')
    if destination.exists() and not overwrite:raise ValueError('权重文件已经存在。用户可以勾选覆盖已有文件，或选择其他文件名。')
    text=json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=destination.parent,prefix='.ubik_weights_',suffix='.tmp',delete=False) as stream:
            temporary=Path(stream.name);stream.write(text);stream.flush();os.fsync(stream.fileno())
        if overwrite:os.replace(temporary,destination)
        else:
            # A hard link creates the destination atomically and never replaces a racing writer.
            os.link(temporary,destination);temporary.unlink()
    finally:
        if temporary and temporary.exists():temporary.unlink()


def convert_weight_file(path='',destination='',overwrite=False):
    data=read_weight_file(path)
    if not str(destination).strip():raise ValueError('用户需要选择转换后的 JSON 保存路径。')
    target=Path(destination).expanduser().resolve()
    if target==Path(path).expanduser().resolve():raise ValueError('转换后的文件需要使用不同路径。')
    _save_data(target,data,overwrite)
    return WeightResult(message=f"工具已将 {len(data['meshes'])} 个模型记录保存到 {target}。原有数值精度保持不变。")


def match_weights(entries,weights,joints,mode='identity',cache=None):
    if mode not in {'identity','name'}:raise ValueError('骨骼匹配方式无效。')
    key=(tuple((e['uuid'],e['path']) for e in entries),tuple(joints),mode)
    mapping=cache.get(key) if cache is not None else None
    if mapping is None:
        cmds=commands();ids=[cmds.ls(j,uuid=True)[0] for j in joints];mapping=[];matched=set()
        for entry in entries:
            found=[i for i,uid in enumerate(ids) if uid==entry['uuid']]
            if not found:found=[i for i,j in enumerate(joints) if j==entry['path']]
            if not found and entry['uuid'].startswith('legacy:'):
                paths=cmds.ls(entry['path'],long=True) or []
                found=[i for i,j in enumerate(joints) if j in paths]
                if len(paths)>1:raise ValueError('旧文件的骨骼名称对应多个场景节点：'+entry['path'])
            if not found and mode=='name':
                leaf=entry['path'].rsplit('|',1)[-1].rsplit(':',1)[-1]
                found=[i for i,j in enumerate(joints) if j.rsplit('|',1)[-1].rsplit(':',1)[-1]==leaf]
            if len(found)>1:raise ValueError('目标骨骼名称重复，工具无法唯一匹配权重。')
            index=found[0] if found else None
            if index is not None:
                if index in matched:raise ValueError('多个来源骨骼映射到了同一个目标骨骼。')
                matched.add(index)
            mapping.append(index)
        if cache is not None:cache[key]=mapping
    result=[0.]*len(joints)
    for entry,weight,index in zip(entries,weights,mapping):
        if index is None:
            if weight>0:raise ValueError('目标缺少来源中的非零权重骨骼：'+entry['path'])
            continue
        result[index]=weight
    return result


def inspect_weight_file(path=''):
    data=read_weight_file(path);result=WeightResult(message=f"文件包含 {len(data['meshes'])} 个模型记录。用户导入时可以指定模型记录编号，编号从 0 开始。")
    for index,mesh in enumerate(data['meshes']):
        for row in mesh['rows']:
            weights=row['weights'];result.weights[f"{mesh['path']}.vtx[{row['vertex']}] · 记录 {index}"]=dict(label=f"记录 {index} · {mesh['path'].rsplit('|',1)[-1]}.vtx[{row['vertex']}]",influences={e['path']:v for e,v in zip(mesh['influences'],weights)},locked=[],total=sum(weights),count=sum(v>0 for v in weights))
    return result


def import_weights(path='',mesh_index=0,matching='identity',normalized=False,nodes=None):
    data=read_weight_file(path)
    if type(mesh_index) is not int or not 0<=mesh_index<len(data['meshes']):raise ValueError('文件中的模型记录编号超出范围。')
    source=data['meshes'][mesh_index];table={r['vertex']:r['weights'] for r in source['rows']};plans=_rows(nodes);skipped={};valid=[]
    for shape,vertices,skin,fn,joints,rows in plans:
        pairs=[(v,row) for v,row in zip(vertices,rows) if v in table]
        skipped.update({f'{shape}.vtx[{v}]':'文件没有这个顶点编号。' for v in vertices if v not in table})
        if pairs:valid.append((shape,[v for v,row in pairs],skin,fn,joints,[row for v,row in pairs]))
    if not valid:return WeightResult(skipped=skipped,message='文件没有与所选顶点对应的编号，工具没有写入权重。')
    cache={}
    def transform(row,joints,locked,shape,vertex):
        values=match_weights(source['influences'],table[vertex],joints,matching,cache)
        for i in locked:
            if abs(values[i]-row[i])>1e-12:raise ValueError('导入权重会改变锁定骨骼的值。')
            values[i]=row[i]
        return normalize(values,locked) if normalized else values
    result=_apply_plans('导入顶点权重',valid,transform);result.skipped=skipped;result.message=f'工具已导入 {len(result.changed)} 个顶点，跳过 {len(skipped)} 个缺少记录的顶点。';return result
