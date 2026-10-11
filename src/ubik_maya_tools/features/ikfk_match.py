"""Scene-owned IK/FK matching guides and explicit pose-preserving switches."""
import json
import math
from contextlib import contextmanager

from ..host.scene import OperationResult,atomic_undo_group,commands,node_edit_reason,resolve_nodes
from .rig_helpers import _check as _rig_check,_transforms as _rig_transforms
from .ikfk import _message,_position,pole_position,role_nodes


def _check(node,attributes):
    # Animation commands create ordinary Maya reference edits on editable plugs.
    _rig_check(node,attributes,allow_referenced=True)


def _transforms(nodes):
    return _rig_transforms(nodes,allow_referenced=True)


def resolve_rig(controller=''):
    cmds=commands(); node=resolve_nodes([controller] if controller else None)[0]
    if cmds.nodeType(node)=='network' and cmds.attributeQuery('ubikRigType',node=node,exists=True):
        if cmds.getAttr(node+'.ubikRigType') not in {'ikfk-v1','ikfk-match-v1'}:
            raise ValueError('该绑定应使用自身的控制器。无缝匹配工具支持普通 IK 和弹簧 IK。')
        return node
    if not cmds.attributeQuery('ubikIKFK',node=node,exists=True): raise ValueError('请选择本工程的绑定节点或指定已配置的切换控制器。')
    metas=cmds.listConnections(node+'.ubikIKFK',source=True,destination=False,type='network') or []
    if len(metas)!=1: raise ValueError('系统节点关联已损坏。')
    return metas[0]


def configure_ikfk_matching(controller='',ik_control='',pole_control='',fk_controls=None,joints=None,attribute='ikfk'):
    cmds=commands(); internal=not any((ik_control,pole_control,fk_controls,joints))
    if internal:
        meta=resolve_rig(controller); switches=role_nodes(meta,'switch')
        if not switches: raise ValueError('该系统只创建了 IK，没有 FK 切换控制器。')
        controller=switches[0]; ik_control=role_nodes(meta,'ikControl')[0]; pole_control=role_nodes(meta,'pole')[0]
        fk_controls=role_nodes(meta,'fkControls'); joints=role_nodes(meta,'bind')
    else:
        controller=_transforms([controller])[0]; ik_control=_transforms([ik_control])[0]; pole_control=_transforms([pole_control])[0]
        fk_controls=_transforms(fk_controls.split() if isinstance(fk_controls,str) else fk_controls)
        joints=resolve_nodes(joints.split() if isinstance(joints,str) else joints)
        if len(joints)!=len(fk_controls) or len(joints)<2 or any(cmds.nodeType(j)!='joint' for j in joints): raise ValueError('FK 控制器与绑定关节应按同一顺序输入，数量应一致。')
        if cmds.attributeQuery('ubikIKFK',node=controller,exists=True): raise ValueError('控制器已经关联其他系统。')
        meta=None
    if node_edit_reason(controller,allow_referenced=True): raise ValueError('切换控制器不可编辑。')
    _check(controller,[attribute]); plug=controller+'.'+attribute
    if cmds.getAttr(plug,type=True) not in {'double','float','long','short'}: raise ValueError('切换属性应为数值属性。')
    if cmds.attributeQuery('ikfkSwitch',node=controller,exists=True): raise ValueError('控制器已有无缝切换设置。')
    with atomic_undo_group('配置 IK/FK 无缝切换'):
        if meta is None:
            meta=cmds.createNode('network',name='IKFKMatchingData')
            cmds.addAttr(meta,longName='ubikRigType',dataType='string'); cmds.setAttr(meta+'.ubikRigType','ikfk-match-v1',type='string')
            for role,nodes in [('bind',joints),('fkControls',fk_controls),('ikControl',[ik_control]),('pole',[pole_control]),('switch',[controller])]: _message(meta,role,nodes)
            cmds.addAttr(controller,longName='ubikIKFK',attributeType='message'); cmds.connectAttr(meta+'.message',controller+'.ubikIKFK')
        guides=[]
        for index,(control,joint) in enumerate(zip(fk_controls+[ik_control],joints+[joints[-1]])):
            parents=cmds.listRelatives(control,parent=True,fullPath=True) or []
            guide=cmds.createNode('transform',name=control.rsplit('|',1)[-1]+'_MatchGuide',**({'parent':parents[0]} if parents else {}))
            source=joint if internal and index<len(fk_controls) else control
            cmds.xform(guide,worldSpace=True,matrix=cmds.xform(source,q=True,ws=True,matrix=True)); cmds.setAttr(guide+'.visibility',False)
            cmds.parentConstraint(joint,guide,maintainOffset=True); guides.append(cmds.ls(guide,long=True)[0])
        _message(meta,'matchGuides',guides)
        cmds.addAttr(meta,longName='matchSettings',dataType='string'); cmds.setAttr(meta+'.matchSettings',json.dumps(dict(attribute=attribute,fk_value=0,ik_value=10)),type='string')
        cmds.addAttr(controller,longName='ikfkSwitch',attributeType='enum',enumName='IK:FK',keyable=True)
        cmds.setAttr(controller+'.ikfkSwitch',0 if cmds.getAttr(plug)>=5 else 1)
        # A dedicated selectable control preserves the source's click-to-toggle workflow.
        auto=cmds.circle(name=controller.rsplit('|',1)[-1]+'_AutoSwitch',normal=(0,1,0),radius=max(math.dist(_position(joints[-2]),_position(joints[-1]))*.05,.01),constructionHistory=False)[0]
        group=cmds.group(auto,name=auto+'Grp'); auto_uid=cmds.ls(auto,uuid=True)[0]
        cmds.delete(cmds.parentConstraint(controller,group)); cmds.parentConstraint(controller,group,maintainOffset=True); cmds.scaleConstraint(controller,group,maintainOffset=True)
        auto=cmds.ls(auto_uid,long=True)[0]; cmds.addAttr(auto,longName='ubikIKFKAuto',attributeType='message'); cmds.connectAttr(meta+'.message',auto+'.ubikIKFKAuto')
        _message(meta,'autoControl',[auto]); _message(meta,'matchGroup',[group])
    return OperationResult(changed=[controller,auto])


