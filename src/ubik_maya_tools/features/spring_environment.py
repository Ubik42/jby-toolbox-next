"""Owned animated wind and collision objects for the Spring Magic solver."""
import json,math
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group

TAG='ubik_maya_tools.spring_environment.v1'
@dataclass
class EnvironmentResult:
    changed:list=field(default_factory=list)
    skipped:dict=field(default_factory=dict)
    details:dict=field(default_factory=dict)
    message:str=''

def _number(value,label,positive=False):
    value=float(value)
    if not math.isfinite(value) or (positive and value<=0):raise ValueError(label+'需要是有效'+('正数。' if positive else '数值。'))
    return value

def _id(node):
    cmds=commands();found=cmds.ls(node,long=True) or []
    if len(found)!=1:raise ValueError('弹簧环境节点无法唯一识别。')
    return cmds.ls(found[0],uuid=True)[0]

def _targets(nodes):
    cmds=commands()
    if nodes==[] or (nodes is None and not cmds.ls(sl=True)):return []
    targets=resolve_nodes(nodes)
    from maya.api import OpenMaya as om
    for node in targets:
        if cmds.nodeType(node) not in {'transform','joint'}:raise ValueError('用户需要选择变换对象或骨骼。')
        selection=om.MSelectionList();selection.add(node)
        if len(om.MDagPath.getAllPathsTo(selection.getDagPath(0).node()))!=1:raise ValueError('所选对象具有多个实例路径。')
    return targets

def _tag(root,kind,owned):
    cmds=commands();owned=list(dict.fromkeys(_id(n) for n in [root]+owned))
    identity=_id(root)
    for uid in owned:
        node=cmds.ls(uid,long=True)[0];cmds.addAttr(node,longName='ubikSpringOwner',dataType='string');cmds.setAttr(node+'.ubikSpringOwner',identity,type='string',lock=True)
    cmds.addAttr(root,longName='ubikSpringEnvironment',dataType='string')
    cmds.addAttr(root,longName='ubikSpringOwnership',dataType='string')
    cmds.setAttr(root+'.ubikSpringEnvironment',TAG+':'+kind,type='string',lock=True)
    cmds.setAttr(root+'.ubikSpringOwnership',json.dumps(dict(version=1,kind=kind,root=identity,owned=owned)),type='string',lock=True)
    return cmds.ls(root,long=True)[0]

def _attribute(root,name,value,minimum=None,distance=False):
    cmds=commands();args=dict(longName=name,attributeType='doubleLinear' if distance else 'double',defaultValue=value,keyable=True)
    if minimum is not None:args['minValue']=minimum
    if distance:
        from maya.api import OpenMaya as om
        factor=om.MDistance(1.,om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit());args['defaultValue']/=factor
        if minimum is not None:args['minValue']/=factor
    cmds.addAttr(root,**args)

def _display(mesh):
    cmds=commands()
    for shape in cmds.listRelatives(mesh,shapes=True,fullPath=True) or []:
        cmds.setAttr(shape+'.overrideEnabled',True);cmds.setAttr(shape+'.overrideShading',False)

def _roots(nodes,all_objects):
    cmds=commands();candidates=cmds.ls(type='transform',long=True) if all_objects else _targets(nodes)
    roots=[]
    for n in candidates:
        if not cmds.attributeQuery('ubikSpringEnvironment',node=n,exists=True):continue
        tag=cmds.getAttr(n+'.ubikSpringEnvironment')
        if isinstance(tag,str) and tag.startswith(TAG+':'):roots.append(n)
    return roots

def _record(root):
    cmds=commands()
    try:data=json.loads(cmds.getAttr(root+'.ubikSpringOwnership'))
    except (ValueError,TypeError,RuntimeError) as error:raise ValueError('弹簧环境对象的所有权记录无效。') from error
    if not isinstance(data,dict) or data.get('version')!=1 or data.get('kind') not in {'wind','capsule','plane'} or data.get('root')!=_id(root) or not isinstance(data.get('owned'),list) or not 1<=len(data['owned'])<=512 or not all(isinstance(uid,str) for uid in data['owned']) or len(data['owned'])!=len(set(data['owned'])) or data['root'] not in data['owned']:raise ValueError('弹簧环境对象的所有权记录无效。')
    if cmds.getAttr(root+'.ubikSpringEnvironment')!=TAG+':'+data['kind']:raise ValueError('弹簧环境对象的类型记录无效。')
    owned=[]
    for uid in data['owned']:
        found=cmds.ls(uid,long=True) or []
        if len(found)!=1 or _id(found[0])!=uid:raise ValueError('弹簧环境对象的内部节点已删除或被替换。')
        if not cmds.attributeQuery('ubikSpringOwner',node=found[0],exists=True) or cmds.getAttr(found[0]+'.ubikSpringOwner')!=data['root']:raise ValueError('弹簧环境节点的所有权标记无效。')
        if cmds.objectType(found[0],isAType='dagNode') and found[0]!=root and not found[0].startswith(root+'|'):raise ValueError('弹簧环境的内部对象已移到其他层级。')
        owned.append(found[0])
    return data,owned

