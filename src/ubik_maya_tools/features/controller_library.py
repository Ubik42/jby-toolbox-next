"""Undoable controller hierarchies, pivots and geometric preset workflows."""
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .controller_shapes import preset,transformed
from .general import _curve_shapes
from .controllers import replace_controller_shapes
from .joints import name_value,positive
from .deformer_rigs import _meta,_link,_role

ORDERS=('xyz','yzx','zxy','xzy','yxz','zyx')
TRS=tuple(p+a for p in ('translate','rotate','scale') for a in 'XYZ')

@dataclass
class ControllerResult(OperationResult):
    controls:list[str]=field(default_factory=list)
    groups:list[str]=field(default_factory=list)
    joints:list[str]=field(default_factory=list)
    metadata:list[str]=field(default_factory=list)

def _long(node):return commands().ls(node,long=True)[0]
def _uid(node):return commands().ls(node,uuid=True)[0]
def _byid(uid):return commands().ls(uid,long=True)[0]
def _editable(node,attrs=()):
    cmds=commands()
    if node_edit_reason(node):raise ValueError('对象来自引用或已锁定：'+node)
    if cmds.objectType(node,isAType='dagNode'):
        from maya.api import OpenMaya as om
        for candidate in [node]+(cmds.listRelatives(node,shapes=True,fullPath=True) or []):
            selection=om.MSelectionList();selection.add(candidate)
            if om.MFnDagNode(selection.getDependNode(0)).isInstanced():raise ValueError('对象具有实例路径，请先解除实例：'+node)
    for a in attrs:
        plug=node+'.'+a
        if not cmds.getAttr(plug,settable=True) or cmds.listConnections(plug,s=True,d=False):raise ValueError('属性已锁定或有输入连接：'+plug)

def _transforms(nodes=None,attrs=()):
    cmds=commands();out=resolve_nodes(nodes)
    for n in out:
        if cmds.nodeType(n) not in ('transform','joint'):raise ValueError('请选择变换节点或关节。')
        _editable(n,attrs)
    return out

def _curves(node):
    shapes=_curve_shapes(node)
    if not shapes:raise ValueError('对象没有可见曲线形状：'+node)
    for s in shapes:
        _editable(s)
        for a in ('create','controlPoints'):
            if commands().getAttr(s+'.'+a,lock=True) or commands().listConnections(s+'.'+a,s=True,d=False):raise ValueError('曲线几何已锁定或有输入连接：'+s)
    return shapes

def _color(control,index):
    cmds=commands()
    if isinstance(index,bool) or not isinstance(index,int) or not 0<=index<=31:raise ValueError('颜色索引应为 0–31。')
    for s in _curve_shapes(control):cmds.setAttr(s+'.overrideEnabled',True);cmds.setAttr(s+'.overrideColor',index)

def _make(name,style,size=1.,axis='X',angle=0.,color=5):
    cmds=commands();paths=transformed(preset(style),size,axis,angle);control=cmds.createNode('transform',name=':'+name)
    if style=='circle':
        temp=cmds.circle(normal=(0,1,0),radius=size,constructionHistory=False)[0]
        shape=cmds.listRelatives(temp,shapes=True,fullPath=True)[0]
        cvs=cmds.ls(shape+'.cv[*]',flatten=True)
        points=transformed([[cmds.xform(cv,q=True,os=True,t=True) for cv in cvs]],1.,axis,angle)[0]
        for cv,p in zip(cvs,points):cmds.xform(cv,os=True,t=p)
        s=cmds.parent(shape,control,shape=True,relative=True)[0];cmds.rename(s,':'+control.rsplit('|',1)[-1]+'Shape');cmds.delete(temp);_color(control,color);return _long(control)
    for i,path in enumerate(paths):
        temp=cmds.curve(degree=1,point=path)
        shape=cmds.listRelatives(temp,shapes=True,fullPath=True)[0];s=cmds.parent(shape,control,shape=True,relative=True)[0]
        cmds.rename(s,':'+control.rsplit('|',1)[-1]+f'Shape{i+1}');cmds.delete(temp)
    _color(control,color);return _long(control)