def _validate_control(node,rotation=False,position=False):
    _transforms([node]); attrs=[]
    if rotation: attrs.extend('rotate'+axis for axis in 'XYZ')
    if position: attrs.extend('translate'+axis for axis in 'XYZ')
    _check(node,attrs)


def _set_joint_world_rotation(joint,matrix):
    from maya.api import OpenMaya as om
    cmds=commands(); local=om.MMatrix(matrix)*om.MMatrix(cmds.getAttr(joint+'.parentInverseMatrix[0]'))
    if cmds.getAttr(joint+'.segmentScaleCompensate'):
        x,y,z=cmds.getAttr(joint+'.inverseScale')[0]
        local*=om.MMatrix([x,0,0,0,0,y,0,0,0,0,z,0,0,0,0,1])
    orient=om.MEulerRotation(*[math.radians(v) for v in cmds.getAttr(joint+'.jointOrient')[0]]).asMatrix()
    local*=orient.inverse(); rotation=om.MTransformationMatrix(local).rotation()
    rotation.reorderIt(cmds.getAttr(joint+'.rotateOrder'))
    cmds.setAttr(joint+'.rotate',*[math.degrees(v) for v in (rotation.x,rotation.y,rotation.z)],type='double3')


@contextmanager
def _job_transaction(meta,controller,attribute,controls,ik,pole):
    """Restore callback writes while keeping Maya's compressed Undo group intact."""
    cmds=commands(); plugs=[]
    for node,attrs in [(controller,[attribute,'ikfkSwitch']),
                       (ik,['translate','rotate','shortLimit','strech','lockElobow']),
                       (pole,['translate'])]+[(c,['rotate','length']) for c in controls]:
        plugs.extend(node+'.'+a for a in attrs if cmds.objExists(node+'.'+a))
    plugs.extend(ik+f'.length{i}' for i in range(len(role_nodes(meta,'bind'))-1) if cmds.objExists(ik+f'.length{i}'))
    handles=role_nodes(meta,'handle') if cmds.attributeQuery('handle',node=meta,exists=True) else []
    joints=role_nodes(meta,'ik') if cmds.attributeQuery('ik',node=meta,exists=True) else []
    for joint in joints: plugs.extend(joint+'.'+a for a in ['rotate','preferredAngle'])
    plugs.extend(h+'.springRestPoleVector' for h in handles if cmds.objExists(h+'.springRestPoleVector'))
    plugs.extend(h+'.ikBlend' for h in handles)
    values=[(p,cmds.getAttr(p),cmds.getAttr(p,type=True)) for p in dict.fromkeys(plugs)]
    try: yield
    except Exception:
        modified=[item for item in values if cmds.getAttr(item[0])!=item[1]]
        restore_joints=any(p.startswith(tuple(j+'.' for j in joints)) for p,_,_ in modified) if joints else False
        if restore_joints:
            for handle in handles: cmds.setAttr(handle+'.ikBlend',0)
            modified=[item for item in values if item in modified or item[0].endswith('.ikBlend')]
        for plug,value,kind in modified:
            if cmds.getAttr(plug)==value: continue
            if kind=='double3': cmds.setAttr(plug,*value[0],type='double3')
            else: cmds.setAttr(plug,value)
        raise


