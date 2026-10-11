"""Build full IK/FK chains with stretch, elbow pin, pole follow and scene metadata."""
from dataclasses import dataclass,field
import json
import math

from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from .rig_helpers import _check,_cube,_current,_leaf,_transforms
from .fk import create_fk_controls
from .joints import positive


@dataclass
class IKFKResult(OperationResult):
    metadata: list[str]=field(default_factory=list)
    bind_joints: list[list[str]]=field(default_factory=list)
    ik_joints: list[list[str]]=field(default_factory=list)
    fk_joints: list[list[str]]=field(default_factory=list)
    fk_controls: list[list[str]]=field(default_factory=list)
    ik_controls: list[str]=field(default_factory=list)
    pole_controls: list[str]=field(default_factory=list)
    switch_controls: list[str]=field(default_factory=list)
    handles: list[str]=field(default_factory=list)
    groups: list[str]=field(default_factory=list)


def chain_nodes(root,segments):
    cmds=commands(); chain=[root]
    for _ in range(segments):
        children=cmds.listRelatives(chain[-1],children=True,type='joint',fullPath=True) or []
        if len(children)!=1: raise ValueError(f'骨骼链需要一个明确的直接子关节：{chain[-1]}')
        chain.append(children[0])
    return chain


def _position(node): return commands().xform(node,query=True,worldSpace=True,translation=True)


def pole_position(points,distance=None,fallback=(0,1,0)):
    from maya.api import OpenMaya as om
    start=om.MVector(*points[0]); end=om.MVector(*points[-1]); axis=end-start
    middle=om.MVector(*points[1 if len(points)<=3 else 2])
    if axis.length()<1e-8: raise ValueError('起点与终点距离过小，无法确定极向量。')
    projected=start+axis*((middle-start)*axis/(axis*axis)); normal=middle-projected
    if normal.length()<max(1e-8,axis.length()*1e-6):
        normal=om.MVector(*fallback); normal-=axis*(normal*axis/(axis*axis))
        if normal.length()<1e-8:
            normal=om.MVector(0,0,1); normal-=axis*(normal*axis/(axis*axis))
    length=distance or sum(math.dist(a,b) for a,b in zip(points,points[1:]))*.5
    return list(middle+normal.normal()*length)


def _message(meta,role,nodes):
    cmds=commands(); cmds.addAttr(meta,longName=role,attributeType='message',multi=True)
    for i,node in enumerate(nodes): cmds.connectAttr(node+'.message',meta+f'.{role}[{i}]')


def role_nodes(meta,role):
    cmds=commands(); result=[]
    for index in cmds.getAttr(meta+'.'+role,multiIndices=True) or []:
        nodes=cmds.listConnections(meta+f'.{role}[{index}]',source=True,destination=False) or []
        if len(nodes)!=1: raise ValueError(f'系统节点关联已损坏：{role}[{index}]')
        found=cmds.ls(nodes[0],long=True)
        if len(found)!=1: raise ValueError('系统节点名称不明确。')
        result.append(found[0])
    return result


def _duplicate_chain(chain,suffix,group):
    cmds=commands(); result=[]
    for i,joint in enumerate(chain):
        node=cmds.duplicate(joint,parentOnly=True,name=_leaf(joint)+suffix)[0]
        node=cmds.parent(node,result[-1] if result else group,relative=True)[0]
        cmds.setAttr(node+'.radius',.01); result.append(cmds.ls(node,long=True)[0])
    return result


def _utility(kind,name): return commands().createNode(kind,name=name)


def _wire(source,target):
    cmds=commands()
    if isinstance(source,str): cmds.connectAttr(source,target)
    else: cmds.setAttr(target,source)


def _multiply(a,b,name):
    node=_utility('multDoubleLinear',name); _wire(a,node+'.input1'); _wire(b,node+'.input2'); return node+'.output'


def _divide(a,b,name):
    node=_utility('multiplyDivide',name); commands().setAttr(node+'.operation',2)
    _wire(a,node+'.input1X'); _wire(b,node+'.input2X'); return node+'.outputX'


def _distance(a,b,name):
    node=_utility('distanceBetween',name); _wire(a+'.worldMatrix[0]',node+'.inMatrix1'); _wire(b+'.worldMatrix[0]',node+'.inMatrix2'); return node+'.distance'


def _range(plug,name):
    cmds=commands(); node=_utility('setRange',name); cmds.setAttr(node+'.oldMaxX',10); cmds.setAttr(node+'.maxX',1); _wire(plug,node+'.valueX'); return node+'.outValueX'