def _pivot_preflight(node):
    cmds=commands();_editable(node)
    if cmds.attributeQuery('ubikPivotControl',node=node,exists=True):
        existing=cmds.listConnections(node+'.ubikPivotControl',s=True,d=False) or []
        if existing:return existing[0]
    _editable(node,('rotatePivotX','rotatePivotY','rotatePivotZ','scalePivotX','scalePivotY','scalePivotZ','visibility'))
    if cmds.attributeQuery('pivots',node=node,exists=True):
        if cmds.getAttr(node+'.pivots',type=True) not in ('bool','long','short','byte'):raise ValueError('已有 pivots 属性的类型不兼容。')
        _editable(node,('pivots',))
    return None

def _pivot(node):
    cmds=commands();existing=_pivot_preflight(node)
    if existing:return _long(existing)
    if not cmds.attributeQuery('pivots',node=node,exists=True):cmds.addAttr(node,longName='pivots',attributeType='bool',defaultValue=True,keyable=True)
    pivot_position=cmds.getAttr(node+'.rotatePivot')[0];scale_position=cmds.getAttr(node+'.scalePivot')[0]
    p=_make(node.rsplit('|',1)[-1]+'_pivot','locator',size=.25,color=22);p=cmds.parent(p,node,relative=True)[0];p=_long(p);cmds.setAttr(p+'.translate',*pivot_position)
    cmds.connectAttr(p+'.translate',node+'.rotatePivot')
    offset=tuple(s-r for s,r in zip(scale_position,pivot_position))
    if max(abs(v) for v in offset)>1e-8:
        add=cmds.createNode('plusMinusAverage',name=':'+node.rsplit('|',1)[-1]+'_scalePivotOffset');cmds.setAttr(add+'.input3D[1]',*offset);cmds.connectAttr(p+'.translate',add+'.input3D[0]');cmds.connectAttr(add+'.output3D',node+'.scalePivot')
    else:cmds.connectAttr(p+'.translate',node+'.scalePivot')
    cmds.connectAttr(node+'.pivots',p+'.visibility')
    if not cmds.attributeQuery('ubikPivotControl',node=node,exists=True):cmds.addAttr(node,longName='ubikPivotControl',attributeType='message')
    cmds.connectAttr(p+'.message',node+'.ubikPivotControl')
    for a in ('visibility',)+tuple('rotate'+a for a in 'XYZ')+tuple('scale'+a for a in 'XYZ'):cmds.setAttr(p+'.'+a,lock=True,keyable=False,channelBox=False)
    cmds.setAttr(node+'.visibility',lock=True,keyable=False,channelBox=False);return p

def add_controller_pivots(nodes=None):
    targets=_transforms(nodes)
    for n in targets:_pivot_preflight(n)
    with atomic_undo_group('添加可移动控制器轴心'):out=[_pivot(n) for n in targets]
    return ControllerResult(controls=out,changed=out)

def set_pivot_visibility(visible=True,nodes=None):
    cmds=commands();targets=_transforms(nodes)
    for n in targets:
        if not cmds.attributeQuery('ubikPivotControl',node=n,exists=True) or not (cmds.listConnections(n+'.ubikPivotControl',s=True,d=False) or []):raise ValueError('对象没有本工程创建的可移动轴心。')
        _editable(n,('pivots',))
    with atomic_undo_group('设置控制器轴心显示'):
        for n in targets:cmds.setAttr(n+'.pivots',bool(visible))
    return OperationResult(changed=targets)

def _record(node):
    cmds=commands();records=cmds.listConnections(node+'.message',s=False,d=True,type='network') or []
    records=list(dict.fromkeys(r for r in records if cmds.attributeQuery('ubikRigType',node=r,exists=True) and cmds.getAttr(r+'.ubikRigType')=='controller-library-v1'))
    if len(records)!=1:raise ValueError('请选择本工程创建的控制器或它的层级。')
    _editable(records[0]);return records[0]

