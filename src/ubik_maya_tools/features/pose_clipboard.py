"""Identity-based local translation and rotation records with safe JSON files."""
import json,math,os,tempfile
from pathlib import Path
from ..host.scene import commands,resolve_nodes,atomic_undo_group,node_edit_reason
from .weight_selection import _node
from .animation_capture import CaptureResult
TAG='ubik_maya_tools.pose_clipboard.v1';FORMAT='ubik-maya-pose';ATTRS=('tx','ty','tz','rx','ry','rz')
LINEAR={'mm':.1,'cm':1.,'m':100.,'km':100000.,'in':2.54,'ft':30.48,'yd':91.44,'mi':160934.4}

def _objects(nodes):
    cmds=commands();objects=resolve_nodes(nodes)
    from maya.api import OpenMaya as om
    for node in objects:
        if cmds.nodeType(node) not in ('transform','joint'):raise ValueError('姿态对象需要是控制器、模型变换或骨骼。')
        s=om.MSelectionList();s.add(node)
        if len(om.MDagPath.getAllPathsTo(s.getDagPath(0).node()))!=1:raise ValueError('姿态对象需要具有唯一实例路径。')
    return objects

def _validate(data):
    if not isinstance(data,dict) or data.get('format')!=FORMAT or data.get('version')!=1 or not isinstance(data.get('poses'),list):raise ValueError('姿态记录格式无效。')
    seen=set()
    for row in data['poses']:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('uuid','path')) or row['uuid'] in seen or not isinstance(row.get('values'),list) or len(row['values'])!=6 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in row['values']):raise ValueError('姿态条目需要包含唯一对象身份、路径和六个有限数值。')
        seen.add(row['uuid'])
    return data

def _load():
    record=_node(TAG)
    if not record:raise ValueError('用户需要先复制或载入姿态。')
    return _validate(json.loads(commands().getAttr(record+'.data')))

def _store(data):
    cmds=commands();record=_node(TAG)
    if not record:
        record=cmds.createNode('network',name=':ubikPoseClipboard',skipSelect=True)
        for attr in ('ubikWeightSelectionTag','data'):cmds.addAttr(record,longName=attr,dataType='string')
        cmds.setAttr(record+'.ubikWeightSelectionTag',TAG,type='string')
    cmds.setAttr(record+'.data',json.dumps(data,ensure_ascii=False),type='string')

def copy_pose(replace=False,nodes=None):
    cmds=commands();objects=_objects(nodes);data=dict(format=FORMAT,version=1,poses=[]) if replace or not _node(TAG) else _load();rows={r['uuid']:r for r in data['poses']};linear=LINEAR[cmds.currentUnit(q=True,linear=True)];angle=math.pi/180 if cmds.currentUnit(q=True,angle=True)=='deg' else 1.
    for node in objects:
        identity=cmds.ls(node,uuid=True)[0];rows[identity]=dict(uuid=identity,path=node,values=[cmds.getAttr(node+'.'+a)*(linear if i<3 else angle) for i,a in enumerate(ATTRS)])
    data['poses']=list(rows.values())
    with atomic_undo_group('复制对象姿态'):_store(data)
    return CaptureResult(changed=objects,message=f'工具已复制 {len(objects)} 个姿态。记录现在包含 {len(rows)} 个对象。')

def paste_pose(key_pose=False,nodes=None):
    cmds=commands();objects=_objects(nodes);data=_load();rows={r['uuid']:r for r in data['poses']};writes=[];result=CaptureResult();linear=LINEAR[cmds.currentUnit(q=True,linear=True)];angle=math.pi/180 if cmds.currentUnit(q=True,angle=True)=='deg' else 1.
    for node in objects:
        row=rows.get(cmds.ls(node,uuid=True)[0])
        if not row:result.skipped[node]='姿态记录没有这个对象。';continue
        if node_edit_reason(node):raise ValueError('姿态目标已锁定或来自引用。')
        for i,attr in enumerate(ATTRS):
            plug=node+'.'+attr;inputs=cmds.listConnections(plug,s=True,d=False) or []
            if cmds.getAttr(plug,lock=True) or any(not key_pose or not cmds.nodeType(n).startswith('animCurve') for n in inputs):raise ValueError('姿态属性已锁定或带有输入。动画属性需要使用设置关键帧选项。')
            writes.append((plug,row['values'][i]/(linear if i<3 else angle)))
        result.changed.append(node)
    if not writes:raise ValueError('所选对象没有匹配的姿态记录。')
    with atomic_undo_group('粘贴对象姿态'):
        for plug,value in writes:
            if key_pose:cmds.setKeyframe(plug,time=cmds.currentTime(q=True),value=value)
            else:cmds.setAttr(plug,value)
        if key_pose:cmds.currentTime(cmds.currentTime(q=True))
    result.message=f'工具已粘贴 {len(result.changed)} 个姿态。'
    return result

def inspect_pose(nodes=None):
    cmds=commands();data=_load();result=CaptureResult(message=f'姿态记录包含 {len(data["poses"])} 个对象。')
    for row in data['poses']:
        found=cmds.ls(row['uuid'],long=True) or []
        if len(found)==1:result.changed.append(found[0])
        else:result.skipped[row['path']]='记录对象已删除或具有多个实例路径。'
    return result

def clear_pose(nodes=None):
    record=_node(TAG)
    if record:
        with atomic_undo_group('清除姿态记录'):commands().delete(record)
    return CaptureResult(message='工具已清除姿态记录。')

def save_pose(path='',overwrite=False,nodes=None):
    data=_load();destination=Path(path).expanduser().resolve()
    if not str(path).strip() or not destination.parent.is_dir() or destination.is_dir():raise ValueError('用户需要填写有效的姿态文件保存路径。')
    if destination.exists() and not overwrite:raise ValueError('姿态文件已存在。用户需要允许覆盖或选择新路径。')
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=destination.parent,prefix='.ubik_pose_',delete=False) as stream:
            temporary=Path(stream.name);stream.write(json.dumps(data,ensure_ascii=False,indent=2));stream.flush();os.fsync(stream.fileno())
        if overwrite:os.replace(temporary,destination)
        else:os.link(temporary,destination);temporary.unlink()
    finally:
        if temporary and temporary.exists():temporary.unlink()
    return CaptureResult(message=f'工具已保存姿态文件：{destination}')

def load_pose(path='',matching='identity',nodes=None):
    file=Path(path).expanduser()
    if not str(path).strip() or not file.is_file() or file.stat().st_size>4194304:raise ValueError('用户需要选择不超过 4 MiB 的姿态 JSON 文件。')
    data=_validate(json.loads(file.read_text(encoding='utf-8-sig')))
    if matching not in ('identity','path'):raise ValueError('姿态匹配方式无效。')
    if matching=='path':
        cmds=commands()
        for row in data['poses']:
            node=_objects([row['path']])[0];row['uuid']=cmds.ls(node,uuid=True)[0];row['path']=node
        _validate(data)
    with atomic_undo_group('载入姿态文件'):_store(data)
    return inspect_pose()