def create_spring_wind(min_force=.5,max_force=1.,frequency=1.,nodes=None):
    minimum=_number(min_force,'最小风力');maximum=_number(max_force,'最大风力');frequency=_number(frequency,'频率')
    if minimum>maximum or frequency<0:raise ValueError('最小风力需要小于或等于最大风力，频率需要大于或等于零。')
    cmds=commands();targets=_targets(nodes)
    with atomic_undo_group('创建弹簧风力对象'):
        root,history=cmds.polyCone(name=':springWind',radius=1,height=3,axis=(1,0,0),subdivisionsX=12)
        _display(root)
        for name,value in [('minForce',minimum),('maxForce',maximum),('frequency',frequency)]:_attribute(root,name,value,0 if name=='frequency' else None)
        if targets:cmds.xform(root,worldSpace=True,matrix=cmds.xform(targets[0],q=True,worldSpace=True,matrix=True))
        root=_tag(root,'wind',[history]+(cmds.listRelatives(root,shapes=True,fullPath=True) or []))
    return EnvironmentResult(changed=[root],message='工具已创建弹簧风力对象。对象的本地 X 轴表示风向。')

def create_spring_capsules(length=10.,radius=1.,attach=True,nodes=None):
    length=_number(length,'胶囊长度',True);radius=_number(radius,'胶囊半径',True);cmds=commands()
    targets=_targets(nodes)
    plans=[]
    for base in targets:
        if attach and node_edit_reason(base):raise ValueError('胶囊的父对象已锁定或来自引用。')
        children=cmds.listRelatives(base,children=True,type='joint',fullPath=True) or []
        if len(children)>1:raise ValueError('所选对象有多个直接子骨骼。用户需要选择单条骨链上的对象。')
        a=cmds.xform(base,q=True,worldSpace=True,translation=True)
        b=cmds.xform(children[0],q=True,worldSpace=True,translation=True) if children else None
        size=math.dist(a,b) if b else length
        if size<=1e-8:raise ValueError('胶囊对应的两个骨骼位置相同。')
        plans.append((base,a,b,size))
    if not plans:plans=[(None,[0,0,0],None,length)]
    result=[]
    with atomic_undo_group('创建弹簧胶囊碰撞对象'):
        for base,a,b,size in plans:
            root=cmds.createNode('transform',name=':springCapsule');owned=[]
            _attribute(root,'length',size,1e-6,True);_attribute(root,'radius',radius,1e-6,True)
            cylinder,history=cmds.polyCylinder(name='springCapsuleBody',radius=radius,height=size,axis=(1,0,0),subdivisionsX=12)
            owned.extend(_id(n) for n in [cylinder,history]+(cmds.listRelatives(cylinder,shapes=True,fullPath=True) or []));cylinder=cmds.parent(cylinder,root,relative=True)[0]
            cmds.connectAttr(root+'.length',history+'.height');cmds.connectAttr(root+'.radius',history+'.radius');_display(cylinder)
            for sign in (-1.,1.):
                sphere,hist=cmds.polySphere(name='springCapsuleEnd',radius=radius,subdivisionsX=12,subdivisionsY=8)
                owned.extend(_id(n) for n in [sphere,hist]+(cmds.listRelatives(sphere,shapes=True,fullPath=True) or []));sphere=cmds.parent(sphere,root,relative=True)[0]
                from maya.api import OpenMaya as om
                factor=om.MDistance(1.,om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit())
                multiply=cmds.createNode('multDoubleLinear',name='springCapsuleLength');owned.append(_id(multiply));cmds.setAttr(multiply+'.input2',sign*.5*factor)
                cmds.connectAttr(root+'.length',multiply+'.input1');cmds.connectAttr(multiply+'.output',sphere+'.translateX');cmds.connectAttr(root+'.radius',hist+'.radius');_display(sphere)
                cmds.addAttr(sphere,longName='ubikSpringEndpoint',attributeType='long',defaultValue=int(sign));cmds.setAttr(sphere+'.ubikSpringEndpoint',lock=True)
            cmds.xform(root,worldSpace=True,translation=([(x+y)*.5 for x,y in zip(a,b)] if b else a))
            if b:
                target=cmds.spaceLocator(name='springCapsuleAim')[0];cmds.xform(target,worldSpace=True,translation=b)
                constraint=cmds.aimConstraint(target,root,aimVector=(1,0,0),upVector=(0,1,0),worldUpType='none')[0];cmds.delete(constraint,target)
            elif base:cmds.xform(root,worldSpace=True,rotation=cmds.xform(base,q=True,worldSpace=True,rotation=True))
            if attach and base:root=cmds.parent(root,base,absolute=True)[0]
            # Resolve DAG paths only after all parenting, retaining UUID identities.
            result.append(_tag(root,'capsule',owned))
    return EnvironmentResult(changed=result,message=f'工具已创建 {len(result)} 个弹簧胶囊碰撞对象。长度和半径支持关键帧。')

