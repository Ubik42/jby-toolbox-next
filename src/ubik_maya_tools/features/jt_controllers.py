"""JT-style controls, local-channel rigs and compensated surface followers."""
import math,re
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .controller_library import _long,_uid,_byid,_editable,_transforms,TRS
from .attachments import attach_follicles,surface_shape
from .spring_curves import _curve_shape
from .joints import name_value,positive,count_value
from .deformer_rigs import _meta,_link,_role

@dataclass
class JTResult(OperationResult):
    controls:list[str]=field(default_factory=list)
    joints:list[str]=field(default_factory=list)
    groups:list[str]=field(default_factory=list)
    network:list[str]=field(default_factory=list)
    metadata:list[str]=field(default_factory=list)

def _base(node,joint_fix='jt_'):
    leaf=node.rsplit('|',1)[-1];ns,sep,leaf=leaf.rpartition(':')
    if not sep:ns=''
    if joint_fix and leaf.startswith(joint_fix):leaf=leaf[len(joint_fix):]
    for suffix in ('_bind','_drv'):
        if leaf.endswith(suffix):leaf=leaf[:-len(suffix)]
    return (ns+':' if ns else ''),leaf

def _name(node,fix,joint_fix='jt_'):
    ns,leaf=_base(node,joint_fix);value=ns+fix+leaf;name_value(value);return value

def _locator(name,size=1.):
    cmds=commands();node=cmds.spaceLocator(name=':'+name)[0];shape=cmds.listRelatives(node,shapes=True,fullPath=True)[0]
    cmds.setAttr(shape+'.localScale',size,size,size);return _long(node)

def _cycle(plugs):
    if commands().cycleCheck(plugs,list=True):raise ValueError('连接会形成依赖循环，本次操作已恢复。')

def _channels(channels):
    if isinstance(channels,str):channels=channels.split()
    channels=list(dict.fromkeys(channels or []))
    if not channels or any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',a) for a in channels):raise ValueError('用户应指定至少一个有效的单值通道名。')
    return channels

def _connect_plan(source,targets,channels,replace=False):
    cmds=commands();plans=[]
    for n in targets:
        _editable(n)
        if n==source:continue
        for a in channels:
            p=source+'.'+a;q=n+'.'+a
            if not cmds.objExists(p) or not cmds.objExists(q):raise ValueError('连接两端缺少通道：'+a)
            if cmds.getAttr(p,type=True) not in ('double','float','doubleLinear','doubleAngle','bool','long','short','byte','enum') or cmds.getAttr(q,type=True)!=cmds.getAttr(p,type=True):raise ValueError('两端通道应为相同类型的单值数值属性。')
            if cmds.isConnected(p,q):continue
            if cmds.getAttr(q,lock=True) or (not replace and cmds.listConnections(q,s=True,d=False)):raise ValueError('目标通道已锁定或有输入连接：'+q)
            plans.append((p,q))
    return plans

def connect_controller_channels(source='',channels=None,replace=False,nodes=None):
    cmds=commands();targets=_transforms(nodes)
    source=resolve_nodes([source])[0] if source else targets[0];channels=_channels(TRS if channels is None else channels);plans=_connect_plan(source,targets,channels,replace)
    with atomic_undo_group('连接控制器本地通道'):
        for p,q in plans:cmds.connectAttr(p,q,force=replace)
        if plans:_cycle([q for p,q in plans])
    return OperationResult(changed=[q for p,q in plans])

