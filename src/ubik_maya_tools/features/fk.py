"""Build independent or hierarchical FK controls with distributed rotation."""
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason
from .joints import joint_nodes, positive, root_nodes


@dataclass
class FKResult(OperationResult):
    controls: dict[str, str] = field(default_factory=dict)
    offsets: dict[str, str] = field(default_factory=dict)
    constraints: list[str] = field(default_factory=list)
    masters: list[str] = field(default_factory=list)


def create_fk_controls(radius=1.0, hierarchy=False, include_ends=False, master_rotation=True, nodes=None):
    """Preserve joint transforms while adding controls and parent constraints."""
    cmds=commands()
    positive(radius,'控制器半径')
    joints=joint_nodes(nodes,descendants=hierarchy)
    if hierarchy and not include_ends:
        joints=[j for j in joints if cmds.listRelatives(j,children=True,type='joint')]
    if not joints:
        raise ValueError('所选范围没有需要控制的关节。请启用末端关节，或选择骨骼链。')
    for joint in joints:
        if node_edit_reason(joint) or len(cmds.ls(cmds.ls(joint,uuid=True)[0],long=True))!=1:
            raise ValueError(f'关节来自引用、已锁定或具有多个实例路径：{joint}')
        for attr in ('translateX','translateY','translateZ','rotateX','rotateY','rotateZ','offsetParentMatrix'):
            plug=joint+'.'+attr
            if cmds.getAttr(plug,lock=True) or cmds.listConnections(plug,source=True,destination=False):
                raise ValueError(f'关节已有驱动或锁定属性：{plug}')
        parent=cmds.listRelatives(joint,parent=True,fullPath=True) or []
        if parent and cmds.nodeType(parent[0])!='joint' and cmds.listConnections(parent[0]+'.worldMatrix',source=True,destination=False):
            raise ValueError('关节父节点存在无法检查的变换输入。')
    result=FKResult()
    control_ids={}; offset_ids={}; outer_ids={}
    with atomic_undo_group('创建 FK 控制器'):
        for joint in joints:
            leaf=joint.rsplit('|',1)[-1]
            control=cmds.circle(name=':'+leaf+'Con',constructionHistory=False,normal=(1,0,0),radius=radius)[0]
            inner=cmds.group(control,name=':'+leaf+'ConGrp')
            outer=cmds.group(inner,name=':'+leaf+'ConGrpA')
            # Maya evaluates jointOrient, rotateAxis and parent transforms here.
            cmds.delete(cmds.parentConstraint(joint,outer,maintainOffset=False))
            control_ids[joint]=cmds.ls(control,uuid=True)[0]
            offset_ids[joint]=cmds.ls(inner,uuid=True)[0]
            outer_ids[joint]=cmds.ls(outer,uuid=True)[0]
            for axis in ('X','Y','Z'):
                for attr in ('translate','scale'):
                    cmds.setAttr(control+'.'+attr+axis,lock=True,keyable=False,channelBox=False)
            if hierarchy:
                cmds.setAttr(control+'.visibility',lock=True,keyable=False,channelBox=False)
            side=leaf.rsplit(':',1)[-1].split('_')
            side=side[1].lower() if len(side)>1 else ''
            shape=cmds.listRelatives(control,shapes=True,fullPath=True)[0]
            cmds.setAttr(shape+'.overrideEnabled',1)
            cmds.setAttr(shape+'.overrideColor',22 if side=='l' else 13 if side=='r' else 6)
        if hierarchy:
            for joint in joints:
                parents=[p for p in joints if joint.startswith(p+'|')]
                if parents:
                    nearest=max(parents,key=lambda p:p.count('|'))
                    outer=cmds.ls(outer_ids[joint],long=True)[0]
                    control=cmds.ls(control_ids[nearest],long=True)[0]
                    cmds.parent(outer,control,absolute=True)
        for joint in joints:
            control=cmds.ls(control_ids[joint],long=True)[0]
            constraint=cmds.parentConstraint(control,joint,maintainOffset=True,name=':'+joint.rsplit('|',1)[-1]+'_FKConstraint')[0]
            result.constraints.append(constraint)
        if hierarchy and master_rotation:
            for root in root_nodes(joints):
                members=[j for j in joints if j==root or j.startswith(root+'|')]
                master_joint=members[-1]
                master=cmds.ls(control_ids[master_joint],long=True)[0]
                for axis in ('x','y','z'):
                    cmds.addAttr(master,longName='rot'+axis,attributeType='double',keyable=True)
                    for joint in members:
                        group=cmds.ls(offset_ids[joint],long=True)[0]
                        cmds.connectAttr(master+'.rot'+axis,group+'.rotate'+axis.upper())
                cmds.addAttr(master,longName='showCon',attributeType='bool',defaultValue=1,keyable=True)
                for joint in members:
                    if joint!=master_joint:
                        shape=cmds.listRelatives(cmds.ls(control_ids[joint],long=True)[0],shapes=True,fullPath=True)[0]
                        cmds.connectAttr(master+'.showCon',shape+'.visibility')
                result.masters.append(master)
        result.controls={j:cmds.ls(uid,long=True)[0] for j,uid in control_ids.items()}
        result.offsets={j:cmds.ls(uid,long=True)[0] for j,uid in offset_ids.items()}
        result.changed=list(result.controls.values())
    return result