def _matrix_driver(source,destination,parent=None):
    cmds=commands();name=destination.rsplit('|',1)[-1]
    decomposition=cmds.createNode('decomposeMatrix',name=':'+name+'_matrixDecompose')
    if parent:
        multiplication=cmds.createNode('multMatrix',name=':'+name+'_relativeMatrix');cmds.connectAttr(source+'.worldMatrix[0]',multiplication+'.matrixIn[0]');cmds.connectAttr(parent+'.worldInverseMatrix[0]',multiplication+'.matrixIn[1]');cmds.connectAttr(multiplication+'.matrixSum',decomposition+'.inputMatrix')
    else:cmds.connectAttr(source+'.worldMatrix[0]',decomposition+'.inputMatrix')
    cmds.connectAttr(destination+'.rotateOrder',decomposition+'.inputRotateOrder')
    for attr in ('Translate','Rotate','Scale','Shear'):cmds.connectAttr(decomposition+'.output'+attr,destination+'.'+attr[0].lower()+attr[1:])

def _joint(last,name,mode):
    cmds=commands();j=cmds.createNode('joint',name=':'+name+'_joint',parent=last)
    if mode=='constraint':
        uid=_uid(j);j=cmds.parent(j,world=True,absolute=True)[0];j=_byid(uid);cmds.setAttr(j+'.jointOrient',0,0,0);cmds.setAttr(j+'.segmentScaleCompensate',False);_matrix_driver(last,j)
    return _long(j)

def add_controller_joints(mode='parent',nodes=None):
    if mode not in ('parent','constraint'):raise ValueError('骨骼连接方式无效。')
    cmds=commands();records=list(dict.fromkeys(_record(n) for n in _transforms(nodes)));out=[]
    for r in records:_editable(_role(r,'last')[0])
    with atomic_undo_group('添加控制器骨骼'):
        for r in records:
            if cmds.attributeQuery('joint',node=r,exists=True) and _role(r,'joint'):raise ValueError('控制器已有关联骨骼。')
            last=_role(r,'last')[0];j=_joint(last,last.rsplit('|',1)[-1],mode);_link(r,'joint',j);out.append(j)
    return ControllerResult(joints=out,changed=out)

def _driver(root,last,name):
    cmds=commands();g=cmds.createNode('transform',name=':'+name+'_driver',parent=root)
    _matrix_driver(last,g,root);return _long(g)

def add_controller_driver_groups(nodes=None):
    cmds=commands();records=list(dict.fromkeys(_record(n) for n in _transforms(nodes)));out=[]
    for r in records:_editable(_role(r,'root')[0])
    with atomic_undo_group('添加控制器驱动组'):
        for r in records:
            if cmds.attributeQuery('driverGroup',node=r,exists=True) and _role(r,'driverGroup'):raise ValueError('控制器已有关联驱动组。')
            root=_role(r,'root')[0];last=_role(r,'last')[0];g=_driver(root,last,last.rsplit('|',1)[-1]);_link(r,'driverGroup',g);out.append(g)
    return ControllerResult(groups=out,changed=out)

