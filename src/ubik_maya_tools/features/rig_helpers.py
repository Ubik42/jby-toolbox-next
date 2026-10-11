"""Independent IK, distributed control channels and secondary twist systems."""
from dataclasses import dataclass, field
import math

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, plug_edit_reason, resolve_nodes
from .joints import positive


@dataclass
class RigResult(OperationResult):
    controls: list[str] = field(default_factory=list)
    groups: list[str] = field(default_factory=list)
    handles: list[str] = field(default_factory=list)
    joints: list[str] = field(default_factory=list)
    attributes: list[str] = field(default_factory=list)


def _transforms(nodes=None,allow_referenced=False):
    cmds=commands(); targets=resolve_nodes(nodes)
    for node in targets:
        if not cmds.objectType(node,isAType='transform') or node_edit_reason(node,allow_referenced=allow_referenced):
            raise ValueError(f'请选择可编辑的变换节点：{node}')
        if len(cmds.ls(cmds.ls(node,uuid=True)[0],long=True))!=1:
            raise ValueError(f'节点存在多个实例路径：{node}')
    return targets


def _check(node,attributes,allow_referenced=False):
    for attr in attributes:
        reason=plug_edit_reason(node+'.'+attr,allow_referenced=allow_referenced)
        if reason: raise ValueError(f'{node}.{attr}：{reason}')


def _leaf(node): return ':'+node.rsplit('|',1)[-1]


def _current(uid): return commands().ls(uid,long=True)[0]


def _cube(node,radius,suffix='Con',aligned=False,double_group=True):
    cmds=commands()
    points=[(.5,.5,.5),(.5,.5,-.5),(.5,-.5,-.5),(.5,-.5,.5),(.5,.5,.5),
            (-.5,.5,.5),(-.5,.5,-.5),(.5,.5,-.5),(.5,-.5,-.5),(-.5,-.5,-.5),
            (-.5,.5,-.5),(-.5,.5,.5),(-.5,-.5,.5),(-.5,-.5,-.5),(-.5,-.5,.5),(.5,-.5,.5)]
    control=cmds.curve(name=_leaf(node)+suffix,degree=1,point=[tuple(v*radius for v in p) for p in points])
    uid=cmds.ls(control,uuid=True)[0]
    group=cmds.group(control,name=_leaf(node)+suffix+'Grp')
    if double_group: group=cmds.group(group,name=_leaf(node)+suffix+'GrpA')
    if aligned: cmds.delete(cmds.parentConstraint(node,group,maintainOffset=False))
    else: cmds.delete(cmds.pointConstraint(node,group,maintainOffset=False))
    control=_current(uid); shape=cmds.listRelatives(control,shapes=True,fullPath=True)[0]
    tokens=node.rsplit('|',1)[-1].rsplit(':',1)[-1].split('_'); side=tokens[1].lower() if len(tokens)>1 else ''
    cmds.setAttr(shape+'.overrideEnabled',True); cmds.setAttr(shape+'.overrideColor',22 if side=='l' else 13 if side=='r' else 6)
    return control,cmds.ls(group,long=True)[0]


def create_ik_controls(radius=1.0,method='constraint',nodes=None):
    cmds=commands(); positive(radius,'控制器大小')
    if method not in {'constraint','parent'}: raise ValueError('请选择父子约束或父子关系。')
    targets=_transforms(nodes); identities=[cmds.ls(n,uuid=True)[0] for n in targets]
    for node in targets:
        _check(node,[f'{a}{x}' for a in ('translate','rotate') for x in 'XYZ'])
        _check(node,['offsetParentMatrix'])
    result=RigResult()
    with atomic_undo_group('创建 IK 控制器'):
        for uid in identities:
            node=_current(uid); control,group=_cube(node,radius)
            if method=='constraint': cmds.parentConstraint(control,node,maintainOffset=True)
            else: cmds.parent(node,control,absolute=True)
            result.controls.append(control); result.groups.append(group)
        result.changed=result.controls[:]
    return result