def _blend(a,b,weight,name):
    node=_utility('blendTwoAttr',name); _wire(a,node+'.input[0]'); _wire(b,node+'.input[1]'); _wire(weight,node+'.attributesBlender'); return node+'.output'


def _add(node,name,default,minimum=None,maximum=None):
    kwargs={'longName':name,'attributeType':'double','defaultValue':default,'keyable':True}
    if minimum is not None: kwargs['minValue']=minimum
    if maximum is not None: kwargs['maxValue']=maximum
    commands().addAttr(node,**kwargs); return node+'.'+name


def _constraint_mix(first,second,target,weight,name):
    cmds=commands(); constraint=cmds.parentConstraint(first,second,target,maintainOffset=False,name=name)[0]
    cmds.setAttr(constraint+'.interpType',2)
    aliases=cmds.parentConstraint(constraint,query=True,weightAliasList=True)
    reverse=_utility('reverse',name+'Reverse'); _wire(weight,reverse+'.inputX')
    _wire(reverse+'.outputX',constraint+'.'+aliases[0]); _wire(weight,constraint+'.'+aliases[1]); return constraint


def _drive_joint_rotation(world_matrix,joint,name):
    """Remove jointOrient and segment compensation before local rotation extraction."""
    cmds=commands()
    for attr in ['rotate']+['rotate'+axis for axis in 'XYZ']:
        plug=joint+'.'+attr; source=cmds.connectionInfo(plug,sourceFromDestination=True)
        if source: cmds.disconnectAttr(source,plug)
    compensation=_utility('composeMatrix',name+'Compensation')
    condition=_utility('condition',name+'ScaleCompensate'); cmds.setAttr(condition+'.secondTerm',1)
    _wire(joint+'.segmentScaleCompensate',condition+'.firstTerm'); _wire(joint+'.inverseScale',condition+'.colorIfTrue')
    cmds.setAttr(condition+'.colorIfFalse',1,1,1,type='double3'); _wire(condition+'.outColor',compensation+'.inputScale')
    orient=_utility('composeMatrix',name+'OrientInverse'); cmds.setAttr(orient+'.inputRotateOrder',5)
    for axis in 'XYZ': _wire(_multiply(joint+'.jointOrient'+axis,-1,name+'Orient'+axis),orient+'.inputRotate'+axis)
    mult=_utility('multMatrix',name+'LocalMatrix')
    for i,plug in enumerate([world_matrix,joint+'.parentInverseMatrix[0]',compensation+'.outputMatrix',orient+'.outputMatrix']): _wire(plug,mult+f'.matrixIn[{i}]')
    decompose=_utility('decomposeMatrix',name+'Rotation'); _wire(mult+'.matrixSum',decompose+'.inputMatrix'); _wire(joint+'.rotateOrder',decompose+'.inputRotateOrder')
    _wire(decompose+'.outputRotate',joint+'.rotate')