def create_controllers(name='control',style='cube',layers=None,start=1,color=5,size=1.,axis='X',angle=0.,rotate_order='xyz',pivots=True,geo_vis=False,process='none',add_joint=False,joint_mode='parent',driver_group=False,nodes=None):
    cmds=commands();name_value(name);positive(size,'形状大小');transformed(preset(style),size,axis,angle)
    if rotate_order not in ORDERS or process not in ('none','constraint','skin') or joint_mode not in ('parent','constraint'):raise ValueError('旋转顺序或处理方式无效。')
    if isinstance(start,bool) or not isinstance(start,int) or start<0:raise ValueError('起始编号应为非负整数。')
    if not isinstance(color,int) or isinstance(color,bool) or not 0<=color<=31:raise ValueError('颜色索引应为 0–31。')
    layers=['CtrlEnv','CtrlExp','CtrlDrv','CtrlP','Ctrl','CtrlS'] if layers is None else list(layers)
    if len(layers)<2 or len(layers)>12 or len(set(layers))!=len(layers) or layers.count('Ctrl')!=1 or layers[0]=='Ctrl':raise ValueError('层级应有 2–12 个不同名称，包含一个 Ctrl，并在 Ctrl 之前保留偏移组。')
    for layer in layers:
        name_value(layer)
        if ':' in layer:raise ValueError('层级后缀应使用不含命名空间的名称。')
    inputs=nodes if nodes is not None else (cmds.ls(sl=True,long=True,objectsOnly=True) or [])
    targets=_transforms(inputs,TRS if process=='constraint' else ()) if inputs else []
    if process=='skin':
        if not targets:raise ValueError('蒙皮方式需要选择未蒙皮的多边形模型。')
        for n in targets:
            shapes=cmds.listRelatives(n,shapes=True,noIntermediate=True,fullPath=True) or []
            if len(shapes)!=1 or cmds.nodeType(shapes[0])!='mesh' or cmds.ls(cmds.listHistory(shapes[0]) or [],type='skinCluster'):raise ValueError('蒙皮方式需要一个未蒙皮的多边形形状。')
            _editable(shapes[0]);_editable(shapes[0],('inMesh',))
    out=ControllerResult();count=max(1,len(targets));padding=max(2,len(str(start+count-1)))
    with atomic_undo_group('创建多层控制器'):
        for i in range(count):
            prefix=name+(str(start+i).zfill(padding) if count>1 else '');chain=[];root=None;control=None
            for layer in layers:
                node=_make(prefix+'_'+layer,style,size,axis,angle,color) if layer=='Ctrl' else _long(cmds.createNode('transform',name=':'+prefix+'_'+layer))
                if chain:node=_long(cmds.parent(node,chain[-1],relative=True)[0])
                chain.append(node);cmds.setAttr(node+'.rotateOrder',ORDERS.index(rotate_order))
                if layer=='Ctrl':control=node
                if root is None:root=node
            last=chain[-1];meta=_meta(prefix,'controller-library-v1')
            for role,n in (('control',control),('root',root),('last',last)):_link(meta,role,n)
            for k,n in enumerate(chain):_link(meta,'layers',n,k)
            if targets:cmds.delete(cmds.parentConstraint(targets[i],root))
            if pivots:
                ci=layers.index('Ctrl')
                for n in chain[max(0,ci-1):min(len(chain),ci+2)]:_pivot(n)
            if geo_vis:cmds.addAttr(control,longName='geoVis',attributeType='bool',defaultValue=True,keyable=True)
            if add_joint or process=='skin':
                j=_joint(last,prefix,joint_mode);_link(meta,'joint',j);out.joints.append(j)
                if process=='skin':cmds.skinCluster(j,targets[i],toSelectedBones=True,maximumInfluences=1,name=':'+prefix+'_skin')
            if targets and process=='constraint':cmds.parentConstraint(last,targets[i],maintainOffset=True);cmds.scaleConstraint(last,targets[i],maintainOffset=True)
            if driver_group:g=_driver(root,last,prefix);_link(meta,'driverGroup',g);out.groups.append(g)
            out.controls.append(control);out.groups.append(root);out.metadata.append(meta)
        out.changed=out.controls[:]+out.metadata
    return out

def replace_preset_shapes(style='cube',size=1.,axis='X',angle=0.,nodes=None):
    targets=_transforms(nodes);transformed(preset(style),size,axis,angle)
    for n in targets:_curves(n)
    with atomic_undo_group('替换控制器预设形状'):
        temp=_make('__ubikPreset',style,size,axis,angle);result=replace_controller_shapes(temp,targets)
        if result.skipped:raise ValueError('；'.join(result.skipped.values()))
        commands().delete(temp)
    return result

def transform_preset_shapes(size=1.,axis='X',angle=0.,nodes=None):
    cmds=commands();targets=_transforms(nodes);plans=[]
    for n in targets:
        for s in _curves(n):
            cvs=cmds.ls(s+'.cv[*]',flatten=True);paths=transformed([[cmds.xform(cv,q=True,os=True,t=True) for cv in cvs]],size,axis,angle);plans.extend(zip(cvs,paths[0]))
    with atomic_undo_group('旋转缩放控制器形状'):
        for cv,p in plans:cmds.xform(cv,os=True,t=p)
    return OperationResult(changed=targets)