def _segments(nodes,owned_twist=False):
    cmds=commands(); roots=_transforms(nodes); pairs=[]
    for root in roots:
        children=cmds.listRelatives(root,children=True,type='joint',fullPath=True) or []
        if owned_twist and cmds.attributeQuery('ubikTwistMembers',node=root,exists=True):
            owned=cmds.ls(cmds.listConnections(root+'.ubikTwistMembers',source=True,destination=False) or [],long=True)
            children=[c for c in children if c not in owned]
        if cmds.nodeType(root)!='joint' or len(children)!=1:
            raise ValueError(f'每个起始关节需要一个直接子关节：{root}')
        end=children[0]
        _transforms([end])
        if any(other==end or root.startswith(other+'|') for other in roots if other!=root):
            raise ValueError('所选骨骼段重叠。请分别处理。')
        start=cmds.xform(root,query=True,worldSpace=True,translation=True)
        stop=cmds.xform(end,query=True,worldSpace=True,translation=True)
        if math.dist(start,stop)<1e-6: raise ValueError('骨骼段长度应大于零。')
        pairs.append((root,end,start,stop))
    return pairs


def create_single_ik(radius=1.0,master='',master_aux='',nodes=None):
    cmds=commands(); positive(radius,'控制器大小'); pairs=_segments(nodes)
    if master and not master_aux:
        resolved_master=_transforms([master])[0]
        legacy_aux=resolved_master.rsplit('|',1)[-1]+'_LocAll'
        if cmds.objExists(legacy_aux): master_aux=legacy_aux
    masters=[]
    for name in (master,master_aux):
        if name:
            node=_transforms([name])[0]
            if any(node==root or node.startswith(root+'|') for root,_,_,_ in pairs):
                raise ValueError('总控制器应位于绑定骨骼段之外。')
            positive(cmds.getAttr(node+'.scaleX'),'总控制器 X 缩放'); masters.append(node)
    for root,end,_,_ in pairs:
        _check(root,[f'{a}{x}' for a in ('translate','rotate') for x in 'XYZ']+['scaleX','offsetParentMatrix'])
        _check(end,[f'rotate{x}' for x in 'XYZ'])
        local=cmds.getAttr(end+'.translate')[0]
        if abs(local[1])+abs(local[2])>1e-5 or abs(local[0])<1e-6:
            raise ValueError('单段拉伸需要子关节沿父关节的 X 轴排列。')
        if abs(cmds.getAttr(root+'.scaleX')-1)>1e-6:
            raise ValueError('起始关节的 X 缩放应为 1。')
    result=RigResult()
    with atomic_undo_group('创建单段双控制器 IK'):
        # Maya lazily creates these defaults outside ikHandle's own undo record.
        # Explicit creation places every initially missing default in this chunk.
        for solver_type in ('ikSCsolver','ikSplineSolver','hikSolver'):
            if not cmds.ls(type=solver_type): cmds.createNode(solver_type,name=':'+solver_type)
        for root,end,_,_ in pairs:
            solver=cmds.createNode('ikRPsolver',name=_leaf(root)+'_RPSolver')
            handle,_=cmds.ikHandle(name=_leaf(root)+'_IK',startJoint=root,endEffector=end,solver=solver)
            start_control,start_group=_cube(root,radius,'_con0',True,False)
            end_control,end_group=_cube(root,radius,'_con1',True,False)
            cmds.xform(end_group,worldSpace=True,translation=cmds.xform(handle,query=True,worldSpace=True,translation=True))
            cmds.parentConstraint(start_control,root,maintainOffset=True)
            cmds.parentConstraint(end_control,handle,maintainOffset=True)
            distance=cmds.createNode('distanceBetween',name=_leaf(root)+'_stretchDistance')
            cmds.connectAttr(start_control+'.worldMatrix[0]',distance+'.inMatrix1')
            cmds.connectAttr(end_control+'.worldMatrix[0]',distance+'.inMatrix2')
            rest=cmds.getAttr(distance+'.distance'); denominator=rest
            for index,node in enumerate(masters):
                mult=cmds.createNode('multDoubleLinear',name=_leaf(root)+f'_globalScale{index}')
                if isinstance(denominator,str): cmds.connectAttr(denominator,mult+'.input1')
                else: cmds.setAttr(mult+'.input1',denominator/cmds.getAttr(node+'.scaleX'))
                # Normalize every optional scale against its value at construction.
                if isinstance(denominator,str):
                    norm=cmds.createNode('multDoubleLinear',name=_leaf(root)+f'_scaleNormalize{index}')
                    cmds.connectAttr(node+'.scaleX',norm+'.input1'); cmds.setAttr(norm+'.input2',1/cmds.getAttr(node+'.scaleX'))
                    cmds.connectAttr(norm+'.output',mult+'.input2')
                else: cmds.connectAttr(node+'.scaleX',mult+'.input2')
                denominator=mult+'.output'
            divide=cmds.createNode('multiplyDivide',name=_leaf(root)+'_stretchRatio'); cmds.setAttr(divide+'.operation',2)
            cmds.connectAttr(distance+'.distance',divide+'.input1X')
            if isinstance(denominator,str): cmds.connectAttr(denominator,divide+'.input2X')
            else: cmds.setAttr(divide+'.input2X',denominator)
            cmds.addAttr(end_control,longName='strech',attributeType='double',minValue=.1,maxValue=10,defaultValue=5,keyable=True)
            cmds.addAttr(end_control,longName='strechLimit',attributeType='double',minValue=.01,maxValue=5,defaultValue=.5,keyable=True)
            upper=cmds.createNode('condition',name=_leaf(root)+'_stretchMaximum'); cmds.setAttr(upper+'.operation',4)
            cmds.connectAttr(divide+'.outputX',upper+'.firstTerm'); cmds.connectAttr(divide+'.outputX',upper+'.colorIfTrueR')
            cmds.connectAttr(end_control+'.strech',upper+'.secondTerm'); cmds.connectAttr(end_control+'.strech',upper+'.colorIfFalseR')
            lower=cmds.createNode('condition',name=_leaf(root)+'_stretchMinimum'); cmds.setAttr(lower+'.operation',2)
            cmds.connectAttr(upper+'.outColorR',lower+'.firstTerm'); cmds.connectAttr(upper+'.outColorR',lower+'.colorIfTrueR')
            cmds.connectAttr(end_control+'.strechLimit',lower+'.secondTerm'); cmds.connectAttr(end_control+'.strechLimit',lower+'.colorIfFalseR')
            cmds.connectAttr(lower+'.outColorR',root+'.scaleX')
            hidden=cmds.group(handle,name=_leaf(root)+'_DoNotMove'); cmds.setAttr(hidden+'.visibility',False); cmds.setAttr(hidden+'.visibility',lock=True)
            result.controls.extend([start_control,end_control]); result.groups.extend([start_group,end_group,cmds.ls(hidden,long=True)[0]])
            result.handles.extend(cmds.ls(handle,long=True)); result.attributes.extend([end_control+'.strech',end_control+'.strechLimit'])
        result.changed=result.controls[:]
    return result