def create_jt_controls(style='circle',radius=1.,method='parent',scale_constraint=False,group_only=False,joint_fix='jt_',control_fix='ac_',locator_fix='loc_',channels=None,nodes=None):
    cmds=commands();positive(radius,'控制器半径')
    if style not in ('circle','surface_sphere') or method not in ('parent','point','parent_constraint','orient','connect'):raise ValueError('控制器形状或驱动方式无效。')
    channels=_channels(TRS if channels is None else channels)
    required=TRS if group_only or method=='parent' else tuple(channels) if method=='connect' else tuple(p+a for p in (('translate',) if method=='point' else ('rotate',) if method=='orient' else ('translate','rotate')) for a in 'XYZ')
    if scale_constraint and method in ('point','orient','parent_constraint'):required=tuple(required)+tuple('scale'+a for a in 'XYZ')
    targets=_transforms(nodes,required);ids=[_uid(n) for n in targets]
    for n in targets:
        for fix in (control_fix,locator_fix):_name(n,fix,joint_fix)
    out=JTResult()
    with atomic_undo_group('创建 JT 层级控制器'):
        for uid in ids:
            n=_byid(uid);target_matrix=cmds.xform(n,q=True,ws=True,matrix=True);name=_name(n,control_fix,joint_fix)
            group=cmds.createNode('transform',name=':'+name+'_grp');loc=_locator(_name(n,locator_fix+control_fix,joint_fix));loc=_long(cmds.parent(loc,group,relative=True)[0]);cmds.setAttr(cmds.listRelatives(loc,shapes=True,fullPath=True)[0]+'.visibility',bool(group_only))
            if group_only:
                cmds.xform(group,ws=True,matrix=target_matrix);cmds.parent(n,loc,absolute=True);control=loc
            else:
                control=cmds.circle(name=':'+name,normal=(0,0,1),radius=radius,constructionHistory=False)[0] if style=='circle' else cmds.sphere(name=':'+name,radius=radius,constructionHistory=False)[0]
                control=_long(cmds.parent(control,loc,relative=True)[0]);cmds.setAttr(control+'.rotateOrder',cmds.getAttr(n+'.rotateOrder'))
                if method=='connect':
                    for a in TRS:cmds.setAttr(control+'.'+a,cmds.getAttr(n+'.'+a))
                    from maya.api import OpenMaya as om
                    local=om.MMatrix(cmds.getAttr(control+'.matrix'));world=om.MMatrix(target_matrix);cmds.xform(group,ws=True,matrix=list(local.inverse()*world))
                    for p,q in _connect_plan(control,[n],channels):cmds.connectAttr(p,q)
                    _cycle([n+'.'+a for a in channels])
                else:
                    cmds.xform(group,ws=True,matrix=target_matrix)
                    if method=='parent':cmds.parent(n,control,absolute=True)
                    else:
                        command={'point':cmds.pointConstraint,'parent_constraint':cmds.parentConstraint,'orient':cmds.orientConstraint}[method];command(control,n,maintainOffset=True)
                        if scale_constraint:cmds.scaleConstraint(control,n,maintainOffset=True)
            meta=_meta(name,'jt-control-v1')
            for role,obj in (('control',control),('locator',loc),('root',group),('target',_byid(uid))):_link(meta,role,obj)
            out.controls.append(control);out.groups.append(_long(group));out.metadata.append(meta)
        out.changed=out.controls[:]+out.metadata
    return out

def create_joints_under_controls(radius=1.,joint_fix='jt_',locator_fix='loc_',channels=None,nodes=None):
    cmds=commands();positive(radius,'关节半径');targets=_transforms(nodes);channels=_channels(TRS if channels is None else channels);out=JTResult()
    for n in targets:_name(n,joint_fix,'ac_');_name(n,locator_fix,'ac_')
    with atomic_undo_group('创建本地通道驱动骨骼'):
        for n in targets:
            name=_name(n,joint_fix,'ac_');g=cmds.createNode('transform',name=':'+name+'_grp');loc=_locator(_name(n,locator_fix,'ac_'));loc=_long(cmds.parent(loc,g,relative=True)[0]);j=_long(cmds.createNode('joint',name=':'+name,parent=loc));cmds.setAttr(j+'.radius',radius);cmds.setAttr(cmds.listRelatives(loc,shapes=True,fullPath=True)[0]+'.visibility',False)
            for a in TRS:cmds.setAttr(loc+'.'+a,cmds.getAttr(n+'.'+a))
            from maya.api import OpenMaya as om
            local=om.MMatrix(cmds.getAttr(loc+'.matrix'));world=om.MMatrix(cmds.xform(n,q=True,ws=True,matrix=True));cmds.xform(g,ws=True,matrix=list(local.inverse()*world))
            for p,q in _connect_plan(n,[loc],channels):cmds.connectAttr(p,q)
            meta=_meta(name,'jt-joint-v1')
            for role,obj in (('control',n),('joint',j),('locator',loc),('root',g)):_link(meta,role,obj)
            out.joints.append(j);out.groups.append(_long(g));out.metadata.append(meta)
        out.changed=out.joints[:]+out.metadata
    return out

