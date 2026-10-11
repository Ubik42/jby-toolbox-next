"""Explicit Spring Magic pose restoration, rotation reset and chain straightening."""
import math
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group
from .animation_capture import CaptureResult

TRS=[k+a for k in ('translate','rotate','scale') for a in 'XYZ']

def _editable(nodes,attrs,key):
    cmds=commands();inputs={}
    for n in nodes:
        if node_edit_reason(n,allow_referenced=True):raise ValueError('姿态对象已锁定。')
        for a in attrs:
            plug=n+'.'+a
            if cmds.getAttr(plug,lock=True):raise ValueError('姿态通道已锁定。')
            source=cmds.listConnections(plug,s=True,d=False,p=True) or []
            if source and (not key or any(not cmds.nodeType(p.split('.')[0]).startswith('animCurve') for p in source)):raise ValueError('姿态通道带有输入。普通动画曲线需要启用设置关键帧，约束和动画层需要使用独立代理。')
            inputs[plug]=source[0] if source else None
    return inputs

def _write_values(n,attrs,values,key):
    cmds=commands()
    for a,v in zip(attrs,values):
        if key:cmds.setKeyframe(n,at=a,time=cmds.currentTime(q=True),value=v)
        else:cmds.setAttr(n+'.'+a,v)
    if key:cmds.currentTime(cmds.currentTime(q=True))

def reset_spring_pose(mode='rotate',hierarchy=False,key_pose=False,nodes=None):
    if mode not in ('rotate','legacy','straight'):raise ValueError('骨骼姿态处理方式无效。')
    cmds=commands();selected=resolve_nodes(nodes)
    if any(cmds.nodeType(n)!='joint' for n in selected):raise ValueError('用户需要选择骨骼。')
    joints=list(selected)
    if hierarchy:
        for n in selected:joints+=cmds.listRelatives(n,allDescendents=True,type='joint',fullPath=True) or []
    joints=sorted(set(joints),key=lambda n:(n.count('|'),n));attrs=['rotate'+a for a in 'XYZ']
    if mode=='legacy':attrs+=['jointOrient'+a for a in 'XYZ']+['rotateAxis'+a for a in 'XYZ']
    result=CaptureResult();children={};directions={}
    if mode=='straight':
        from .spring_solver import _matrix,_position,_inverse,_point,_state,_write,_aim,_put,_axis
        from ..core.spring_geometry import sub,unit,mul,add,length
        for n in joints:
            tips=cmds.listRelatives(n,children=True,type='joint',fullPath=True) or []
            if len(tips)>1:raise ValueError('拉直操作需要单条骨链，所选骨骼有多个直接子骨骼。')
            if not tips:result.skipped[n]='末端骨骼保留。';continue
            children[n]=tips[0];parent=cmds.listRelatives(n,parent=True,fullPath=True) or []
            direction=sub(_position(tips[0]),_position(n))
            if length(direction)<1e-7:raise ValueError('相邻骨骼位置相同，工具无法确定拉直方向。')
            directions[n]=directions[parent[0]] if parent and parent[0] in directions else unit(direction)
        if not children:raise ValueError('选择中没有具有子骨骼的可拉直骨段。')
    _editable(list(children) if mode=='straight' else joints,attrs,key_pose)
    with atomic_undo_group('清零骨骼姿态或拉直骨链'):
        if mode!='straight':
            for n in joints:_write_values(n,attrs,[0.]*len(attrs),key_pose);result.changed.append(n)
        else:
            temporary=cmds.createNode('transform',name=':ubikSpringPoseCalculation');target=cmds.createNode('transform',name='springPoseTarget',parent=temporary)
            try:
                for n,tip in children.items():
                    parent=cmds.listRelatives(n,parent=True,fullPath=True) or [];clone=cmds.createNode('joint',name=':springPoseJoint',parent=parent[0] if parent else temporary);clone=cmds.ls(clone,long=True)[0]
                    try:
                        for a in 'XYZ':
                            source=cmds.listConnections(clone+'.inverseScale'+a,s=True,d=False,p=True) or []
                            if source:cmds.disconnectAttr(source[0],clone+'.inverseScale'+a)
                        cmds.setAttr(clone+'.inheritsTransform',cmds.getAttr(n+'.inheritsTransform'));state=_state(n);_write(clone,state);base=_position(n);endpoint=_position(tip);aim=unit(_point(endpoint,_inverse(_matrix(n))));localup=(0.,0.,1.) if abs(aim[1])>.99 else (0.,1.,0.);up=_axis(localup,_matrix(n))
                        from maya.api import OpenMaya as om
                        angle=math.pi/180 if cmds.currentUnit(q=True,angle=True)=='deg' else 1.;rotate_axis=om.MEulerRotation(*(v*angle for v in state['rotateAxis'])).asMatrix()
                        _put(target,add(base,mul(directions[n],length(sub(endpoint,base)))));_aim(clone,[target],[1.],aim,localup,up,rotate_axis);values=cmds.getAttr(clone+'.rotate')[0];_write_values(n,attrs,values,key_pose);result.changed.append(n)
                    finally:
                        if cmds.objExists(clone):cmds.delete(clone)
            finally:
                if cmds.objExists(temporary):cmds.delete(temporary)
    result.message=f'工具已处理 {len(result.changed)} 个骨骼，'+('原骨骼方向已保留。' if mode!='legacy' else '旋转、jointOrient和rotateAxis已清零。');return result