def distribute_channels(start,end,channel='rotate',axes='XYZ',nodes=None):
    cmds=commands(); targets=_transforms(nodes); start,end=_transforms([start,end])
    if channel not in {'rotate','scale'}: raise ValueError('请选择旋转或缩放。')
    axes=''.join(dict.fromkeys(axes.upper()))
    if not axes or any(a not in 'XYZ' for a in axes): raise ValueError('轴向应包含 X、Y 或 Z。')
    for target in targets:
        if any(c==target or c.startswith(target+'|') for c in (start,end)):
            raise ValueError('两端控制器应位于被控制物体的层级之外。')
        _check(target,[f'{a}{x}' for a in ('translate','rotate','scale') for x in 'XYZ']+['offsetParentMatrix'])
        upstream=cmds.ls(cmds.listHistory(start,allConnections=True) or [],long=True)+cmds.ls(cmds.listHistory(end,allConnections=True) or [],long=True)
        if target in upstream: raise ValueError('被控制物体是两端控制器的上游。')
    identities=[cmds.ls(t,uuid=True)[0] for t in targets]; result=RigResult()
    with atomic_undo_group('整合控制器属性'):
        for i,uid in enumerate(identities):
            target=_current(uid); leaf=_leaf(target); parent=cmds.listRelatives(target,parent=True,fullPath=True) or []
            pivot=cmds.xform(target,query=True,worldSpace=True,rotatePivot=True)
            group=cmds.createNode('transform',name=leaf+('Rot' if channel=='rotate' else 'Scl'),**({'parent':parent[0]} if parent else {}))
            cmds.parent(target,group,absolute=True); group=cmds.ls(group,long=True)[0]
            cmds.xform(group,worldSpace=True,pivots=pivot)
            bias_name=('rotBias' if channel=='rotate' else 'sclBias')+str(i)
            while cmds.attributeQuery(bias_name,node=end,exists=True): bias_name+='A'
            t=(i+1)/(len(targets)+1); bias=t*t*(3-2*t)
            cmds.addAttr(end,longName=bias_name,attributeType='double',minValue=0,maxValue=1,defaultValue=bias,keyable=True)
            plug=end+'.'+bias_name
            for axis in axes:
                blend=cmds.createNode('blendTwoAttr',name=leaf+'_'+channel+axis+'Blend')
                cmds.connectAttr(start+'.'+channel+axis,blend+'.input[0]'); cmds.connectAttr(end+'.'+channel+axis,blend+'.input[1]')
                cmds.connectAttr(plug,blend+'.attributesBlender'); cmds.connectAttr(blend+'.output',group+'.'+channel+axis)
            result.groups.append(group); result.attributes.append(plug)
        result.changed=result.groups[:]
    return result