def create_curve_joint_controls(curve='',count=3,radius=1.,locator_size=1.,prefix='jt_curve',up_axis='Y',nodes=None):
    cmds=commands();count_value(count);positive(radius,'关节半径');positive(locator_size,'定位器大小');name_value(prefix)
    if up_axis not in ('Y','Z'):raise ValueError('曲线跟随的向上轴应为 Y 或 Z。')
    inputs=[curve] if curve else resolve_nodes(nodes);shapes=[_curve_shape(n) for n in inputs];out=JTResult()
    with atomic_undo_group('创建沿曲线跟随骨骼'):
        for index,shape in enumerate(shapes):
            for i in range(count):
                name=prefix+f'_{index+1:02d}_{i+1:02d}';g=cmds.createNode('transform',name=':'+name+'_grp');loc=_locator(name+'_locator',locator_size);loc=_long(cmds.parent(loc,g,relative=True)[0]);j=_long(cmds.createNode('joint',name=':'+name,parent=loc));cmds.setAttr(j+'.radius',radius)
                path=cmds.createNode('motionPath',name=':'+name+'_motionPath');cmds.connectAttr(shape+'.worldSpace[0]',path+'.geometryPath');cmds.setAttr(path+'.fractionMode',True);cmds.setAttr(path+'.uValue',.5 if count==1 else i/(count-1));cmds.setAttr(path+'.follow',True);cmds.setAttr(path+'.frontAxis',0);cmds.setAttr(path+'.upAxis','XYZ'.index(up_axis));cmds.setAttr(path+'.worldUpType',3);cmds.setAttr(path+'.worldUpVector',*(0,1,0) if up_axis=='Y' else (0,0,1));cmds.connectAttr(path+'.allCoordinates',g+'.translate');cmds.connectAttr(path+'.rotate',g+'.rotate');cmds.connectAttr(g+'.rotateOrder',path+'.rotateOrder')
                meta=_meta(name,'jt-curve-joint-v1')
                for role,obj in (('curve',shape),('joint',j),('locator',loc),('root',g),('motionPath',path)):_link(meta,role,obj)
                out.joints.append(j);out.groups.append(_long(g));out.network.append(path);out.metadata.append(meta)
        out.changed=out.joints[:]
    return out

def split_controller_connection(source,target,factor=1.,direction='positive',limit=10000.,replace=False,prefix='channel'):
    cmds=commands();name_value(prefix);positive(limit,'截断上限')
    if not math.isfinite(factor) or direction not in ('positive','negative'):raise ValueError('倍率或方向无效。')
    for plug in (source,target):
        if '.' not in plug or not cmds.objExists(plug) or cmds.getAttr(plug,type=True) not in ('double','float','doubleLinear','doubleAngle','long','short','byte'):raise ValueError('两端应为有效的单值数值属性。')
    a,attr=source.split('.',1);a=resolve_nodes([a])[0];source=a+'.'+attr;b,attr=target.split('.',1);b=resolve_nodes([b])[0];target=b+'.'+attr;_editable(b)
    if source==target or cmds.getAttr(target,lock=True) or (not replace and cmds.listConnections(target,s=True,d=False)):raise ValueError('目标属性已锁定、已连接或与来源相同。')
    out=JTResult()
    with atomic_undo_group('创建正负方向通道连接'):
        scale=cmds.createNode('multiplyDivide',name=':'+prefix+'_factor');clamp=cmds.createNode('clamp',name=':'+prefix+'_clamp');cmds.connectAttr(source,scale+'.input1X');cmds.setAttr(scale+'.input2X',factor);cmds.connectAttr(scale+'.outputX',clamp+'.inputR');out.network=[scale,clamp]
        cmds.setAttr(clamp+'.minR',0. if direction=='positive' else -limit);cmds.setAttr(clamp+'.maxR',limit if direction=='positive' else 0.)
        output=clamp+'.outputR'
        if direction=='negative':
            invert=cmds.createNode('multiplyDivide',name=':'+prefix+'_negative');cmds.setAttr(invert+'.input2X',-1);cmds.connectAttr(output,invert+'.input1X');output=invert+'.outputX';out.network.append(invert)
        cmds.connectAttr(output,target,force=replace);_cycle([target]);out.changed=[target]
    return out