def set_controller_rotate_order(rotate_order='xyz',nodes=None):
    cmds=commands()
    if rotate_order not in ORDERS:raise ValueError('旋转顺序无效。')
    records=list(dict.fromkeys(_record(n) for n in _transforms(nodes)));targets=list(dict.fromkeys(n for r in records for n in _role(r,'layers')))
    for n in targets:_editable(n,('rotateOrder','rotateX','rotateY','rotateZ'))
    with atomic_undo_group('修改控制器层级旋转顺序'):
        for n in targets:cmds.xform(n,preserve=True,rotateOrder=rotate_order)
    return OperationResult(changed=targets)

def group_controller_objects(suffix='_Grp',nodes=None):
    cmds=commands();name_value('group'+suffix);targets=_transforms(nodes,TRS);uids=[_uid(n) for n in sorted(targets,key=lambda n:n.count('|'),reverse=True)];out=[]
    with atomic_undo_group('为物体创建偏移组'):
        for uid in uids:
            n=_byid(uid);parent=cmds.listRelatives(n,parent=True,fullPath=True) or [];name=n.rsplit('|',1)[-1]+suffix;g=cmds.createNode('transform',name=':'+name,**({'parent':parent[0]} if parent else {}));cmds.xform(g,ws=True,matrix=cmds.xform(n,q=True,ws=True,matrix=True));cmds.parent(n,g,absolute=True);out.append(_uid(g))
    return ControllerResult(groups=[_byid(u) for u in out],changed=[_byid(u) for u in out])

def combine_controller_shapes(nodes=None):
    cmds=commands();targets=_transforms(nodes)
    if len(targets)<2:raise ValueError('请按顺序选择至少两个控制器；第一个控制器接收形状。')
    plans=[]
    for i,n in enumerate(targets):
        shapes=_curves(n)
        if i:
            if cmds.listRelatives(n,children=True,type='transform') or cmds.listAttr(n,userDefined=True):raise ValueError('来源控制器有子层级或自定义属性，无法删除。')
            for obj in [n]+shapes:
                if cmds.listConnections(obj,s=True,d=True):raise ValueError('来源控制器有场景连接，无法删除。')
        plans.append(shapes)
    with atomic_undo_group('合并控制器曲线形状'):
        for n,shapes in zip(targets[1:],plans[1:]):
            for s in shapes:cmds.parent(s,targets[0],shape=True,relative=True)
            cmds.delete(n)
    return OperationResult(changed=[targets[0]])

def create_basic_controls(name='asset'):
    cmds=commands();name_value(name);out=ControllerResult()
    with atomic_undo_group('创建基础控制层级'):
        root=cmds.createNode('transform',name=':'+name);locenv=cmds.createNode('transform',name=':'+name+'_Loc_CtrlEnv',parent=root)
        loc=_make(name+'_Loc_Ctrl','four_arrow_circle');loc=_long(cmds.parent(loc,locenv,relative=True)[0]);movenv=cmds.createNode('transform',name=':'+name+'_Mov_CtrlEnv',parent=loc)
        mov=_make(name+'_Mov_Ctrl','circle',1.5);mov=_long(cmds.parent(mov,movenv,relative=True)[0]);mainenv=cmds.createNode('transform',name=':'+name+'_MainEnv',parent=mov)
        main=_make(name+'_Main','triangle',1.8);main=_long(cmds.parent(main,mainenv,relative=True)[0]);nt=cmds.createNode('transform',name=':'+name+'_NoTransform',parent=root);geo=cmds.createNode('transform',name=':'+name+'_Geometry',parent=nt)
        for n in (root,nt):
            for a in TRS:cmds.setAttr(n+'.'+a,lock=True,keyable=False,channelBox=False)
        for n in (loc,mov,main):cmds.setAttr(n+'.visibility',lock=True,keyable=False,channelBox=False)
        out.controls=[loc,mov,main];out.groups=cmds.ls([root,nt,geo],long=True);out.changed=out.controls[:]+out.groups
    return out

def create_controller_reference(name='Reference'):
    name_value(name)
    with atomic_undo_group('创建控制器参考定位器'):node=commands().spaceLocator(name=':'+name)[0]
    return OperationResult(changed=[_long(node)])
