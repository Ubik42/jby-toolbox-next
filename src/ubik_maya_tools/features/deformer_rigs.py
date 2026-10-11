"""Surface-bound cluster controls and per-CV native wire rigs.

All scene writes use undoable commands. Surface output positions move the
visible cluster control; pre-cluster geometry drives its independent pivot.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, resolve_nodes, node_edit_reason, plug_edit_reason
from .attachments import components, surface_shape, attach_follicles
from .deformers import edit_cluster_falloff
from .joints import positive, name_value
from .rig_helpers import _cube
from .spring_curves import _curve_shape


@dataclass
class DeformerRigResult(OperationResult):
    controls: list[str] = field(default_factory=list)
    deformers: list[str] = field(default_factory=list)
    groups: list[str] = field(default_factory=list)
    metadata: list[str] = field(default_factory=list)


def _editable(shape):
    cmds=commands(); parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    if node_edit_reason(shape) or node_edit_reason(parent):
        raise ValueError('变形来源来自引用或已锁定，请使用可编辑的模型或曲线。')
    geometry_input='inMesh' if cmds.nodeType(shape)=='mesh' else 'create'
    if cmds.getAttr(shape+'.'+geometry_input,lock=True):raise ValueError('来源 shape 的几何输入属性已锁定。')


def _meta(name,kind):
    cmds=commands(); node=cmds.createNode('network',name=':'+name+'_data')
    cmds.addAttr(node,longName='ubikRigType',dataType='string');cmds.setAttr(node+'.ubikRigType',kind,type='string')
    return node


def _link(meta,role,node,index=None):
    cmds=commands()
    if not cmds.attributeQuery(role,node=meta,exists=True):cmds.addAttr(meta,longName=role,attributeType='message',multi=index is not None)
    cmds.connectAttr(node+'.message',meta+'.'+role+(f'[{index}]' if index is not None else ''))


def _mark(node,meta):
    cmds=commands();cmds.addAttr(node,longName='ubikDeformerRig',attributeType='message');cmds.connectAttr(meta+'.message',node+'.ubikDeformerRig')


def _role(meta,role):
    cmds=commands();return cmds.ls(cmds.listConnections(meta+'.'+role,source=True,destination=False,shapes=True) or [],long=True) or []


def _control(name,position,size,parent,rotation=(0,0,0)):
    cmds=commands();guide=cmds.spaceLocator(name=':'+name+'_seed')[0]
    cmds.xform(guide,worldSpace=True,translation=position,rotation=rotation)
    control,outer=_cube(guide,size,suffix='_control',aligned=True)
    uid=cmds.ls(control,uuid=True)[0];outer=cmds.parent(outer,parent,absolute=True)[0]
    cmds.delete(guide);control=cmds.ls(uid,long=True)[0]
    cmds.setAttr(cmds.listRelatives(control,shapes=True,fullPath=True)[0]+'.overrideColor',22)
    return control,cmds.ls(outer,long=True)[0]


def _mesh_cluster_plan(items,mesh,uv_set):
    cmds=commands();selected=components(items,'vtx')
    if mesh:
        target=surface_shape(mesh,('mesh',))
        if any(shape!=target for shape,_ in selected):raise ValueError('所选顶点应来自载入的变形模型。')
    plans=[]
    for shape,index in selected:
        _editable(shape)
        chosen=uv_set or (cmds.polyUVSet(shape,query=True,currentUVSet=True) or [''])[0]
        if chosen not in (cmds.polyUVSet(shape,query=True,allUVSets=True) or []):raise ValueError('模型缺少指定 UV 集。')
        from maya.api import OpenMaya as om
        selection=om.MSelectionList();selection.add(shape);path=selection.getDagPath(0)
        vertex=om.MItMeshVertex(path);vertex.setIndex(index)
        us,vs,_=vertex.getUVs(chosen)
        if not len(us):raise ValueError('所选顶点缺少 UV，请先为模型创建 UV。')
        plans.append((shape,index,chosen,cmds.pointPosition(shape+f'.vtx[{index}]',world=True)))
    return plans


def create_bound_clusters(mesh='',radius=.5,mouth=False,control_size=1.0,prefix='cluster',uv_set='',items=None):
    cmds=commands();positive(radius,'影响半径');positive(control_size,'控制器大小比例');name_value(prefix)
    plans=_mesh_cluster_plan(items,mesh,uv_set);result=DeformerRigResult()
    with atomic_undo_group('创建表面跟随簇控制器'):
        for shape,index,chosen,position in plans:
            root=cmds.createNode('transform',name=':'+prefix+'_controls')
            hidden=cmds.createNode('transform',name=':'+prefix+'_hidden');cmds.setAttr(hidden+'.visibility',False)
            name=root.rsplit('|',1)[-1]+f'_{index}'
            control,outer=_control(name,position,radius*control_size,root)
            inner=cmds.listRelatives(control,parent=True,fullPath=True)[0]
            inverse=cmds.createNode('multiplyDivide',name=':'+name+'_counterTranslate')
            cmds.setAttr(inverse+'.input2',-1,-1,-1);cmds.connectAttr(control+'.translate',inverse+'.input1');cmds.connectAttr(inverse+'.output',inner+'.translate')
            cluster,handle=cmds.cluster(shape,relative=True,name=':'+name+'_cluster')
            # Maya stores a creation-time geometry matrix by default. A live
            # matrix keeps world-space controls correct after the body moves.
            cmds.connectAttr(shape+'.worldMatrix[0]',cluster+'.geomMatrix[0]')
            handle=cmds.parent(handle,hidden,absolute=True)[0];handle=cmds.ls(handle,long=True)[0]
            cmds.xform(handle,worldSpace=True,pivots=position)
            handle_shape=cmds.listRelatives(handle,shapes=True,fullPath=True)[0];cmds.setAttr(handle_shape+'.origin',*position)
            attachment=attach_follicles(shape,nodes=[outer],uv_set=chosen)
            # The source follows surface position without rotating the control axes.
            cmds.delete(attachment.network[-1]);cmds.pointConstraint(attachment.drivers[0],outer,maintainOffset=True)
            follower=cmds.ls(attachment.drivers[0],long=True)[0];cmds.setAttr(follower+'.visibility',False)
            follicle=attachment.network[0]
            pivot=cmds.createNode('follicle',name=':'+name+'_pivotShape',parent=hidden)
            cmds.setAttr(pivot+'.parameterU',cmds.getAttr(follicle+'.parameterU'));cmds.setAttr(pivot+'.parameterV',cmds.getAttr(follicle+'.parameterV'))
            cmds.setAttr(pivot+'.mapSetName',chosen,type='string')
            cmds.connectAttr(cluster+'.input[0].inputGeometry',pivot+'.inputMesh');cmds.connectAttr(shape+'.worldMatrix[0]',pivot+'.inputWorldMatrix')
            for attr in ('rotatePivot','scalePivot'):cmds.connectAttr(pivot+'.outTranslate',handle+'.'+attr)
            cmds.connectAttr(pivot+'.outTranslate',handle_shape+'.origin')
            for attr in ('translate','rotate','scale'):cmds.connectAttr(control+'.'+attr,handle+'.'+attr)
            cmds.addAttr(control,longName='clusterRadius',attributeType='double',minValue=.001,defaultValue=radius,keyable=True)
            cmds.addAttr(control,longName='mouthMode',attributeType='bool',defaultValue=mouth,keyable=True)
            edit_cluster_falloff(shape,radius=radius,mouth=mouth,nodes=[cluster])
            meta=_meta(name,'cluster-control-v1')
            for role,node in [('geometry',shape),('control',control),('deformer',cluster),('handle',handle),('root',root),('hidden',hidden),('follicle',follicle),('pivot',pivot),('follower',follower)]:_link(meta,role,node)
            cmds.addAttr(meta,longName='vertexIndex',attributeType='long',defaultValue=index)
            for node in (control,cluster,handle):_mark(node,meta)
            result.controls.append(control);result.deformers.append(cluster);result.groups.extend(cmds.ls([root,hidden],long=True));result.metadata.append(meta)
        result.changed=result.controls[:]
    return result


def _cluster_metas(nodes=None,mesh=''):
    cmds=commands()
    if mesh:
        shape=surface_shape(mesh,('mesh',));candidates=cmds.listConnections(shape+'.message',source=False,destination=True,type='network') or []
        metas=[m for m in candidates if cmds.attributeQuery('ubikRigType',node=m,exists=True) and cmds.getAttr(m+'.ubikRigType')=='cluster-control-v1']
        if not metas:raise ValueError('模型没有本工程生成的表面跟随簇。')
    else:
        metas=[]
        for node in resolve_nodes(nodes):
            if cmds.nodeType(node)=='network':found=[node]
            elif cmds.attributeQuery('ubikDeformerRig',node=node,exists=True):found=cmds.listConnections(node+'.ubikDeformerRig',source=True,destination=False) or []
            else:found=[]
            if len(found)!=1 or not cmds.attributeQuery('ubikRigType',node=found[0],exists=True) or cmds.getAttr(found[0]+'.ubikRigType')!='cluster-control-v1':raise ValueError('请选择本工程生成的表面跟随簇控制器或簇节点。')
            metas.extend(found)
    metas=list(dict.fromkeys(metas))
    if any(node_edit_reason(m) for m in metas):raise ValueError('簇配置来自引用或已锁定。')
    return metas


def refresh_bound_cluster_weights(nodes=None):
    cmds=commands();plans=[]
    for meta in _cluster_metas(nodes):
        control=_role(meta,'control')[0];shape=_role(meta,'geometry')[0];cluster=_role(meta,'deformer')[0]
        _editable(shape)
        plans.append((shape,cluster,cmds.getAttr(control+'.clusterRadius'),cmds.getAttr(control+'.mouthMode')))
    with atomic_undo_group('更新簇控制器影响范围'):
        for shape,cluster,radius,mouth in plans:edit_cluster_falloff(shape,radius=radius,mouth=mouth,nodes=[cluster])
    return OperationResult(changed=[p[1] for p in plans])


def reset_bound_cluster_pose(mesh='',nodes=None):
    cmds=commands();controls=[_role(meta,'control')[0] for meta in _cluster_metas(nodes,mesh)]
    for control in controls:
        for attr in ('translate','rotate','scale'):
            for axis in 'XYZ':
                reason=plug_edit_reason(control+'.'+attr+axis)
                if reason:raise ValueError(f'{control}.{attr}{axis}：{reason}')
    with atomic_undo_group('恢复簇控制器绑定姿态'):
        for control in controls:
            for attr,value in [('translate',0),('rotate',0),('scale',1)]:cmds.setAttr(control+'.'+attr,value,value,value)
    return OperationResult(changed=cmds.ls(controls,long=True))


def _curve_plans(nodes):
    cmds=commands();shapes=list(dict.fromkeys(_curve_shape(n) for n in resolve_nodes(nodes)))
    plans=[]
    for shape in shapes:
        _editable(shape);curve=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        cvs=cmds.ls(shape+'.cv[*]',flatten=True);points=[cmds.pointPosition(cv,world=True) for cv in cvs]
        lengths=[math.dist(a,b) for a,b in zip(points,points[1:]) if math.dist(a,b)>1e-6]
        if not lengths:raise ValueError('曲线点全部重合，无法创建控制器。')
        rotations=[]
        from maya.api import OpenMaya as om
        for i,p in enumerate(points):
            choices=[q for q in points[i+1:] if math.dist(p,q)>1e-6]
            if choices:x=om.MVector(*(b-a for a,b in zip(p,choices[0]))).normal()
            else:
                q=next(q for q in reversed(points[:i]) if math.dist(p,q)>1e-6);x=om.MVector(*(b-a for a,b in zip(q,p))).normal()
            up=om.MVector(0,1,0) if abs(x.y)<.999 else om.MVector(0,0,1)
            z=(x^up).normal();y=(z^x).normal()
            matrix=om.MMatrix([x.x,x.y,x.z,0,y.x,y.y,y.z,0,z.x,z.y,z.z,0,0,0,0,1])
            euler=om.MTransformationMatrix(matrix).rotation();rotations.append(tuple(math.degrees(v) for v in (euler.x,euler.y,euler.z)))
        plans.append((curve,shape,points,rotations,lengths[0]))
    return plans


def _build_cv_controls(plan,control_size,prefix,wire_mode=False):
    cmds=commands();curve,shape,points,rotations,spacing=plan
    root=cmds.createNode('transform',name=':'+prefix+'_controls');name=root.rsplit('|',1)[-1]
    meta=_meta(name,'curve-cv-controls-v1');_link(meta,'curve',curve);_link(meta,'root',root)
    controls=[];clusters=[]
    for i,(point,rotation) in enumerate(zip(points,rotations)):
        control,outer=_control(name+f'_{i:03d}',point,spacing*(.4 if wire_mode else .2)*control_size,root,rotation)
        cluster,handle=cmds.cluster(shape+f'.cv[{i}]',bindState=True,name=':'+name+f'_cv_{i:03d}')
        handle=cmds.parent(handle,control,absolute=True)[0];cmds.setAttr(handle+'.visibility',False)
        for attr in ('rotate','scale'):
            for axis in 'XYZ':cmds.setAttr(control+'.'+attr+axis,lock=True,keyable=False)
        cmds.setAttr(control+'.visibility',lock=True,keyable=False)
        for role,node in [('controls',control),('deformers',cluster),('handles',handle)]:_link(meta,role,node,i)
        _mark(control,meta);_mark(cluster,meta);controls.append(control);clusters.append(cluster)
    cmds.addAttr(controls[0],longName='distance',attributeType='double',minValue=0,defaultValue=spacing*1.5,keyable=True)
    color=cmds.listRelatives(controls[0],shapes=True,fullPath=True)[0];cmds.setAttr(color+'.overrideColor',13)
    return root,meta,controls,clusters


def create_curve_cv_controls(control_size=1.0,prefix='curveCV',nodes=None):
    cmds=commands();positive(control_size,'控制器大小比例');name_value(prefix);plans=_curve_plans(nodes);result=DeformerRigResult()
    with atomic_undo_group('创建曲线点控制器'):
        for plan in plans:
            root,meta,controls,clusters=_build_cv_controls(plan,control_size,prefix)
            result.controls.extend(controls);result.deformers.extend(clusters);result.groups.extend(cmds.ls(root,long=True));result.metadata.append(meta)
        result.changed=result.controls[:]
    return result


def create_wire_rig(mesh,control_size=1.0,dropoff=0.0,hide_curves=True,prefix='wire',nodes=None):
    cmds=commands();positive(control_size,'控制器大小比例');name_value(prefix)
    if isinstance(dropoff,bool) or not isinstance(dropoff,(int,float)) or not math.isfinite(dropoff) or dropoff<0:raise ValueError('衰减距离应为零或大于零的有限数值。')
    shape=surface_shape(mesh);_editable(shape);plans=_curve_plans(nodes)
    if hide_curves:
        for curve,*_ in plans:
            reason=plug_edit_reason(curve+'.visibility')
            if reason:raise ValueError('路径显示属性已锁定或有输入；用户可以关闭隐藏路径选项。')
    result=DeformerRigResult()
    with atomic_undo_group('创建线变形控制器绑定'):
        for plan in plans:
            curve=plan[0];root,meta,controls,clusters=_build_cv_controls(plan,control_size,prefix,wire_mode=True)
            wire=cmds.wire(shape,wire=curve,groupWithBase=False,envelope=1,crossingEffect=0,localInfluence=0,name=':'+prefix+'_deformer')[0]
            if dropoff:cmds.setAttr(controls[0]+'.distance',dropoff)
            cmds.connectAttr(controls[0]+'.distance',wire+'.dropoffDistance[0]')
            bases=cmds.listConnections(wire+'.baseWire[0]',source=True,destination=False,shapes=True) or []
            hidden=cmds.createNode('transform',name=':'+prefix+'_hidden');cmds.setAttr(hidden+'.visibility',False)
            for base in bases:
                transform=cmds.listRelatives(base,parent=True,fullPath=True)[0];cmds.parent(transform,hidden,absolute=True)
            if hide_curves:cmds.setAttr(curve+'.visibility',False)
            cmds.setAttr(meta+'.ubikRigType','wire-rig-v1',type='string');_link(meta,'geometry',shape);_link(meta,'wire',wire);_link(meta,'hidden',hidden);_mark(wire,meta)
            result.controls.extend(controls);result.deformers.extend(clusters+[wire]);result.groups.extend(cmds.ls([root,hidden],long=True));result.metadata.append(meta)
        result.changed=result.controls[:]
    return result