def follow_skin_compensated(surface='',orientation=False,uv_set='',nodes=None):
    cmds=commands();selected=resolve_nodes(nodes)
    if not surface:
        if len(selected)<2:raise ValueError('用户应先选择控制器，最后选择模型，或载入模型。')
        surface=selected[-1];selected=selected[:-1]
    shape=surface_shape(surface,('mesh',));targets=_transforms(selected)
    for n in targets:
        for meta in cmds.listConnections(n+'.message',s=False,d=True,type='network') or []:
            if cmds.attributeQuery('ubikRigType',node=meta,exists=True) and cmds.getAttr(meta+'.ubikRigType')=='jt-surface-follow-v1':raise ValueError('控制器已有本工程创建的补偿表面跟随。')
        if cmds.listRelatives(n,parent=True,fullPath=True) and shape.startswith(n+'|'):raise ValueError('控制器不能包含来源模型。')
        for joint in cmds.ls(cmds.listHistory(shape) or [],type='joint') or []:
            full=_long(joint)
            if full.startswith(n+'|'):raise ValueError('蒙皮骨骼位于控制器下方，表面跟随会形成循环。用户应使用独立的本地通道驱动骨骼。')
    out=JTResult()
    with atomic_undo_group('创建补偿模型表面跟随'):
        for n in targets:
            uid=_uid(n);name=n.rsplit('|',1)[-1];old_parent=cmds.listRelatives(n,parent=True,fullPath=True) or [];world=cmds.xform(n,q=True,ws=True,matrix=True);initial=cmds.getAttr(n+'.translate')[0]
            follow=cmds.createNode('transform',name=':'+name+'_follow');protect=cmds.createNode('transform',name=':'+name+'_protect',parent=follow);comp=cmds.createNode('transform',name=':'+name+'_compensate',parent=protect)
            from maya.api import OpenMaya as om
            local=om.MMatrix(cmds.getAttr(n+'.matrix'));cmds.xform(follow,ws=True,matrix=list(local.inverse()*om.MMatrix(world)))
            n=_long(cmds.parent(n,comp,relative=True)[0]);assert _uid(n)==uid
            # The position used for UV sampling is the visible control origin.
            sample=cmds.createNode('transform',name=':'+name+'_sample');cmds.xform(sample,ws=True,matrix=world);attachment=attach_follicles(shape,nodes=[sample],uv_set=uv_set);cmds.delete(attachment.network[-1]);follicle=attachment.network[0];follower=attachment.drivers[0];cmds.delete(sample)
            if orientation:cmds.parentConstraint(follower,follow,maintainOffset=True)
            else:cmds.pointConstraint(follower,follow,maintainOffset=True)
            cmds.setAttr(follower+'.visibility',False)
            subtract=cmds.createNode('plusMinusAverage',name=':'+name+'_translationDelta');cmds.setAttr(subtract+'.operation',2);cmds.setAttr(subtract+'.input3D[0]',*initial);cmds.connectAttr(n+'.translate',subtract+'.input3D[1]');cmds.connectAttr(subtract+'.output3D',comp+'.translate')
            meta=_meta(name,'jt-surface-follow-v1')
            for role,obj in (('control',n),('surface',shape),('follow',follow),('protect',protect),('compensate',comp),('follicle',follicle),('follower',follower),('delta',subtract)):_link(meta,role,obj)
            if old_parent:_link(meta,'previousParent',old_parent[0])
            _cycle([follow+'.translate',follow+'.rotate']);out.controls.append(n);out.groups.append(_long(follow));out.network.extend([follicle,subtract]);out.metadata.append(meta)
        out.changed=out.controls[:]+out.metadata
    return out