def switch_ikfk(controller='',mode='toggle',key=False,_compress_job=False):
    cmds=commands(); meta=resolve_rig(controller)
    if not cmds.attributeQuery('matchSettings',node=meta,exists=True): raise ValueError('请先配置无缝切换。')
    settings=json.loads(cmds.getAttr(meta+'.matchSettings')); controller=role_nodes(meta,'switch')[0]; plug=controller+'.'+settings['attribute']
    own_rig=cmds.getAttr(meta+'.ubikRigType')=='ikfk-v1'
    rig_settings=json.loads(cmds.getAttr(meta+'.settings')) if own_rig else {}
    if mode=='toggle': mode='fk' if cmds.getAttr(plug)>=5 else 'ik'
    if mode not in {'ik','fk'}: raise ValueError('请选择 IK、FK 或切换。')
    joints=role_nodes(meta,'bind'); controls=role_nodes(meta,'fkControls'); ik=role_nodes(meta,'ikControl')[0]; pole=role_nodes(meta,'pole')[0]
    guides=role_nodes(meta,'matchGuides'); matrices=[cmds.xform(g,q=True,ws=True,matrix=True) for g in guides]
    points=[_position(j) for j in joints]; scales=[cmds.getAttr(j+'.scaleX') for j in joints[:-1]]
    original_pose=[cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
    ik_pose_matches=False
    if own_rig:
        ik_pose_matches=max(abs(a-b) for j,matrix in zip(role_nodes(meta,'ik'),original_pose) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),matrix))<1e-4
    _check(controller,[settings['attribute'],'ikfkSwitch'])
    for c in controls if mode=='fk' else [ik]: _validate_control(c,rotation=True,position=mode=='ik')
    if mode=='ik': _validate_control(pole,position=True)
    if own_rig:
        if mode=='fk':
            for c in controls[:-1]: _check(c,['length'])
        else:
            attrs=[f'length{i}' for i in range(len(scales))]+['shortLimit','strech']
            if cmds.objExists(ik+'.lockElobow'): attrs.append('lockElobow')
            _check(ik,attrs)
    changed=[]
    with (_job_transaction(meta,controller,settings['attribute'],controls,ik,pole) if _compress_job else atomic_undo_group('无缝切换 IK/FK')):
        snapshots=[]
        for matrix in matrices:
            snapshot=cmds.createNode('transform',name='IKFKPoseSnapshot',skipSelect=True); cmds.xform(snapshot,worldSpace=True,matrix=matrix); snapshots.append(snapshot)
        try:
            if mode=='fk':
                for i,(control,snapshot) in enumerate(zip(controls,snapshots)):
                    if own_rig and i<len(scales): cmds.setAttr(control+'.length',scales[i])
                    cmds.matchTransform(control,snapshot,rotation=True,position=False,scale=False); changed.append(control)
            else:
                cmds.matchTransform(ik,snapshots[-1],rotation=True,position=True,scale=False)
                fallback=cmds.xform(joints[0],q=True,ws=True,matrix=True)[4:7]
                distance=math.dist(_position(pole),points[1 if len(points)<=3 else 2])
                pole_points=[points[0],points[1],points[-1]] if own_rig and len(points)>3 and not rig_settings['spring'] else points
                if not ik_pose_matches: cmds.xform(pole,worldSpace=True,translation=pole_position(pole_points,max(distance,.01),fallback))
                if own_rig:
                    for i,scale in enumerate(scales): cmds.setAttr(ik+f'.length{i}',scale)
                    cmds.setAttr(ik+'.shortLimit',1); cmds.setAttr(ik+'.strech',max(1.2,cmds.getAttr(ik+'.strech')))
                    if cmds.objExists(ik+'.lockElobow'): cmds.setAttr(ik+'.lockElobow',0)
                    handle=role_nodes(meta,'handle')[0]; ik_joints=role_nodes(meta,'ik')
                    if len(ik_joints)>3 and not ik_pose_matches:
                        cmds.setAttr(handle+'.ikBlend',0)
                        for joint,bound in zip(ik_joints[:-1],joints[:-1]):
                            _set_joint_world_rotation(joint,cmds.xform(bound,q=True,ws=True,matrix=True))
                            cmds.setAttr(joint+'.preferredAngle',*cmds.getAttr(joint+'.rotate')[0],type='double3')
                        if rig_settings['spring']:
                            cmds.setAttr(handle+'.springRestPoleVector',*cmds.getAttr(handle+'.poleVector')[0],type='double3')
                        cmds.setAttr(handle+'.ikBlend',1)
                changed.extend([ik,pole])
            cmds.setAttr(plug,settings['ik_value'] if mode=='ik' else settings['fk_value'])
            if own_rig and mode=='ik' and len(joints)>1 and not ik_pose_matches:
                # RP's cached reference plane can differ from the new preferred
                # pose. Rotate the pole by the measured root rotation difference.
                from maya.api import OpenMaya as om
                desired=om.MTransformationMatrix(om.MMatrix(original_pose[0])).rotation(asQuaternion=True).asMatrix()
                for _ in range(12):
                    error=max(abs(a-b) for joint,matrix in zip(joints,original_pose) for a,b in zip(cmds.xform(joint,q=True,ws=True,matrix=True),matrix))
                    if error<1e-5: break
                    actual=om.MTransformationMatrix(om.MMatrix(cmds.xform(joints[0],q=True,ws=True,matrix=True))).rotation(asQuaternion=True).asMatrix()
                    delta=actual.inverse()*desired
                    root=om.MVector(*points[0]); offset=om.MVector(*_position(pole))-root
                    target=offset*delta+root
                    cmds.xform(pole,worldSpace=True,translation=list(target))
            enum=0 if mode=='ik' else 1
            if cmds.getAttr(controller+'.ikfkSwitch')!=enum: cmds.setAttr(controller+'.ikfkSwitch',enum)
            error=max(abs(a-b) for joint,matrix in zip(joints,original_pose) for a,b in zip(cmds.xform(joint,q=True,ws=True,matrix=True),matrix))
            if error>1e-4: raise ValueError(f'当前求解器尚未保持该姿态，世界矩阵最大误差为 {error:.8g}。本次切换已撤销。')
            if key:
                for control in changed:
                    attrs=['translate'+axis for axis in 'XYZ'] if control==pole else ['rotate'+axis for axis in 'XYZ']
                    if mode=='ik' and control==ik: attrs.extend('translate'+axis for axis in 'XYZ')
                    if own_rig and mode=='fk' and cmds.objExists(control+'.length'): attrs.append('length')
                    if own_rig and control==ik:
                        attrs.extend(f'length{i}' for i in range(len(scales)))
                        attrs.extend(['shortLimit','strech'])
                        if cmds.objExists(ik+'.lockElobow'): attrs.append('lockElobow')
                    cmds.setKeyframe(control,attribute=attrs)
                if own_rig and mode=='ik' and len(joints)>3:
                    for joint in role_nodes(meta,'ik')[:-1]: cmds.setKeyframe(joint,attribute=['preferredAngle'+axis for axis in 'XYZ'])
                    if rig_settings['spring']:
                        cmds.setKeyframe(role_nodes(meta,'handle')[0],attribute=['springRestPoleVector'+str(i) for i in range(3)])
                cmds.setKeyframe(controller,attribute=[settings['attribute'],'ikfkSwitch'])
                cmds.keyTangent(controller,attribute=[settings['attribute'],'ikfkSwitch'],outTangentType='step')
        finally: cmds.delete(snapshots)
    return OperationResult(changed=changed+[controller])
