"""Batch numeric edits and typed controller attributes without legacy UI state."""
import math
import re

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, plug_edit_reason, resolve_nodes

SCALARS={'double','float','long','short','byte','bool','enum','doubleAngle','doubleLinear'}
VECTORS={'double2':2,'double3':3,'float2':2,'float3':3,'long2':2,'long3':3,'short2':2,'short3':3}


def _number(value):
    value=float(value)
    if not math.isfinite(value): raise ValueError('属性数值应为有限数字。')
    return value


def _check_value(plug,values):
    cmds=commands(); kind=cmds.getAttr(plug,type=True)
    expected=1 if kind in SCALARS else VECTORS.get(kind)
    if expected!=len(values): raise ValueError(f'属性类型或数值数量不匹配：{plug}')
    attrs=cmds.attributeQuery(plug.split('.',1)[1],node=plug.split('.',1)[0],listChildren=True) or [plug.split('.',1)[1]]
    for attr,value in zip(attrs,values):
        child=plug.split('.',1)[0]+'.'+attr
        reason=plug_edit_reason(child)
        if reason: raise ValueError(f'{child}：{reason}')
        typ=cmds.getAttr(child,type=True)
        if typ in {'long','short','byte','bool','enum'} and value!=int(value): raise ValueError(f'整数属性需要整数：{child}')
        if typ=='bool' and value not in (0,1): raise ValueError('布尔属性数值应为 0 或 1。')
        for flag,compare in [('minimum',lambda a,b:a<b),('maximum',lambda a,b:a>b)]:
            if cmds.attributeQuery(attr,node=plug.split('.',1)[0],**{('minExists' if flag=='minimum' else 'maxExists'):True}):
                bound=cmds.attributeQuery(attr,node=plug.split('.',1)[0],**{flag:True})[0]
                if compare(value,bound): raise ValueError(f'属性数值超出范围：{child}')
    return kind


def _edit(data,nodes):
    cmds=commands(); targets=resolve_nodes(nodes); result=OperationResult(); jobs=[]
    for node in targets:
        if node_edit_reason(node): raise ValueError(f'节点不可编辑：{node}')
        for attr,values in data:
            plug=node+'.'+attr
            if not cmds.objExists(plug): result.skipped[plug]='属性不存在。'; continue
            reason=plug_edit_reason(plug)
            if reason: raise ValueError(f'{plug}：{reason}')
            jobs.append((plug,values,_check_value(plug,values)))
    with atomic_undo_group('批量编辑数值属性'):
        for plug,values,kind in jobs:
            cmds.setAttr(plug,*values,**({'type':kind} if kind in VECTORS else {})); result.changed.append(plug)
    return result


def edit_scalar_attributes(assignments,nodes=None):
    tokens=assignments.split() if isinstance(assignments,str) else assignments
    data=[]
    for token in tokens or []:
        if token.count('=')!=1: raise ValueError('请按 属性名=数值 输入，多个属性用空格分开。')
        attr,value=token.split('=')
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',attr): raise ValueError('属性名称无效。')
        data.append((attr,[_number(value)]))
    if not data: raise ValueError('请至少输入一个属性与数值。')
    return _edit(data,nodes)


def edit_vector_attribute(attribute='translate',values='0 0 0',nodes=None):
    values=[_number(v) for v in (values.split() if isinstance(values,str) else values)]
    if len(values) not in (2,3): raise ValueError('请输入两个或三个数值。')
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',attribute): raise ValueError('属性名称无效。')
    return _edit([(attribute,values)],nodes)