def set_jt_shape_color(index=13,nodes=None):
    cmds=commands()
    if isinstance(index,bool) or not isinstance(index,int) or not 0<=index<=31:raise ValueError('颜色索引应为 0–31。')
    targets=_transforms(nodes);shapes=[]
    for n in targets:
        found=cmds.listRelatives(n,shapes=True,noIntermediate=True,fullPath=True) or []
        if not found:raise ValueError('控制器没有形状。')
        for s in found:_editable(s,('overrideEnabled','overrideRGBColors','overrideColor'))
        shapes+=found
    with atomic_undo_group('设置曲线与曲面控制器颜色'):
        for s in shapes:cmds.setAttr(s+'.overrideEnabled',True);cmds.setAttr(s+'.overrideRGBColors',False);cmds.setAttr(s+'.overrideColor',index)
    return OperationResult(changed=shapes)

def _session(record=''):
    cmds=commands();candidates=resolve_nodes([record]) if record else (cmds.ls(type='network') or [])
    records=[n for n in candidates if cmds.nodeType(n)=='network' and cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='jt-shape-edit-v1']
    if len(records)!=1:raise ValueError('用户应载入唯一的形状编辑记录。')
    _editable(records[0]);return records[0]

def _edit_components(node):
    cmds=commands();_editable(node);shapes=cmds.listRelatives(node,shapes=True,noIntermediate=True,fullPath=True) or [];out=[]
    for s in shapes:
        if cmds.nodeType(s) not in ('nurbsCurve','nurbsSurface'):continue
        _editable(s)
        if cmds.listConnections(s+'.create',s=True,d=False):raise ValueError('控制器几何有输入连接，请先处理历史。')
        out+=cmds.ls(s+('.cv[*]' if cmds.nodeType(s)=='nurbsCurve' else '.cv[*][*]'),flatten=True)
    if not out:raise ValueError('控制器应包含可编辑的曲线或 NURBS 曲面。')
    return out

def start_controller_edit(nodes=None):
    cmds=commands();targets=_transforms(nodes)
    for meta in cmds.ls(type='network') or []:
        if cmds.attributeQuery('ubikRigType',node=meta,exists=True) and cmds.getAttr(meta+'.ubikRigType')=='jt-shape-edit-v1':raise ValueError('场景已有形状编辑记录，用户应先结束当前编辑。')
    for n in targets:_edit_components(n)
    with atomic_undo_group('开始逐个编辑控制器',restore_selection=False):
        meta=_meta('controller_edit','jt-shape-edit-v1');cmds.addAttr(meta,longName='currentIndex',attributeType='long',defaultValue=0)
        for i,n in enumerate(targets):_link(meta,'targets',n,i)
        cmds.selectMode(component=True);cmds.select(_edit_components(targets[0]),replace=True)
    return JTResult(metadata=[meta],controls=[targets[0]],changed=[meta])

def step_controller_edit(record='',direction='next'):
    cmds=commands();meta=_session(record);targets=_role(meta,'targets')
    if not targets or direction not in ('next','previous'):raise ValueError('编辑对象或切换方向无效。')
    index=(cmds.getAttr(meta+'.currentIndex')+(1 if direction=='next' else -1))%len(targets);components=_edit_components(targets[index])
    with atomic_undo_group('切换控制器形状编辑',restore_selection=False):cmds.setAttr(meta+'.currentIndex',index);cmds.selectMode(component=True);cmds.select(components,replace=True)
    return JTResult(metadata=[meta],controls=[targets[index]],changed=[targets[index]])

def finish_controller_edit(record=''):
    cmds=commands();meta=_session(record);targets=_role(meta,'targets')
    with atomic_undo_group('结束控制器形状编辑',restore_selection=False):cmds.selectMode(object=True);cmds.select(targets,replace=True);cmds.delete(meta)
    return OperationResult(changed=targets)
