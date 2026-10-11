"""Variable FK/IK with movable triangular rotation influence.

Behavior reference: Dmitry Kryukov, Variable Kinematics 1.4 (BSD-style).
See docs/licenses/variable-kinematics.txt for the original notice.
"""
from dataclasses import dataclass,field
from ..host.scene import OperationResult,atomic_undo_group,commands,resolve_nodes,node_edit_reason
from .joints import positive,name_value
from .spring_curves import _curve_shape
from .deformer_rigs import _meta,_link
from .rig_helpers import _cube

@dataclass
class VariableResult(OperationResult):
    controls:list[str]=field(default_factory=list)
    curve_controls:list[str]=field(default_factory=list)
    masters:list[str]=field(default_factory=list)
    joints:list[list[str]]=field(default_factory=list)
    drivers:list[list[str]]=field(default_factory=list)
    metadata:list[str]=field(default_factory=list)

def influence(parameter,position,falloff):
    """Reference value; native setRange nodes evaluate this in saved scenes."""
    return max(0.,1.-abs(parameter-position/10.)/(falloff/10.))

def _uid(node):return commands().ls(node,uuid=True)[0]
def _node(uid):return commands().ls(uid,long=True)[0]
def _chain(name,segments,length):
    cmds=commands();out=[]
    for i in range(segments+1):
        node=cmds.createNode('joint',name=':'+name+f'_{i}',**({'parent':_node(out[-1])} if out else {}))
        if out:cmds.connectAttr(_node(out[-1])+'.scale',node+'.inverseScale')
        cmds.setAttr(node+'.translateX',length/segments if i else 0);cmds.setAttr(node+'.radius',max(.1,1-i/(segments+1)));out.append(_uid(node))
    return out

def _weight(control,joint,group,name):
    cmds=commands();p=cmds.createNode('multDoubleLinear',name=':'+name+'_position');cmds.connectAttr(control+'.position',p+'.input1');cmds.setAttr(p+'.input2',.1)
    f=cmds.createNode('multDoubleLinear',name=':'+name+'_falloff');cmds.connectAttr(control+'.falloff',f+'.input1');cmds.setAttr(f+'.input2',.1)
    bounds=[]
    for sign in (1,-1):
        add=cmds.createNode('plusMinusAverage',name=':'+name+'_bound');cmds.setAttr(add+'.operation',1 if sign==1 else 2)
        cmds.connectAttr(p+'.output',add+'.input1D[0]');cmds.connectAttr(f+'.output',add+'.input1D[1]');bounds.append(add)
    if not cmds.listConnections(control+'.maxPos',source=True,destination=False):
        cmds.connectAttr(bounds[0]+'.output1D',control+'.maxPos');cmds.connectAttr(bounds[1]+'.output1D',control+'.minPos')
    sides=[]
    for i in (0,1):
        node=cmds.createNode('setRange',name=':'+name+'_range');cmds.setAttr(node+('.minX' if i==0 else '.maxX'),1)
        cmds.connectAttr(joint+'.parameter',node+'.valueX');cmds.connectAttr(p+'.output',node+('.oldMinX' if i==0 else '.oldMaxX'))
        cmds.connectAttr(bounds[i]+'.output1D',node+('.oldMaxX' if i==0 else '.oldMinX'));sides.append(node)
    choose=cmds.createNode('condition',name=':'+name+'_weight');cmds.setAttr(choose+'.operation',2)
    cmds.connectAttr(joint+'.parameter',choose+'.firstTerm');cmds.connectAttr(p+'.output',choose+'.secondTerm')
    cmds.connectAttr(sides[0]+'.outValueX',choose+'.colorIfTrueR');cmds.connectAttr(sides[1]+'.outValueX',choose+'.colorIfFalseR')
    rotate=cmds.createNode('multiplyDivide',name=':'+name+'_rotation');cmds.connectAttr(control+'.rotate',rotate+'.input1')
    for axis in 'XYZ':cmds.connectAttr(choose+'.outColorR',rotate+'.input2'+axis)
    cmds.connectAttr(rotate+'.output',group+'.rotate');return choose

