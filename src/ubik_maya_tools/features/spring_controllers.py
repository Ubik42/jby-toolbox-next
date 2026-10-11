"""Owned controller proxy chains with reversible source connections and result baking."""
import json,math
from pathlib import Path
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .animation_capture import frame_range
from .spring_environment import _id

TAG='ubik_maya_tools.spring_controller.v1'
CHANNELS=[k+a for k in ('translate','rotate') for a in 'XYZ']
@dataclass
class BindingResult(OperationResult):
    created:list=field(default_factory=list)
    details:dict=field(default_factory=dict)
    layers:list=field(default_factory=list)
    message:str=''

def _node(uid):
    found=commands().ls(uid,long=True) or []
    if len(found)!=1 or _id(found[0])!=uid:raise ValueError('代理绑定记录中的节点已删除或无法唯一识别。')
    return found[0]
def _plug(p):
    n,a=p.split('.',1);return _id(n)+'.'+a
def _unplug(p):
    uid,a=p.split('.',1);return _node(uid)+'.'+a
def _frames(start,end,sample):
    if isinstance(sample,bool) or not isinstance(sample,(int,float)) or not math.isfinite(sample) or sample<=0:raise ValueError('采样间隔需要是大于零的有限数值。')
    count=int(math.floor((end-start)/sample))+1
    if count>100000:raise ValueError('本次采样数量超过十万。用户需要缩短范围或增大间隔。')
    times=[start+i*sample for i in range(count)]
    if times[-1]<end-1e-8:times.append(end)
    return times

def _external(owned):
    cmds=commands();ids=set(owned);out=set()
    for uid in owned:
        pairs=cmds.listConnections(_node(uid),connections=True,plugs=True,source=True,destination=True) or []
        for a,b in zip(pairs[::2],pairs[1::2]):
            if _id(b.split('.')[0]) not in ids:out.add(tuple(sorted((_plug(a),_plug(b)))))
    return [list(v) for v in sorted(out)]

def _roots(nodes,all_objects=False):
    cmds=commands();selected=set() if all_objects else {_id(n) for n in resolve_nodes(nodes)};found=[]
    for root in cmds.ls(type='transform',long=True) or []:
        if not cmds.attributeQuery('ubikSpringBinding',node=root,exists=True) or cmds.getAttr(root+'.ubikSpringBinding')!=TAG:continue
        if all_objects:found.append(root);continue
        try:data=json.loads(cmds.getAttr(root+'.ubikSpringBindingRecord'))
        except (ValueError,RuntimeError):raise ValueError('控制器代理绑定记录无效。')
        if not isinstance(data,dict):raise ValueError('控制器代理绑定记录无效。')
        ids=set(data.get('owned',[]))|{e['controller'] for e in data.get('controllers',[])}
        if selected.intersection(ids):found.append(root)
    if not found:raise ValueError('选择中没有本工程的控制器代理绑定。用户可以选择控制器、代理骨骼或绑定组。')
    return found

def _record(root):
    cmds=commands()
    try:data=json.loads(cmds.getAttr(root+'.ubikSpringBindingRecord'))
    except (ValueError,TypeError,RuntimeError) as error:raise ValueError('控制器代理绑定记录无效。') from error
    if not isinstance(data,dict) or data.get('version')!=1 or data.get('root')!=_id(root) or not isinstance(data.get('owned'),list) or not 1<=len(data['owned'])<=100000 or not all(isinstance(uid,str) for uid in data['owned']) or len(data['owned'])!=len(set(data['owned'])) or data['root'] not in data['owned'] or not isinstance(data.get('parents'),dict) or not isinstance(data.get('controllers'),list) or len(data['controllers'])<2 or not isinstance(data.get('external_connections'),list):raise ValueError('控制器代理绑定记录无效。')
    owned=set(data['owned'])
    for uid in owned:
        n=_node(uid)
        if node_edit_reason(n) or not cmds.attributeQuery('ubikSpringBindingOwner',node=n,exists=True) or cmds.getAttr(n+'.ubikSpringBindingOwner')!=data['root']:raise ValueError('代理绑定节点已锁定、来自引用或所有权标记无效。')
        if cmds.objectType(n,isAType='dagNode'):
            parent=cmds.listRelatives(n,parent=True,fullPath=True) or []
            if uid not in data['parents'] or (_id(parent[0]) if parent else None)!=data['parents'][uid]:raise ValueError('代理绑定节点已移到其他层级。')
            for child in cmds.listRelatives(n,children=True,fullPath=True) or []:
                if _id(child) not in owned:raise ValueError('代理绑定节点下有其他对象。用户需要先移出或移除这些对象。')
    if _external(data['owned'])!=data['external_connections']:raise ValueError('代理绑定节点的外部连接已改变。工具已保留当前场景。')
    for item in data['controllers']:
        if not isinstance(item,dict) or not isinstance(item.get('attrs'),list) or not item['attrs'] or len(item['attrs'])!=len(set(item['attrs'])) or not set(item['attrs']).issubset(CHANNELS) or not isinstance(item.get('sources'),dict) or set(item['sources'])!=set(item['attrs']) or not isinstance(item.get('outputs'),dict) or set(item['outputs'])!=set(item['attrs']):raise ValueError('控制器代理绑定记录无效。')
        ctrl=_node(item['controller']);parent=cmds.listRelatives(ctrl,parent=True,fullPath=True) or []
        if (_id(parent[0]) if parent else None)!=item['parent']:raise ValueError('控制器已移到其他层级。')
        if node_edit_reason(ctrl,allow_referenced=True):raise ValueError('控制器节点已锁定。')
        for a in item['attrs']:
            if cmds.getAttr(ctrl+'.'+a,lock=True):raise ValueError('控制器输出通道已锁定。')
            output=_unplug(item['outputs'][a]);inputs=cmds.listConnections(ctrl+'.'+a,s=True,d=False,p=True) or []
            if len(inputs)!=1 or _plug(inputs[0])!=_plug(output):raise ValueError('控制器的代理输出连接已改变。')
    return data