def restore_spring_bind_pose(pose='',global_pose=True,key_pose=False,nodes=None):
    cmds=commands();objects=resolve_nodes(nodes);poses=[]
    if pose:
        poses=resolve_nodes([pose])
        if cmds.nodeType(poses[0])!='dagPose' or not cmds.getAttr(poses[0]+'.bindPose'):raise ValueError('用户指定的节点需要是绑定姿态记录。')
    else:
        for n in objects:
            found=cmds.dagPose(n,q=True,bindPose=True) or []
            if not found:
                for skin in cmds.ls(cmds.listHistory(n) or [],type='skinCluster') or []:found+=cmds.listConnections(skin+'.bindPose',s=True,d=False,type='dagPose') or []
            found=list(dict.fromkeys(found))
            if len(found)!=1:raise ValueError('所选对象没有唯一的绑定姿态。用户需要指定已有的绑定姿态节点。')
            poses+=found
    poses=list(dict.fromkeys(poses));members=[]
    for p in poses:
        if node_edit_reason(p,allow_referenced=True):raise ValueError('绑定姿态记录已锁定。')
        members+=resolve_nodes(cmds.dagPose(p,q=True,members=True) or [])
    members=sorted(set(members),key=lambda n:(n.count('|'),n))
    targets=list(members)
    if global_pose:
        for n in members:
            parent=cmds.listRelatives(n,parent=True,fullPath=True) or []
            while parent:
                if parent[0] not in targets:targets.append(parent[0])
                parent=cmds.listRelatives(parent[0],parent=True,fullPath=True) or []
    targets=sorted(set(targets),key=lambda n:(n.count('|'),n));inputs=_editable(targets,TRS+['shearXY','shearXZ','shearYZ'],key_pose)
    if global_pose and any(cmds.listConnections(n+'.offsetParentMatrix',s=True,d=False) for n in targets):raise ValueError('绑定姿态对象带有偏移矩阵输入。用户需要关闭恢复世界绑定位置。')
    before=cmds.currentTime(q=True)
    with atomic_undo_group('恢复骨骼绑定姿态'):
        for plug,source in inputs.items():
            if source:cmds.disconnectAttr(source,plug)
        for p in poses:cmds.dagPose(p,restore=True,**({'global':True} if global_pose else {}))
        if any(cmds.dagPose(p,q=True,atPose=True,**{'global':global_pose}) for p in poses):raise ValueError('Maya未能恢复完整绑定姿态。工具已恢复原场景，用户需要检查骨架设置。')
        values={plug:cmds.getAttr(plug) for plug in inputs}
        for plug,source in inputs.items():
            if source:cmds.connectAttr(source,plug)
        if key_pose:
            for plug,value in values.items():cmds.setKeyframe(plug,time=before,value=value)
            cmds.currentTime(before)
    return CaptureResult(changed=targets,message=f'工具已从 {len(poses)} 项记录恢复 {len(targets)} 个对象的绑定姿态。')
