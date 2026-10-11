"""Native spline IK, clustered guide controls, stretch and axial twist."""
from dataclasses import dataclass,field
import json
import math

from ..host.scene import OperationResult,atomic_undo_group,commands
from .joints import positive
from .rig_helpers import _check,_transforms,_leaf,_current,_cube
from .fk import create_fk_controls
from .ikfk import (_position,_duplicate_chain,_utility,_wire,_multiply,_divide,
                   _add,_range,_blend,_constraint_mix,_drive_joint_rotation,_message)


@dataclass
class SplineResult(OperationResult):
    controls: list[list[str]]=field(default_factory=list)
    bind_joints: list[list[str]]=field(default_factory=list)
    ik_joints: list[list[str]]=field(default_factory=list)
    fk_controls: list[list[str]]=field(default_factory=list)
    switches: list[str]=field(default_factory=list)
    curves: list[str]=field(default_factory=list)
    handles: list[str]=field(default_factory=list)
    metadata: list[str]=field(default_factory=list)
    clusters: list[list[str]]=field(default_factory=list)


def _plans(nodes,master):
    cmds=commands();roots=_transforms(nodes);plans=[]
    for root in roots:
        if cmds.nodeType(root)!='joint': raise ValueError('请选择骨骼链的起始关节。')
        if any(other!=root and (other.startswith(root+'|') or root.startswith(other+'|')) for other in roots):
            raise ValueError('所选骨骼链存在重叠。')
        chain=[root]
        while True:
            children=cmds.listRelatives(chain[-1],children=True,type='joint',fullPath=True) or []
            if len(children)>1: raise ValueError('样条 IK 需要单链骨骼。请分别选择分支起点。')
            if not children: break
            chain.append(children[0])
        if len(chain)<2: raise ValueError('样条 IK 需要至少两个关节。')
        for i,joint in enumerate(chain):
            _transforms([joint]);_check(joint,[a+x for a in ('translate','rotate','scale') for x in 'XYZ']+['offsetParentMatrix'])
            if cmds.attributeQuery('ubikSplineIK',node=joint,exists=True) or cmds.attributeQuery('ubikIKFK',node=joint,exists=True):
                raise ValueError('骨骼已经关联绑定系统。')
            if any(abs(v-1)>1e-6 for v in cmds.getAttr(joint+'.scale')[0]): raise ValueError('初始骨骼缩放应为 1。')
            if i and (abs(cmds.getAttr(joint+'.translateY'))+abs(cmds.getAttr(joint+'.translateZ'))>1e-5 or abs(cmds.getAttr(joint+'.translateX'))<1e-6):
                raise ValueError('样条拉伸需要骨骼段沿局部 X 轴排列。')
        points=[_position(j) for j in chain]
        if any(math.dist(a,b)<1e-7 for a,b in zip(points,points[1:])): raise ValueError('相邻骨骼的位置过近。')
        if master and any(master==j or master.startswith(j+'|') for j in chain): raise ValueError('总控制器应位于绑定链之外。')
        plans.append((chain,points))
    return plans


def create_spline_ik(control_count=6,radius=1.0,create_fk=True,master='',nodes=None):
    return _build(control_count,radius,create_fk,master,nodes,hierarchical=False)


def create_simple_spline_ik(control_count=3,radius=1.0,master='',nodes=None):
    if isinstance(control_count,bool) or not isinstance(control_count,int) or not 2<=control_count<=5:
        raise ValueError('简单样条的控制器数量应为 2 到 5。')
    return _build(control_count,radius,False,master,nodes,hierarchical=True)