def create_spring_plane(width=10.,depth=10.,nodes=None):
    width=_number(width,'平面宽度',True);depth=_number(depth,'平面深度',True);cmds=commands()
    targets=_targets(nodes)
    with atomic_undo_group('创建弹簧平面碰撞对象'):
        root,hist=cmds.polyPlane(name=':springCollisionPlane',width=width,height=depth,subdivisionsX=1,subdivisionsY=1)
        _attribute(root,'width',width,1e-6,True);_attribute(root,'depth',depth,1e-6,True)
        cmds.connectAttr(root+'.width',hist+'.width');cmds.connectAttr(root+'.depth',hist+'.height')
        for shape in cmds.listRelatives(root,shapes=True,fullPath=True) or []:cmds.setAttr(shape+'.doubleSided',False)
        _display(root)
        if targets:cmds.xform(root,worldSpace=True,matrix=cmds.xform(targets[0],q=True,worldSpace=True,matrix=True))
        root=_tag(root,'plane',[hist]+(cmds.listRelatives(root,shapes=True,fullPath=True) or []))
    return EnvironmentResult(changed=[root],message='工具已创建弹簧碰撞平面。对象的本地 Y 正方向表示平面正面。')

def inspect_spring_environment(all_objects=True,nodes=None):
    cmds=commands();result=EnvironmentResult()
    for root in _roots(nodes,all_objects):
        data,owned=_record(root);kind=data['kind'];detail=dict(kind=kind,owned_nodes=len(owned),matrix=cmds.xform(root,q=True,worldSpace=True,matrix=True))
        names={'wind':['minForce','maxForce','frequency'],'capsule':['length','radius'],'plane':['width','depth']}[kind]
        for name in names:detail[name]=cmds.getAttr(root+'.'+name)
        if kind!='wind':detail['dimension_unit']=cmds.currentUnit(q=True,linear=True) if cmds.getAttr(root+'.'+names[0],type=True)=='doubleLinear' else 'cm'
        if kind=='capsule':
            ends=[n for n in owned if cmds.attributeQuery('ubikSpringEndpoint',node=n,exists=True)];ends.sort(key=lambda n:cmds.getAttr(n+'.ubikSpringEndpoint'))
            if len(ends)!=2:raise ValueError('胶囊端点记录无效。')
            detail['endpoints']=[cmds.xform(n,q=True,worldSpace=True,translation=True) for n in ends]
        result.details[root]=detail
    result.changed=list(result.details);result.message=f'工具已读取 {len(result.changed)} 个弹簧环境对象。';return result

def remove_spring_environment(all_objects=False,nodes=None):
    cmds=commands();roots=_roots(nodes,all_objects);plans=[]
    for root in roots:
        data,owned=_record(root);ids=set(data['owned'])
        for n in owned:
            if node_edit_reason(n):raise ValueError('弹簧环境内部节点已锁定或来自引用。')
            for connected in cmds.listConnections(n,s=True,d=True) or []:
                if _id(connected) not in ids and connected not in {'initialShadingGroup','defaultRenderUtilityList1','defaultShaderList1','defaultTextureList1'} and not cmds.nodeType(connected).startswith('animCurve'):raise ValueError('弹簧环境节点连接到其他场景用途，工具保留该对象。')
        descendants=cmds.listRelatives(root,allDescendents=True,fullPath=True) or []
        if any(_id(n) not in ids for n in descendants):raise ValueError('弹簧环境对象含有其他子对象，工具保留该对象。')
        plans.append((root,owned))
    with atomic_undo_group('移除弹簧环境对象'):
        for root,owned in plans:cmds.delete(owned)
    return EnvironmentResult(changed=roots,message=f'工具已移除 {len(roots)} 个本工程弹簧环境对象。')