def create_ikfk_rig(segments=2,radius=1.0,create_fk=True,hand_mode=False,spring=False,master='',nodes=None,_stretch_segments=None):
    cmds=commands(); positive(radius,'控制器大小')
    if isinstance(segments,bool) or not isinstance(segments,int) or not 1<=segments<=10: raise ValueError('IK 段数应为 1 到 10。')
    if _stretch_segments is not None and (not _stretch_segments or any(isinstance(i,bool) or not isinstance(i,int) or not 0<=i<segments for i in _stretch_segments)):
        raise ValueError('请指定范围内至少一个可拉伸骨骼段。')
    roots=_transforms(nodes); chains=[]
    for root in roots:
        if cmds.nodeType(root)!='joint': raise ValueError('请选择起始关节。')
        chain=chain_nodes(root,segments)
        if any(other!=root and (other.startswith(root+'|') or root.startswith(other+'|')) for other in roots): raise ValueError('所选骨骼链重叠。')
        if cmds.attributeQuery('ubikIKFK',node=root,exists=True): raise ValueError('骨骼已经关联 IK/FK 系统。')
        if any(abs(v)>1e-6 for v in cmds.getAttr(root+'.rotate')[0]): raise ValueError('起始关节旋转应为零。请先把绑定朝向放入 jointOrient。')
        for i,joint in enumerate(chain):
            _transforms([joint]); _check(joint,[a+x for a in ('translate','rotate','scale') for x in 'XYZ']+['offsetParentMatrix'])
            if i and (abs(cmds.getAttr(joint+'.translateY'))+abs(cmds.getAttr(joint+'.translateZ'))>1e-5 or abs(cmds.getAttr(joint+'.translateX'))<1e-6):
                raise ValueError('拉伸系统需要骨骼段沿局部 X 轴排列。')
            if any(abs(v-1)>1e-6 for v in cmds.getAttr(joint+'.scale')[0]): raise ValueError('绑定关节的初始缩放应为 1。')
        chains.append(chain)
    master=_transforms([master])[0] if master else ''
    if master:
        positive(cmds.getAttr(master+'.scaleY'),'总控制器 Y 缩放')
        if any(master==j or master.startswith(j+'|') for chain in chains for j in chain): raise ValueError('总控制器应位于绑定骨骼链之外。')
    result=IKFKResult()
    with atomic_undo_group('创建 IK/FK 绑定系统'):
        for solver_type in ('ikSCsolver','ikSplineSolver','hikSolver','ikRPsolver'):
            if not cmds.ls(type=solver_type): cmds.createNode(solver_type,name=':'+solver_type)
        if spring and segments>2 and not cmds.pluginInfo('ikSpringSolver',query=True,loaded=True): cmds.loadPlugin('ikSpringSolver',quiet=True)
        for chain in chains:
            root=chain[0]; prefix=_leaf(root); points=[_position(j) for j in chain]
            parent=cmds.listRelatives(root,parent=True,fullPath=True) or []
            group=cmds.createNode('transform',name=prefix+'_IKFK_System',**({'parent':parent[0]} if parent else {})); group=cmds.ls(group,long=True)[0]
            ik=_duplicate_chain(chain,'_IKJoint',group) if create_fk else chain[:]
            fk=_duplicate_chain(chain,'_FKJoint',group) if create_fk else []
            fk_controls=[]; fk_groups=[]
            if create_fk:
                fk_result=create_fk_controls(radius=radius*.5,hierarchy=True,include_ends=True,master_rotation=True,nodes=[fk[0]])
                fk_controls=[fk_result.controls[j] for j in fk]
                first_group=cmds.listRelatives(cmds.listRelatives(fk_controls[0],parent=True,fullPath=True)[0],parent=True,fullPath=True)[0]
                fk_ids=[cmds.ls(c,uuid=True)[0] for c in fk_controls]
                cmds.parent(first_group,group,absolute=True)
                fk_controls=[_current(uid) for uid in fk_ids]
                fk_groups=[cmds.listRelatives(c,parent=True,fullPath=True)[0] for c in fk_controls]
                for i,(joint,control) in enumerate(zip(fk,fk_controls)):
                    if i<segments:
                        length_attr=_add(control,'length',1,.001,100); _wire(length_attr,joint+'.scaleX')
                        next_inner=cmds.listRelatives(fk_controls[i+1],parent=True,fullPath=True)[0]
                        next_outer=cmds.listRelatives(next_inner,parent=True,fullPath=True)[0]
                        for axis in 'XYZ':
                            original=cmds.getAttr(next_outer+'.translate'+axis)
                            _wire(_multiply(length_attr,original,prefix+f'_FKLength{i}{axis}'),next_outer+'.translate'+axis)
                for i,(joint,control) in enumerate(zip(fk,fk_controls)):
                    _drive_joint_rotation(control+'.worldMatrix[0]',joint,prefix+f'_FKRotation{i}')
            solver=cmds.createNode('ikSpringSolver' if spring and segments>2 else 'ikRPsolver',name=prefix+'_Solver')
            cmds.ikSolver(solver,edit=True,epsilon=1e-9,maxIterations=1000)
            handle,effector=cmds.ikHandle(name=prefix+'_IKHandle',startJoint=ik[0],endEffector=ik[-1],solver=solver)
            ik_control,ik_group=_cube(ik[-1],radius,'_IKControl',hand_mode)
            ik_uid=cmds.ls(ik_control,uuid=True)[0]; ik_group=cmds.parent(ik_group,group,absolute=True)[0]; ik_control=_current(ik_uid)
            cmds.parentConstraint(ik_control,handle,maintainOffset=True); cmds.orientConstraint(ik_control,ik[-1],maintainOffset=True)
            handle=cmds.parent(handle,group,absolute=True)[0]; cmds.setAttr(handle+'.visibility',False)
            cmds.setAttr(effector+'.visibility',False)
            pole,pole_group=_cube(ik[min(2,segments-1)],radius*.5,'_PoleControl')
            pole_uid=cmds.ls(pole,uuid=True)[0]
            frame=cmds.createNode('transform',name=prefix+'_PoleFrame',parent=group)
            pole_group=cmds.parent(pole_group,frame,absolute=True)[0]; pole=_current(pole_uid)
            matrix=cmds.xform(root,query=True,worldSpace=True,matrix=True)
            cmds.xform(pole_group,worldSpace=True,translation=pole_position(points,fallback=matrix[4:7]))
            cmds.poleVectorConstraint(pole,handle)
            fixed=cmds.createNode('transform',name=prefix+'_PoleFixed',parent=group)
            follow=cmds.createNode('transform',name=prefix+'_PoleFollow',parent=group)
            cmds.xform(fixed,worldSpace=True,matrix=cmds.xform(frame,query=True,worldSpace=True,matrix=True))
            cmds.xform(follow,worldSpace=True,matrix=cmds.xform(root,query=True,worldSpace=True,matrix=True))
            cmds.aimConstraint(ik_control,follow,maintainOffset=True,aimVector=(1,0,0),upVector=(0,1,0),worldUpType='objectrotation',worldUpObject=group,worldUpVector=(0,1,0))
            weight=_range(_add(pole,'follow',0,0,10),prefix+'_PoleFollowRange')
            constraint=cmds.parentConstraint(fixed,follow,frame,maintainOffset=True)[0]; aliases=cmds.parentConstraint(constraint,q=True,weightAliasList=True)
            reverse=_utility('reverse',prefix+'_FollowReverse'); _wire(weight,reverse+'.inputX'); _wire(reverse+'.outputX',constraint+'.'+aliases[0]); _wire(weight,constraint+'.'+aliases[1])
            _wire(_add(pole,'twsit',0),handle+'.twist')
            total=sum(math.dist(a,b) for a,b in zip(points,points[1:])); lengths=[]; length_plugs=[]
            origin=cmds.createNode('transform',name=prefix+'_LengthOrigin',parent=group)
            cmds.xform(origin,worldSpace=True,translation=points[0])
            for i in range(segments):
                length=math.dist(points[i],points[i+1]); lengths.append(length)
                length_plugs.append(_multiply(_add(ik_control,f'length{i}',1,.001,100),length,prefix+f'_RestLength{i}'))
            sum_node=_utility('plusMinusAverage',prefix+'_TotalLength')
            for i,plug in enumerate(length_plugs): _wire(plug,sum_node+f'.input1D[{i}]')
            scale=_multiply(master+'.scaleY',1/cmds.getAttr(master+'.scaleY'),prefix+'_GlobalScale') if master else 1
            rest=_multiply(sum_node+'.output1D',scale,prefix+'_ScaledLength')
            distance=_distance(origin,ik_control,prefix+'_LengthDistance')
            if _stretch_segments is not None:
                fixed=_utility('plusMinusAverage',prefix+'_FixedLength')
                flexible=_utility('plusMinusAverage',prefix+'_FlexibleLength')
                for i,plug in enumerate(length_plugs):
                    node=flexible if i in _stretch_segments else fixed
                    _wire(plug,node+f'.input1D[{i}]')
                difference=_utility('plusMinusAverage',prefix+'_FlexibleDistance'); cmds.setAttr(difference+'.operation',2)
                _wire(distance,difference+'.input1D[0]')
                _wire(_multiply(fixed+'.output1D',scale,prefix+'_ScaledFixedLength'),difference+'.input1D[1]')
                rest=_multiply(flexible+'.output1D',scale,prefix+'_ScaledFlexibleLength')
                distance=difference+'.output1D'
            ratio=_divide(distance,rest,prefix+'_StretchRatio')
            lower=_utility('condition',prefix+'_MinimumStretch'); cmds.setAttr(lower+'.operation',2)
            _wire(ratio,lower+'.firstTerm'); _wire(ratio,lower+'.colorIfTrueR')
            limit=_add(ik_control,'shortLimit',1,.1,5); _wire(limit,lower+'.secondTerm'); _wire(limit,lower+'.colorIfFalseR')
            upper=_utility('condition',prefix+'_MaximumStretch'); cmds.setAttr(upper+'.operation',4)
            _wire(lower+'.outColorR',upper+'.firstTerm'); _wire(lower+'.outColorR',upper+'.colorIfTrueR')
            maximum=_add(ik_control,'strech',1.2 if _stretch_segments is None else 10,1,10 if _stretch_segments is None else 20); _wire(maximum,upper+'.secondTerm'); _wire(maximum,upper+'.colorIfFalseR')
            pin=_range(_add(ik_control,'lockElobow',0,0,10),prefix+'_ElbowPinRange') if segments==2 and _stretch_segments is None else None
            for i in range(segments):
                normal=ik_control+f'.length{i}' if _stretch_segments is not None and i not in _stretch_segments else _multiply(ik_control+f'.length{i}',upper+'.outColorR',prefix+f'_BoneStretch{i}')
                if pin:
                    distance=_distance(origin if i==0 else ik_control,pole,prefix+f'_PinDistance{i}')
                    pinned=_divide(distance,_multiply(lengths[i],scale,prefix+f'_PinRest{i}'),prefix+f'_PinRatio{i}')
                    normal=_blend(normal,pinned,pin,prefix+f'_PinBlend{i}')
                _wire(normal,ik[i]+'.scaleX')
            switch=''
            if create_fk:
                switch=cmds.circle(name=prefix+'_IKFK',normal=(1,0,0),radius=radius*.5,constructionHistory=False)[0]
                switch_uid=cmds.ls(switch,uuid=True)[0]; switch_group=cmds.group(switch,name=prefix+'_SwitchGroup')
                cmds.delete(cmds.parentConstraint(chain[-1],switch_group)); switch_group=cmds.parent(switch_group,group,absolute=True)[0]; switch=_current(switch_uid)
                shape=cmds.listRelatives(switch,shapes=True,fullPath=True)[0]; cmds.move(0,radius*1.5,0,shape+'.cv[*]',relative=True,objectSpace=True)
                cmds.parentConstraint(chain[-1],switch_group,maintainOffset=True)
                blend=_range(_add(switch,'ikfk',10,0,10),prefix+'_SwitchRange')
                for i,(bound,fk_joint,ik_joint) in enumerate(zip(chain,fk,ik)):
                    _constraint_mix(fk_joint,ik_joint,bound,blend,prefix+f'_BindConstraint{i}')
                    world_blend=_utility('blendMatrix',prefix+f'_BindWorldBlend{i}')
                    _wire(fk_joint+'.worldMatrix[0]',world_blend+'.inputMatrix'); _wire(ik_joint+'.worldMatrix[0]',world_blend+'.target[0].targetMatrix')
                    _wire(blend,world_blend+'.target[0].weight')
                    _drive_joint_rotation(world_blend+'.outputMatrix',bound,prefix+f'_BindRotation{i}')
                    if i<segments: _wire(_blend(fk_joint+'.scaleX',ik_joint+'.scaleX',blend,prefix+f'_ScaleBlend{i}'),bound+'.scaleX')
                for name,first,second,targets in [('IK',0,2,[ik_group,frame]),('FK',10,4,[cmds.listRelatives(fk_controls[0],parent=True,fullPath=True)[0]])]:
                    visible=_utility('condition',prefix+'_'+name+'Visible'); cmds.setAttr(visible+'.operation',second); cmds.setAttr(visible+'.secondTerm',first)
                    cmds.setAttr(visible+'.colorIfTrueR',1); cmds.setAttr(visible+'.colorIfFalseR',0); _wire(switch+'.ikfk',visible+'.firstTerm')
                    for target in targets: _wire(visible+'.outColorR',target+'.visibility')
                for joint in [ik[0],fk[0]]: cmds.setAttr(joint+'.visibility',False)
            for control in [ik_control,pole]:
                for axis in 'XYZ': cmds.setAttr(control+'.scale'+axis,lock=True,keyable=False)
            for axis in 'XYZ': cmds.setAttr(pole+'.rotate'+axis,lock=True,keyable=False)
            meta=cmds.createNode('network',name=prefix+'_IKFKData')
            cmds.addAttr(meta,longName='ubikRigType',dataType='string'); cmds.setAttr(meta+'.ubikRigType','ikfk-v1',type='string')
            cmds.addAttr(meta,longName='settings',dataType='string'); cmds.setAttr(meta+'.settings',json.dumps(dict(segments=segments,spring=bool(spring and segments>2),hand_mode=hand_mode,create_fk=create_fk,rest_lengths=lengths,stretch_segments=_stretch_segments)),type='string')
            for role,nodes_for_role in [('bind',chain),('ik',ik),('fk',fk),('fkControls',fk_controls),('ikControl',[ik_control]),('pole',[pole]),('switch',[switch] if switch else []),('handle',[handle]),('group',[group])]: _message(meta,role,nodes_for_role)
            for node in chain+[ik_control,pole]+fk_controls+([switch] if switch else []):
                cmds.addAttr(node,longName='ubikIKFK',attributeType='message'); _wire(meta+'.message',node+'.ubikIKFK')
            result.metadata.append(meta); result.bind_joints.append(chain); result.ik_joints.append(ik); result.fk_joints.append(fk)
            result.fk_controls.append(fk_controls); result.ik_controls.append(ik_control); result.pole_controls.append(pole); result.switch_controls.append(switch); result.handles.append(cmds.ls(handle,long=True)[0]); result.groups.append(group)
        result.changed=result.ik_controls[:]
    return result
