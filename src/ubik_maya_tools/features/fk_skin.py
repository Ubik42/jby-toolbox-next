"""FK controls with clustered guide curves and tangent-driven skin joints."""
import math
from dataclasses import dataclass,field

from ..host.scene import atomic_undo_group,commands,node_edit_reason
from .fk import FKResult,create_fk_controls
from .joints import joint_nodes,root_nodes,positive


@dataclass
class FKSkinResult(FKResult):
    skin_joints: dict[str,str]=field(default_factory=dict)
    curves: list[str]=field(default_factory=list)
    clusters: list[str]=field(default_factory=list)
    tangent_constraints: list[str]=field(default_factory=list)


def _chains(nodes):
    cmds=commands(); chains=[]
    for root in root_nodes(joint_nodes(nodes)):
        chain=[root]
        while True:
            children=cmds.listRelatives(chain[-1],children=True,type='joint',fullPath=True) or []
            if len(children)>1: raise ValueError('该绑定需要单链骨骼。请分别选择分支链的起点。')
            if not children: break
            chain.append(children[0])
        if len(chain)<2: raise ValueError('每条骨骼链应包含至少两个关节。')
        points=[cmds.xform(j,query=True,worldSpace=True,translation=True) for j in chain]
        if any(math.dist(a,b)<1e-8 for a,b in zip(points,points[1:])):
            raise ValueError('相邻关节位置重合，工具无法建立有效切线。')
        for joint in chain:
            if node_edit_reason(joint): raise ValueError('关节来自引用或已锁定。')
            if cmds.listConnections(joint,type='skinCluster'):
                raise ValueError('关节已参与蒙皮。请先完成绑定，再使用新蒙皮骨骼。')
            for attr in ['translate','rotate','scale','jointOrient','radius','offsetParentMatrix']:
                plugs=[joint+'.'+attr]
                children=cmds.attributeQuery(attr,node=joint,listChildren=True) or []
                plugs+=[joint+'.'+child for child in children]
                for plug in plugs:
                    if cmds.getAttr(plug,lock=True) or cmds.listConnections(plug,source=True,destination=False):
                        raise ValueError('关节存在锁定或已有输入：'+plug)
        chains.append((chain,points))
    if not chains: raise ValueError('请选择骨骼链起点。')
    return chains


def create_fk_skin_rig(radius=1.0,align_end=True,master_rotation=True,nodes=None):
    """Build one independent guide per selected linear chain, including its tip."""
    cmds=commands(); positive(radius,'控制器半径'); plans=_chains(nodes)
    result=FKSkinResult()
    with atomic_undo_group('创建 FK 单关节蒙皮系统'):
        for chain,points in plans:
            if align_end:
                cmds.delete(cmds.orientConstraint(chain[-2],chain[-1],maintainOffset=False))
                cmds.makeIdentity(chain[-1],apply=True,translate=False,rotate=True,scale=False)
            fk=create_fk_controls(radius=radius,hierarchy=True,include_ends=True,master_rotation=master_rotation,nodes=[chain[0]])
            result.controls.update(fk.controls); result.offsets.update(fk.offsets)
            result.constraints.extend(fk.constraints); result.masters.extend(fk.masters)
            root_name=chain[0].rsplit('|',1)[-1]
            curve=cmds.curve(name=':'+root_name+'rotCurve',degree=min(2,len(points)-1),point=points)
            group=cmds.group(curve,name=':'+root_name+'rotCurveGrp')
            cmds.setAttr(group+'.visibility',False,lock=True)
            curve=cmds.listRelatives(group,children=True,fullPath=True)[0]
            result.curves.append(curve)
            for i,joint in enumerate(chain):
                control=fk.controls[joint]; leaf=joint.rsplit('|',1)[-1]
                # The source supports translating controls as well as rotating them.
                for axis in 'XYZ': cmds.setAttr(control+'.translate'+axis,lock=False,keyable=True)
                cmds.setAttr(joint+'.radius',.01)
                skin=cmds.createNode('joint',name=':'+leaf+'BJTA',parent=joint)
                skin=cmds.ls(skin,long=True)[0]
                cmds.connectAttr(joint+'.scale',skin+'.inverseScale')
                cmds.connectAttr(control+'.scale',skin+'.scale')
                result.skin_joints[joint]=skin
                cluster,handle=cmds.cluster(curve+f'.cv[{i}]',name=':'+leaf+'_guideCluster',relative=False)
                handle=cmds.parent(handle,control,absolute=True)[0]
                cmds.setAttr(handle+'.visibility',False,lock=True)
                result.clusters.append(cluster)
                constraint=cmds.tangentConstraint(curve,skin,aimVector=(1,0,0),upVector=(0,1,0),
                    worldUpType='objectrotation',worldUpVector=(0,1,0),worldUpObject=control,
                    name=':'+leaf+'_skinTangent')[0]
                result.tangent_constraints.append(constraint)
        result.changed=list(result.controls.values())+list(result.skin_joints.values())
    return result