def _build(mode,segments,control_count,control_size,prefix,nodes):
    cmds=commands();positive(control_size,'控制器大小');name_value(prefix)
    if isinstance(segments,bool) or not isinstance(segments,int) or not 3<=segments<=1000:raise ValueError('骨骼段数应为 3 到 1000。')
    if isinstance(control_count,bool) or not isinstance(control_count,int) or not 1<=control_count<=1000:raise ValueError('参数控制器数量应为 1 到 1000。')
    plans=[]
    for node in resolve_nodes(nodes):
        shape=_curve_shape(node);parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        if node_edit_reason(shape) or node_edit_reason(parent):raise ValueError('路径来自引用或已锁定。')
        if cmds.getAttr(shape+'.form')!=0:raise ValueError('可变运动学需要开放曲线。')
        length=cmds.arclen(shape,constructionHistory=False);positive(length,'路径长度')
        plans.append((shape,length))
    result=VariableResult()
    with atomic_undo_group('创建可变 '+mode+' 绑定'):
        for kind in ('ikSCsolver','ikSplineSolver','hikSolver','ikRPsolver'):
            if not cmds.ls(type=kind):cmds.createNode(kind,name=':'+kind)
        for source,length in plans:
            root=cmds.createNode('transform',name=':'+prefix+'_'+mode+'_system');name=root.rsplit('|',1)[-1]
            meta=_meta(name,'variable-kinematics-v1');cmds.addAttr(meta,longName='mode',dataType='string');cmds.setAttr(meta+'.mode',mode,type='string')
            curve=cmds.duplicate(source,returnRootsOnly=True,name=':'+name+'_path')[0];cmds.delete(curve,constructionHistory=True)
            curve=cmds.ls(curve,long=True)[0];curve_uid=_uid(curve)
            drivers=_chain(name+'_driver',segments,length);bind=_chain(name+'_bind',segments,length)
            points=[(length*i/segments,0,0) for i in range(segments+1)]
            param_curve=cmds.curve(degree=3,point=points)
            from maya.api import OpenMaya as om
            selection=om.MSelectionList();selection.add(_curve_shape(param_curve));fn=om.MFnNurbsCurve(selection.getDagPath(0));minimum,maximum=fn.knotDomain
            parameters=[(fn.closestPoint(om.MPoint(*point),space=om.MSpace.kWorld)[1]-minimum)/(maximum-minimum) for point in points]
            cmds.delete(param_curve)
            for uid,param in zip(drivers,parameters):
                joint=_node(uid);cmds.addAttr(joint,longName='parameter',attributeType='double',minValue=0,maxValue=1);cmds.setAttr(joint+'.parameter',param,channelBox=True)
            right=cmds.curve(degree=3,point=[(x,y,.5) for x,y,z in points]);left=cmds.curve(degree=3,point=points)
            surface=cmds.loft(right,left,constructionHistory=False,reverseSurfaceNormals=True,name=':'+name+'_reference')[0];cmds.delete(right,left)
            cmds.setAttr(surface+'.inheritsTransform',False);surface=cmds.parent(surface,root,relative=True)[0];surface_shape=cmds.listRelatives(surface,shapes=True,fullPath=True)[0]
            skin=cmds.skinCluster(_node(drivers[0]),surface,maximumInfluences=1,skinMethod=1,name=':'+name+'_referenceSkin')[0]
            handle,effector=cmds.ikHandle(startJoint=_node(drivers[0]),endEffector=_node(drivers[-1]),curve=curve,createCurve=False,solver='ikSplineSolver',parentCurve=False)
            # Freeze the fitted rest pose for FK before inserting its rotation groups.
            poses=[cmds.xform(_node(uid),query=True,worldSpace=True,matrix=True) for uid in drivers]
            if mode=='FK':
                cmds.delete(handle,effector)
                for uid,matrix in zip(drivers,poses):cmds.xform(_node(uid),worldSpace=True,matrix=matrix)
            origin=cmds.xform(_node(drivers[0]),query=True,worldSpace=True,translation=True)
            anchor=cmds.spaceLocator(name=':'+name+'_anchor')[0];cmds.xform(anchor,worldSpace=True,translation=origin)
            master,master_group=_cube(anchor,control_size*2,suffix='_master',aligned=False,double_group=False);cmds.delete(anchor)
            master_uid=_uid(master);cmds.parent(master_group,root,absolute=True);master=_node(master_uid)
            curve=cmds.parent(_node(curve_uid),root,absolute=True)[0];cmds.setAttr(curve+'.visibility',False)
            driver_group=cmds.createNode('transform',name=':'+name+'_driverGroup',parent=root);cmds.parent(_node(drivers[0]),driver_group,absolute=True)
            cmds.parentConstraint(master,driver_group,maintainOffset=True);cmds.scaleConstraint(master,driver_group,maintainOffset=True)
            if mode=='IK':cmds.parent(handle,root,absolute=True);cmds.setAttr(handle+'.visibility',False);_link(meta,'handle',handle)
            cmds.setAttr(driver_group+'.visibility',False);cmds.setAttr(surface+'.visibility',False)
            output_group=cmds.createNode('transform',name=':'+name+'_output',parent=master);cmds.parent(_node(bind[0]),output_group,absolute=True)
            controls=[];weights=[];targets=drivers[:]
            for c in range(control_count):
                position=0 if control_count==1 else c/(control_count-1)
                follicle=cmds.createNode('follicle',name=':'+name+f'_follow{c}');follow=cmds.listRelatives(follicle,parent=True,fullPath=True)[0]
                cmds.setAttr(follow+'.inheritsTransform',False);follow=cmds.parent(follow,root,relative=True)[0];follicle=cmds.listRelatives(follow,shapes=True,fullPath=True)[0]
                cmds.connectAttr(surface_shape+'.local',follicle+'.inputSurface');cmds.connectAttr(surface_shape+'.worldMatrix[0]',follicle+'.inputWorldMatrix')
                cmds.connectAttr(follicle+'.outTranslate',follow+'.translate');cmds.connectAttr(follicle+'.outRotate',follow+'.rotate');cmds.setAttr(follicle+'.parameterU',.5);cmds.setAttr(follicle+'.parameterV',position);cmds.setAttr(follow+'.visibility',False)
                control=cmds.circle(name=':'+name+f'_parametric{c}',normal=(1,0,0),radius=control_size,constructionHistory=False)[0]
                control_uid=_uid(control);reverse=cmds.group(control,name=':'+name+f'_reverse{c}');outer=cmds.group(reverse,name=':'+name+f'_followGroup{c}');outer=cmds.parent(outer,master,absolute=True)[0];control=_node(control_uid);reverse=cmds.listRelatives(control,parent=True,fullPath=True)[0]
                cmds.pointConstraint(follow,outer,maintainOffset=False);cmds.orientConstraint(follow,outer,maintainOffset=True)
                negate=cmds.createNode('multiplyDivide',name=':'+name+f'_reverseRotation{c}');cmds.setAttr(negate+'.input2',-1,-1,-1);cmds.connectAttr(control+'.rotate',negate+'.input1');cmds.connectAttr(negate+'.output',reverse+'.rotate')
                cmds.addAttr(control,longName='position',attributeType='double',minValue=0,maxValue=10,defaultValue=position*10,keyable=True)
                cmds.addAttr(control,longName='falloff',attributeType='double',minValue=.0001,maxValue=10,defaultValue=2,keyable=True)
                for attr in ('minPos','maxPos'):cmds.addAttr(control,longName=attr,attributeType='double',minValue=0,maxValue=1)
                fraction=cmds.createNode('multDoubleLinear',name=':'+name+f'_followPosition{c}');cmds.connectAttr(control+'.position',fraction+'.input1');cmds.setAttr(fraction+'.input2',.1);cmds.connectAttr(fraction+'.output',follicle+'.parameterV')
                shape=cmds.listRelatives(control,shapes=True,fullPath=True)[0];cmds.setAttr(shape+'.overrideEnabled',True);cmds.setAttr(shape+'.overrideColor',14)
                for attr in ('translate','scale'):
                    for axis in 'XYZ':cmds.setAttr(control+'.'+attr+axis,lock=True,keyable=False)
                if mode=='IK':
                    for axis in 'YZ':cmds.setAttr(control+'.rotate'+axis,lock=True,keyable=False)
                for i,uid in enumerate(drivers):
                    joint=_node(uid)
                    if mode=='FK':
                        group=cmds.group(joint,name=':'+name+f'_rotation{c}_{i}');cmds.xform(group,worldSpace=True,pivots=cmds.xform(_node(uid),query=True,worldSpace=True,translation=True))
                    else:
                        group=cmds.createNode('transform',name=':'+name+f'_rotation{c}_{i}',parent=_node(targets[i]));targets[i]=_uid(group)
                    weight=_weight(control,_node(uid),group,name+f'_{c}_{i}');weights.append(weight)
                controls.append(control_uid)
            for i,(target,output) in enumerate(zip(targets,bind)):
                cmds.parentConstraint(_node(target),_node(output),maintainOffset=False);_link(meta,'joints',_node(output),i);_link(meta,'drivers',_node(drivers[i]),i)
            if mode=='FK':
                cmds.addAttr(master,longName='length',attributeType='double',minValue=0,maxValue=10,defaultValue=1,keyable=True)
                for uid in drivers[1:-1]:
                    joint=_node(uid);length_node=cmds.createNode('plusMinusAverage',name=':'+name+'_length')
                    cmds.setAttr(length_node+'.input1D[0]',cmds.getAttr(joint+'.translateX')-1);cmds.connectAttr(master+'.length',length_node+'.input1D[1]');cmds.connectAttr(length_node+'.output1D',joint+'.translateX')
            else:
                base=cmds.duplicate(_node(curve_uid),returnRootsOnly=True,name=':'+name+'_basePath')[0];cmds.delete(base,constructionHistory=True)
                if (cmds.listRelatives(base,parent=True,fullPath=True) or [])!=[master]:base=cmds.parent(base,master,absolute=True)[0]
                cmds.setAttr(base+'.visibility',False)
                current_info=cmds.createNode('curveInfo',name=':'+name+'_currentLength');base_info=cmds.createNode('curveInfo',name=':'+name+'_baseLength')
                cmds.connectAttr(_curve_shape(_node(curve_uid))+'.worldSpace[0]',current_info+'.inputCurve');cmds.connectAttr(_curve_shape(base)+'.worldSpace[0]',base_info+'.inputCurve')
                cmds.addAttr(master,longName='stretch',attributeType='double',minValue=0,maxValue=10,defaultValue=10,keyable=True)
                factor=cmds.createNode('multDoubleLinear',name=':'+name+'_stretchFraction');cmds.connectAttr(master+'.stretch',factor+'.input1');cmds.setAttr(factor+'.input2',.1)
                blend=cmds.createNode('blendTwoAttr',name=':'+name+'_stretchLength');cmds.connectAttr(base_info+'.arcLength',blend+'.input[0]');cmds.connectAttr(current_info+'.arcLength',blend+'.input[1]');cmds.connectAttr(factor+'.output',blend+'.attributesBlender')
                ratio=cmds.createNode('multiplyDivide',name=':'+name+'_stretchRatio');cmds.setAttr(ratio+'.operation',2);cmds.connectAttr(blend+'.output',ratio+'.input1X');cmds.connectAttr(base_info+'.arcLength',ratio+'.input2X')
                for uid in drivers[:-1]:cmds.connectAttr(ratio+'.outputX',_node(uid)+'.scaleX')
                cv_controls=[]
                for i,cv in enumerate(cmds.ls(_node(curve_uid)+'.cv[*]',flatten=True)):
                    cluster,cluster_handle=cmds.cluster(cv,relative=False,name=':'+name+f'_cluster{i}')
                    control,outer=_cube(cluster_handle,control_size*.7,suffix='_curveControl',double_group=False);uid=_uid(control);cmds.parent(outer,master,absolute=True);control=_node(uid)
                    cmds.parentConstraint(control,cluster_handle,maintainOffset=True);cmds.parent(cluster_handle,root,absolute=True);cmds.setAttr(cluster_handle+'.visibility',False)
                    for attr in ('rotate','scale'):
                        for axis in 'XYZ':cmds.setAttr(control+'.'+attr+axis,lock=True,keyable=False)
                    cv_controls.append(control);_link(meta,'curveControls',control,i)
                result.curve_controls.extend(cv_controls)
            for i,uid in enumerate(controls):_link(meta,'controls',_node(uid),i)
            for i,node in enumerate(weights):_link(meta,'weights',node,i)
            for role,node in [('root',root),('master',master),('curve',_node(curve_uid)),('reference',surface_shape),('referenceSkin',skin),('source',source)]:_link(meta,role,node)
            result.controls.extend(_node(uid) for uid in controls);result.masters.append(master);result.joints.append([_node(uid) for uid in bind]);result.drivers.append([_node(uid) for uid in drivers]);result.metadata.append(meta)
        result.changed=result.masters+result.controls+result.curve_controls
    return result

def create_variable_fk(segments=20,control_count=2,control_size=1.0,prefix='variable',nodes=None):return _build('FK',segments,control_count,control_size,prefix,nodes)
def create_variable_ik(segments=20,control_count=2,control_size=1.0,prefix='variable',nodes=None):return _build('IK',segments,control_count,control_size,prefix,nodes)