def _build(control_count,radius,create_fk,master,nodes,hierarchical):
    cmds=commands();positive(radius,'控制器大小')
    if isinstance(control_count,bool) or not isinstance(control_count,int) or not 2<=control_count<=50:
        raise ValueError('样条控制器数量应为 2 到 50。')
    master=_transforms([master])[0] if master else ''
    if master: positive(cmds.getAttr(master+'.scaleY'),'总控制器 Y 缩放')
    plans=_plans(nodes,master);result=SplineResult()
    with atomic_undo_group('创建简单样条 IK' if hierarchical else '创建样条 IK/FK'):
        # Maya may otherwise allocate default solver nodes outside the Undo chunk.
        for solver_type in ('ikSCsolver','ikSplineSolver','hikSolver','ikRPsolver'):
            if not cmds.ls(type=solver_type): cmds.createNode(solver_type,name=':'+solver_type)
        for chain,points in plans:
            root=chain[0];prefix=_leaf(root);parent=cmds.listRelatives(root,parent=True,fullPath=True) or []
            group=cmds.createNode('transform',name=prefix+'_SplineSystem',**({'parent':parent[0]} if parent else {}));group=cmds.ls(group,long=True)[0]
            ik=_duplicate_chain(chain,'_SplineIKJoint',group) if create_fk else chain[:]
            fk=_duplicate_chain(chain,'_SplineFKJoint',group) if create_fk else []
            fk_controls=[]
            if create_fk:
                fk_result=create_fk_controls(radius=radius,hierarchy=True,include_ends=True,master_rotation=True,nodes=[fk[0]])
                fk_controls=[fk_result.controls[j] for j in fk];ids=[cmds.ls(c,uuid=True)[0] for c in fk_controls]
                inner=cmds.listRelatives(fk_controls[0],parent=True,fullPath=True)[0]
                outer=cmds.listRelatives(inner,parent=True,fullPath=True)[0];cmds.parent(outer,group,absolute=True)
                fk_controls=[_current(uid) for uid in ids]
                for i,(joint,control) in enumerate(zip(fk,fk_controls)):
                    _drive_joint_rotation(control+'.worldMatrix[0]',joint,prefix+f'_SplineFKRotation{i}')
            handle,effector,curve=cmds.ikHandle(name=prefix+'_SplineHandle',startJoint=ik[0],endEffector=ik[-1],solver='ikSplineSolver',
                createCurve=True,parentCurve=False,rootOnCurve=True,simplifyCurve=hierarchical,numSpans=control_count-1)
            curve=cmds.rename(curve,prefix+'_SplineCurve')
            if not hierarchical:
                cmds.rebuildCurve(curve,constructionHistory=False,replaceOriginal=True,rebuildType=0,endKnots=1,keepRange=0,
                    keepControlPoints=False,keepEndPoints=True,keepTangents=False,spans=control_count-1,degree=3,tolerance=.01)
            cmds.setAttr(curve+'.inheritsTransform',False);curve=cmds.parent(curve,group,relative=True)[0];curve=cmds.ls(curve,long=True)[0]
            shape=cmds.listRelatives(curve,shapes=True,fullPath=True)[0]
            cvs=cmds.ls(curve+'.cv[*]',flatten=True);n=len(cvs)
            if n!=control_count+2: raise RuntimeError('Maya 生成的样条点数与控制器数量不一致。')
            anchors=[points[0]]+[cmds.pointPosition(cvs[i],world=True) for i in range(2,n-2)]+[points[-1]]
            guides=[]
            cmds.select(clear=True)
            for i,point in enumerate(anchors): guides.append(cmds.joint(name=prefix+f'_SplineGuide{i}',position=point))
            cmds.joint(guides[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
            guide_ids=[cmds.ls(j,uuid=True)[0] for j in guides];control_ids=[];clusters=[]
            for i,uid in enumerate(guide_ids):
                control,outer=_cube(_current(uid),radius,'_SplineControl',aligned=True)
                target=_current(control_ids[-1]) if hierarchical and control_ids else group
                control_uid=cmds.ls(control,uuid=True)[0];cmds.parent(outer,target,absolute=True);control=_current(control_uid)
                members=cvs[:2] if i==0 else cvs[-2:] if i==control_count-1 else [cvs[i+1]]
                cluster,cluster_handle=cmds.cluster(members,name=prefix+f'_SplineCluster{i}',relative=False)
                cluster_handle=cmds.parent(cluster_handle,control,absolute=True)[0];cmds.setAttr(cluster_handle+'.visibility',False)
                clusters.append(cluster);control_ids.append(control_uid)
                for axis in 'XYZ': cmds.setAttr(control+'.scale'+axis,lock=True,keyable=False)
                if not hierarchical and i not in (0,control_count-1):
                    for axis in 'XYZ': cmds.setAttr(control+'.rotate'+axis,lock=True,keyable=False)
                if not hierarchical and i==0:
                    for axis in 'YZ': cmds.setAttr(control+'.rotate'+axis,lock=True,keyable=False)
            cmds.delete(_current(guide_ids[0]));controls=[_current(uid) for uid in control_ids]
            info=_utility('curveInfo',prefix+'_SplineLength');_wire(shape+'.worldSpace[0]',info+'.inputCurve')
            rest=cmds.getAttr(info+'.arcLength');positive(rest,'初始样条长度')
            scale=_multiply(master+'.scaleY',1/cmds.getAttr(master+'.scaleY'),prefix+'_SplineGlobalScale') if master else 1
            ratio=_divide(info+'.arcLength',_multiply(rest,scale,prefix+'_SplineRestLength'),prefix+'_SplineLengthRatio')
            end=controls[-1];maximum=_add(end,'strech',1.2,1,10);minimum=_add(end,'shortlength',1,.01,10)
            _add(curve,'strech',1.2,1,10);_add(curve,'shortlength',1,.01,10)
            _wire(maximum,curve+'.strech');_wire(minimum,curve+'.shortlength')
            clamp=_utility('clamp',prefix+'_SplineLengthClamp');_wire(ratio,clamp+'.inputR');_wire(minimum,clamp+'.minR');_wire(maximum,clamp+'.maxR')
            for joint in ik: _wire(clamp+'.outputR',joint+'.scaleX')
            twist=end+'.rotateX'
            if hierarchical:
                total=_utility('plusMinusAverage',prefix+'_SplineTwistSum')
                for i,control in enumerate(controls[1:]): _wire(control+'.rotateX',total+f'.input1D[{i}]')
                twist=total+'.output1D'
            multiplier=_add(end,'twistMulti',1,.1,5)
            _wire(_multiply(twist,multiplier,prefix+'_SplineTwist'),handle+'.twist');_wire(controls[0]+'.rotateX',handle+'.roll')
            handle=cmds.parent(handle,group,absolute=True)[0];handle=cmds.ls(handle,long=True)[0]
            cmds.setAttr(handle+'.visibility',False);cmds.setAttr(effector+'.visibility',False);cmds.setAttr(curve+'.visibility',False)
            switch=''
            if create_fk:
                switch=cmds.circle(name=prefix+'_SplineIKFK',normal=(1,0,0),radius=radius*.5,constructionHistory=False)[0]
                switch_uid=cmds.ls(switch,uuid=True)[0];switch_group=cmds.group(switch,name=prefix+'_SplineSwitchGroup')
                cmds.delete(cmds.parentConstraint(chain[-1],switch_group));cmds.parent(switch_group,group,absolute=True);switch=_current(switch_uid)
                cmds.parentConstraint(chain[-1],cmds.listRelatives(switch,parent=True,fullPath=True)[0],maintainOffset=True)
                blend=_range(_add(switch,'ikfk',10,0,10),prefix+'_SplineSwitchRange')
                for i,(joint,a,b) in enumerate(zip(chain,fk,ik)):
                    _constraint_mix(a,b,joint,blend,prefix+f'_SplineBindConstraint{i}')
                    matrix=_utility('blendMatrix',prefix+f'_SplineBindWorld{i}');_wire(a+'.worldMatrix[0]',matrix+'.inputMatrix')
                    _wire(b+'.worldMatrix[0]',matrix+'.target[0].targetMatrix');_wire(blend,matrix+'.target[0].weight')
                    _drive_joint_rotation(matrix+'.outputMatrix',joint,prefix+f'_SplineBindRotation{i}')
                    _wire(_blend(a+'.scaleX',b+'.scaleX',blend,prefix+f'_SplineBindScale{i}'),joint+'.scaleX')
                visible=_utility('condition',prefix+'_SplineFKVisible');cmds.setAttr(visible+'.operation',4);cmds.setAttr(visible+'.secondTerm',10)
                cmds.setAttr(visible+'.colorIfTrueR',1);cmds.setAttr(visible+'.colorIfFalseR',0);_wire(switch+'.ikfk',visible+'.firstTerm')
                inner=cmds.listRelatives(fk_controls[0],parent=True,fullPath=True)[0];_wire(visible+'.outColorR',inner+'.visibility')
                visible=_utility('condition',prefix+'_SplineIKVisible');cmds.setAttr(visible+'.operation',2);cmds.setAttr(visible+'.secondTerm',0)
                cmds.setAttr(visible+'.colorIfTrueR',1);cmds.setAttr(visible+'.colorIfFalseR',0);_wire(switch+'.ikfk',visible+'.firstTerm')
                for control in controls:
                    shape_control=cmds.listRelatives(control,shapes=True,fullPath=True)[0];_wire(visible+'.outColorR',shape_control+'.visibility')
                cmds.setAttr(ik[0]+'.visibility',False);cmds.setAttr(fk[0]+'.visibility',False)
                for axis in 'XYZ':
                    for attr in ('translate','rotate','scale'): cmds.setAttr(switch+'.'+attr+axis,lock=True,keyable=False)
            meta=_utility('network',prefix+'_SplineData');cmds.addAttr(meta,longName='ubikRigType',dataType='string');cmds.setAttr(meta+'.ubikRigType','spline-ik-v1',type='string')
            cmds.addAttr(meta,longName='settings',dataType='string');cmds.setAttr(meta+'.settings',json.dumps(dict(control_count=control_count,hierarchical=hierarchical,create_fk=create_fk,rest_length=rest)),type='string')
            for role,items in [('bind',chain),('ik',ik),('fk',fk),('fkControls',fk_controls),('controls',controls),('curve',[curve]),('handle',[handle]),('switch',[switch] if switch else []),('group',[group])]: _message(meta,role,items)
            for node in chain+controls+fk_controls+([switch] if switch else []):
                cmds.addAttr(node,longName='ubikSplineIK',attributeType='message');_wire(meta+'.message',node+'.ubikSplineIK')
            result.bind_joints.append(chain);result.ik_joints.append(ik);result.controls.append(controls);result.fk_controls.append(fk_controls)
            result.curves.append(curve);result.handles.append(handle);result.switches.append(switch);result.metadata.append(meta);result.clusters.append(clusters)
        result.changed=[node for controls in result.controls for node in controls]+[node for node in result.switches if node]
    return result