def bind_spring_controllers(translate=True,playback=True,start=1.,end=24.,sample=1.,nodes=None):
    cmds=commands();start,end=frame_range(playback,start,end);times=_frames(start,end,sample);controls=resolve_nodes(nodes)
    if len(controls)<2:raise ValueError('用户需要按骨链顺序选择至少两个控制器。')
    from maya.api import OpenMaya as om
    attrs=CHANNELS if translate else CHANNELS[3:];settings={};sources={};parents={}
    for ctrl in controls:
        if cmds.nodeType(ctrl) not in {'transform','joint'} or node_edit_reason(ctrl,allow_referenced=True):raise ValueError('控制器需要是可编辑的变换对象或骨骼。')
        sel=om.MSelectionList();sel.add(ctrl)
        if len(om.MDagPath.getAllPathsTo(sel.getDagPath(0).node()))!=1:raise ValueError('控制器具有多个实例路径。')
        parent=cmds.listRelatives(ctrl,parent=True,fullPath=True) or [];parents[ctrl]=parent[0] if parent else None
        settings[ctrl]={'rotateOrder':cmds.getAttr(ctrl+'.rotateOrder')};sources[ctrl]={}
        for a in attrs:
            if cmds.getAttr(ctrl+'.'+a,lock=True):raise ValueError('控制器输出通道已锁定。用户可以关闭驱动平移，或解锁对应通道。')
            incoming=cmds.listConnections(ctrl+'.'+a,s=True,d=False,p=True) or []
            if incoming and cmds.attributeQuery('ubikSpringBindingOwner',node=incoming[0].split('.')[0],exists=True):raise ValueError('控制器已有本工程的代理绑定。')
            sources[ctrl][a]=dict(source=_plug(incoming[0]) if incoming else None,value=cmds.getAttr(ctrl+'.'+a))
    anchor=parents[controls[0]] if cmds.getAttr(controls[0]+'.inheritsTransform') else None
    if anchor and any(anchor==n or anchor.startswith(n+'|') for n in controls):raise ValueError('首个控制器的父对象位于所选控制器内部，代理绑定会形成循环。用户需要调整选择顺序。')
    plugin=Path(__file__).resolve().parents[1]/'host/spring_controller_node.py'
    if not cmds.pluginInfo(str(plugin),q=True,loaded=True):cmds.loadPlugin(str(plugin),quiet=True)
    before=cmds.currentTime(q=True);result=BindingResult();samples=[]
    with atomic_undo_group('创建控制器弹簧代理绑定'):
        try:
            for t in times:
                cmds.currentTime(t);row=[dict(matrix=cmds.xform(n,q=True,ws=True,matrix=True),scale=cmds.getAttr(n+'.scale')[0]) for n in controls]
                if any(not all(math.isfinite(v) for v in e['matrix']) or abs(om.MMatrix(e['matrix']).det4x4())<1e-12 for e in row):raise ValueError('控制器变换包含无效数值或零缩放。用户需要修正原动画。')
                samples.append(row)
            positions=[e['matrix'][12:15] for e in samples[0]]
            if any(math.dist(a,b)<1e-7 for a,b in zip(positions,positions[1:])):raise ValueError('相邻控制器的位置相同。用户需要选择具有长度的控制器链。')
            root=cmds.createNode('transform',name=':springControllerBinding',**({'parent':anchor} if anchor else {}));root=cmds.ls(root,long=True)[0];owned=[_id(root)];proxies=[];records=[];previous_rotations={}
            for i,ctrl in enumerate(controls):
                joint=cmds.createNode('joint',name='springControllerProxy',parent=proxies[-1] if proxies else root);joint=cmds.ls(joint,long=True)[0]
                for a in 'XYZ':
                    incoming=cmds.listConnections(joint+'.inverseScale'+a,s=True,d=False,p=True) or []
                    if incoming:cmds.disconnectAttr(incoming[0],joint+'.inverseScale'+a)
                cmds.setAttr(joint+'.segmentScaleCompensate',False);cmds.setAttr(joint+'.rotateOrder',settings[ctrl]['rotateOrder']);proxies.append(joint);owned.append(_id(joint))
            for t,row in zip(times,samples):
                cmds.currentTime(t)
                for joint,e in zip(proxies,row):
                    cmds.xform(joint,ws=True,matrix=e['matrix'])
                    rotation=cmds.getAttr(joint+'.rotate')[0];period=360. if cmds.currentUnit(q=True,angle=True)=='deg' else math.tau
                    if joint in previous_rotations:rotation=[v+period*round((old-v)/period) for v,old in zip(rotation,previous_rotations[joint])]
                    previous_rotations[joint]=rotation;cmds.setAttr(joint+'.rotate',*rotation);cmds.setKeyframe(joint,at=CHANNELS+['scaleX','scaleY','scaleZ','shearXY','shearXZ','shearYZ'],time=t,inTangentType='linear',outTangentType='linear')
            cmds.currentTime(times[0])
            for ctrl,joint in zip(controls,proxies):
                adapter=cmds.createNode('ubikSpringControllerChannels',name=':springControllerChannels');owned.append(_id(adapter))
                cmds.connectAttr(joint+'.worldMatrix[0]',adapter+'.targetWorld')
                if parents[ctrl]:cmds.connectAttr(parents[ctrl]+'.worldInverseMatrix[0]',adapter+'.parentInverse')
                for a in ['rotateOrder','rotateAxis','rotatePivot','rotatePivotTranslate','scalePivot','scalePivotTranslate','offsetParentMatrix','scale','inheritsTransform']:
                    cmds.connectAttr(ctrl+'.'+a,adapter+'.'+a)
                for a,b in zip(('shearXY','shearXZ','shearYZ'),('shearX','shearY','shearZ')):cmds.connectAttr(ctrl+'.'+a,adapter+'.'+b)
                if cmds.nodeType(ctrl)=='joint':
                    cmds.setAttr(adapter+'.isJoint',True)
                    for a in ('jointOrient','inverseScale','segmentScaleCompensate'):cmds.connectAttr(ctrl+'.'+a,adapter+'.'+a)
                pair=cmds.createNode('pairBlend',name=':springControllerBlend');cmds.setAttr(pair+'.weight',1);cmds.setAttr(pair+'.rotInterpolation',1);owned.append(_id(pair));outputs={}
                for a in attrs:
                    kind='Translate' if a.startswith('translate') else 'Rotate';axis=a[-1];first=pair+'.in'+kind+axis+'1';second=pair+'.in'+kind+axis+'2';out=pair+'.out'+kind+axis
                    source=sources[ctrl][a]['source']
                    if source:cmds.disconnectAttr(_unplug(source),ctrl+'.'+a);cmds.connectAttr(_unplug(source),first)
                    else:cmds.setAttr(first,sources[ctrl][a]['value'])
                    cmds.connectAttr(adapter+'.out'+kind+axis,second);cmds.connectAttr(out,ctrl+'.'+a);outputs[a]=_plug(out)
                records.append(dict(controller=_id(ctrl),proxy=_id(joint),adapter=_id(adapter),pair=_id(pair),parent=_id(parents[ctrl]) if parents[ctrl] else None,attrs=attrs,sources=sources[ctrl],outputs=outputs))
            for n in proxies:
                owned.extend(_id(c) for c in cmds.listConnections(n,s=True,d=False,type='animCurve') or [])
            owned=list(dict.fromkeys(owned));identity=_id(root);dagparents={}
            for uid in owned:
                n=_node(uid);cmds.addAttr(n,longName='ubikSpringBindingOwner',dataType='string');cmds.setAttr(n+'.ubikSpringBindingOwner',identity,type='string',lock=True)
                if cmds.objectType(n,isAType='dagNode'):
                    p=cmds.listRelatives(n,parent=True,fullPath=True) or [];dagparents[uid]=_id(p[0]) if p else None
            data=dict(version=1,root=identity,owned=owned,parents=dagparents,controllers=records,reference_range=[start,end],sample=sample,external_connections=_external(owned))
            for a,value in [('ubikSpringBinding',TAG),('ubikSpringBindingRecord',json.dumps(data))]:cmds.addAttr(root,longName=a,dataType='string');cmds.setAttr(root+'.'+a,value,type='string',lock=True)
            result.changed=[root];result.created=[root]+proxies;result.details[root]=dict(controllers=controls,proxies=proxies,reference_range=[start,end],sample=sample)
        finally:cmds.currentTime(before)
    result.message=f'工具已为 {len(controls)} 个控制器创建代理骨链。用户可以选择代理骨骼并执行弹簧计算，再烘焙解除绑定。';return result