def distribute_rotation(start,end,axes='XYZ',nodes=None): return distribute_channels(start,end,'rotate',axes,nodes)


def distribute_scale(start,end,axes='XYZ',nodes=None): return distribute_channels(start,end,'scale',axes,nodes)


def create_twist_joints(count=3,nodes=None):
    cmds=commands()
    if isinstance(count,bool) or not isinstance(count,int) or not 1<=count<=1000: raise ValueError('关节段数应为 1 到 1000 的整数。')
    pairs=_segments(nodes,owned_twist=True); result=RigResult(); previous={}
    for root,_,_,_ in pairs:
        _check(root,['radius'])
        if cmds.attributeQuery('subBnnum',node=root,exists=True):
            if not cmds.attributeQuery('ubikTwistMembers',node=root,exists=True):
                raise ValueError('该关节已有外部次级系统。请先确认原系统的节点范围。')
            members=cmds.ls(cmds.listConnections(root+'.ubikTwistMembers',source=True,destination=False) or [],long=True)
            expected=set(cmds.ls(cmds.listConnections(root+'.subBnnum',source=False,destination=True) or [],long=True))
            if not members or set(members)!=expected: raise ValueError('次级系统的所属节点记录不完整。')
            for member in members:
                if node_edit_reason(member) or cmds.listConnections(member,type='skinCluster'):
                    raise ValueError('原次级关节已锁定、来自引用或用于蒙皮。请先处理这些连接。')
                children=cmds.listRelatives(member,children=True,fullPath=True) or []
                downstream=cmds.ls(cmds.listConnections(member,source=False,destination=True) or [],long=True)
                if any(n not in members+[root] for n in children+downstream):
                    raise ValueError(f'原次级系统已有外部子节点或输出连接：{member} -> {children+downstream}')
            previous[root]=members
    with atomic_undo_group('创建次级扭曲关节'):
        for root,end,start,stop in pairs:
            if root in previous:
                cmds.delete(previous[root]); cmds.setAttr(root+'.subBnnum',lock=False); cmds.setAttr(root+'.subBnnum',count)
            else:
                cmds.addAttr(root,longName='subBnnum',attributeType='long',defaultValue=count)
                cmds.addAttr(root,longName='ubikTwistMembers',attributeType='message',multi=True)
            cmds.setAttr(root+'.radius',.01); cmds.setAttr(root+'.subBnnum',lock=True)
            member_index=0
            for i in range(count):
                cmds.select(clear=True); ratio=(i+.5)/count
                joint=cmds.joint(name=_leaf(root)+f'_BJT{i}',position=[a+(b-a)*ratio for a,b in zip(start,stop)])
                cmds.delete(cmds.orientConstraint(root,joint)); joint=cmds.parent(joint,root,absolute=True)[0]
                cmds.makeIdentity(joint,apply=True,rotate=True)
                joint=cmds.ls(joint,long=True)[0]
                mult=cmds.createNode('multDoubleLinear',name=_leaf(root)+f'_twist{i}')
                cmds.connectAttr(root+'.rotateX',mult+'.input1'); cmds.setAttr(mult+'.input2',-(count-i-1)/count)
                cmds.connectAttr(mult+'.output',joint+'.rotateX')
                conversions=cmds.listConnections(mult,source=True,destination=True,type='unitConversion') or []
                for node in [joint,mult]+list(dict.fromkeys(conversions)):
                    cmds.addAttr(node,longName='num',attributeType='long'); cmds.connectAttr(root+'.subBnnum',node+'.num'); cmds.setAttr(node+'.num',lock=True)
                    cmds.connectAttr(node+'.message',root+f'.ubikTwistMembers[{member_index}]'); member_index+=1
                result.joints.append(joint)
        result.changed=result.joints[:]
    return result