def clone_connect_attributes(controller,attributes=None,connect=True,replace=True,minimum=None,maximum=None,nodes=None):
    cmds=commands(); controller=resolve_nodes([controller])[0]; targets=[n for n in resolve_nodes(nodes) if n!=controller]
    if not targets: raise ValueError('请至少选择一个目标物体。')
    if node_edit_reason(controller): raise ValueError('控制器不可编辑。')
    if isinstance(attributes,str): attributes=attributes.split()
    if not attributes:
        attributes=cmds.channelBox('mainChannelBox',query=True,selectedMainAttributes=True) if cmds.channelBox('mainChannelBox',exists=True) else []
    if not attributes: raise ValueError('请输入属性名，或选择通道盒属性。')
    minimum=None if minimum is None else _number(minimum); maximum=None if maximum is None else _number(maximum)
    if minimum is not None and maximum is not None and minimum>maximum: raise ValueError('最小值应小于或等于最大值。')
    specs=[]; result=OperationResult()
    for attr in dict.fromkeys(attributes):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',attr) or not cmds.objExists(targets[-1]+'.'+attr): raise ValueError(f'模板属性不存在：{attr}')
        kind=cmds.getAttr(targets[-1]+'.'+attr,type=True)
        if kind not in SCALARS|VECTORS.keys(): raise ValueError(f'工具只复制数值属性：{attr}')
        children=cmds.attributeQuery(attr,node=targets[-1],listChildren=True) or []
        child_specs=[(child,cmds.getAttr(targets[-1]+'.'+child,type=True)) for child in children]
        if kind in VECTORS and (len(children)!=VECTORS[kind] or any(t not in SCALARS for _,t in child_specs)):
            raise ValueError('模板复合属性结构无效。')
        enum=cmds.attributeQuery(attr,node=targets[-1],listEnum=True)[0] if kind=='enum' else None
        source=controller+'.'+attr
        if cmds.objExists(source):
            if cmds.getAttr(source,type=True)!=kind: raise ValueError(f'控制器已有不同类型属性：{source}')
        elif any(cmds.objExists(controller+'.'+c) for c,_ in child_specs): raise ValueError('控制器已有同名子属性。')
        for node in targets:
            target=node+'.'+attr
            if not cmds.objExists(target): result.skipped[target]='属性不存在。'; continue
            if node_edit_reason(node) or cmds.getAttr(target,lock=True): raise ValueError(f'目标不可编辑：{target}')
            if cmds.getAttr(target,type=True)!=kind: raise ValueError(f'目标属性类型不同：{target}')
            checks=[target]+[node+'.'+c for c in (cmds.attributeQuery(attr,node=node,listChildren=True) or [])]
            if connect:
                if any(cmds.getAttr(p,lock=True) for p in checks): raise ValueError(f'目标属性已锁定：{target}')
                if not replace and any(cmds.listConnections(p,source=True,destination=False) for p in checks): raise ValueError(f'目标已有输入：{target}')
                upstream=cmds.ls(cmds.listHistory(controller,allConnections=True) or [],long=True)
                if node in upstream or controller.startswith(node+'|'): raise ValueError('连接会形成依赖循环。')
        specs.append((attr,kind,enum,child_specs))
    with atomic_undo_group('复制并连接控制器属性'):
        for attr,kind,enum,children in specs:
            source=controller+'.'+attr
            if not cmds.objExists(source):
                kwargs={'longName':attr,'attributeType':kind,'keyable':True}
                if enum: kwargs['enumName']=enum
                if kind not in VECTORS and kind!='bool':
                    if minimum is not None: kwargs['minValue']=minimum
                    if maximum is not None: kwargs['maxValue']=maximum
                    default=0
                    if minimum is not None: default=max(default,minimum)
                    if maximum is not None: default=min(default,maximum)
                    kwargs['defaultValue']=default
                cmds.addAttr(controller,**kwargs); result.changed.append(source)
                for child,typ in children:
                    kwargs={'longName':child,'attributeType':typ,'parent':attr,'keyable':True}
                    if minimum is not None: kwargs['minValue']=minimum
                    if maximum is not None: kwargs['maxValue']=maximum
                    cmds.addAttr(controller,**kwargs)
            if connect:
                for node in targets:
                    target=node+'.'+attr
                    if cmds.objExists(target) and not cmds.isConnected(source,target):
                        cmds.connectAttr(source,target,force=replace); result.changed.append(target)
    return result