def inspect_spring_controller_bindings(all_objects=True,nodes=None):
    result=BindingResult()
    for root in _roots(nodes,all_objects):
        data=_record(root);result.changed.append(root);result.details[root]=dict(controllers=[_node(e['controller']) for e in data['controllers']],proxies=[_node(e['proxy']) for e in data['controllers']],reference_range=data['reference_range'],sample=data['sample'])
    result.message=f'工具已检查 {len(result.changed)} 组控制器弹簧代理绑定。';return result

def clear_spring_controller_bindings(bake=True,on_layer=True,playback=True,start=1.,end=24.,sample=1.,all_objects=False,nodes=None):
    cmds=commands();roots=_roots(nodes,all_objects);data=[_record(root) for root in roots];start,end=frame_range(playback,start,end);times=_frames(start,end,sample);before=cmds.currentTime(q=True);result=BindingResult();records=[e for d in data for e in d['controllers']]
    for e in records:
        if bake and not on_layer:
            if cmds.referenceQuery(_node(e['controller']),isNodeReferenced=True):raise ValueError('引用控制器需要使用独立动画层烘焙。')
            if any(v['source'] and not cmds.nodeType(_unplug(v['source']).split('.')[0]).startswith('animCurve') for v in e['sources'].values()):raise ValueError('控制器的原输入含约束或动画层。用户需要启用独立动画层烘焙。')
    captured=[]
    with atomic_undo_group('烘焙或恢复控制器并解除弹簧绑定'):
        try:
            if bake:
                for t in times:
                    cmds.currentTime(t);captured.append([{a:cmds.getAttr(_node(e['controller'])+'.'+a) for a in e['attrs']} for e in records])
            for e in records:
                ctrl=_node(e['controller'])
                for a,v in e['sources'].items():
                    cmds.disconnectAttr(_unplug(e['outputs'][a]),ctrl+'.'+a)
                    if v['source']:cmds.connectAttr(_unplug(v['source']),ctrl+'.'+a)
                    else:cmds.setAttr(ctrl+'.'+a,v['value'])
            cmds.delete([_node(uid) for d in data for uid in d['owned'] if cmds.objExists(_node(uid))])
            if bake:
                layer=None
                if on_layer:
                    layer=cmds.animLayer(':springControllerResult',override=True);result.layers.append(layer);cmds.setAttr(layer+'.rotationAccumulationMode',0)
                    for e in records:
                        for a in e['attrs']:cmds.animLayer(layer,e=True,attribute=_node(e['controller'])+'.'+a)
                    for t,v in [(start-.001,0),(start,1),(end,1),(end+.001,0)]:cmds.setKeyframe(layer,at='weight',time=t,value=v,inTangentType='linear',outTangentType='linear')
                else:
                    from .overlap import _outside_guards
                    for e in records:
                        for a in e['attrs']:_outside_guards(_node(e['controller']),a,start,end);cmds.cutKey(_node(e['controller']),at=a,time=(start,end),clear=True)
                previous={};period=360. if cmds.currentUnit(q=True,angle=True)=='deg' else math.tau
                for t,row in zip(times,captured):
                    for e,values in zip(records,row):
                        ctrl=_node(e['controller'])
                        for a,v in values.items():
                            key=(e['controller'],a)
                            if a.startswith('rotate') and key in previous:v+=period*round((previous[key]-v)/period)
                            previous[key]=v;cmds.setKeyframe(ctrl,at=a,time=t,value=v,inTangentType='linear',outTangentType='linear',**({'animLayer':layer,'noResolve':True} if layer else {}))
            result.changed=[_node(e['controller']) for e in records]
        finally:cmds.currentTime(before)
    result.message=f'工具已解除 {len(roots)} 组代理绑定，'+('并将结果烘焙到'+('独立动画层。' if on_layer else '控制器通道。') if bake else '并恢复控制器原动画连接。');return result
