"""Sampled bone-chain Spring Magic, with owned native calculation joints."""
import math
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from ..core.spring_geometry import add,sub,mul,dot,length,unit,lerp,capsule_distance,fixed_length_capsule,segment_capsule_contact,plane_contact
from .animation_capture import frame_range
from .spring_environment import inspect_spring_environment

CHANNELS=('translate','rotate','scale','shear','jointOrient','rotateAxis','inverseScale')
@dataclass
class SpringResult(OperationResult):
    samples:int=0
    collision_contacts:int=0
    message:str=''

def _matrix(n):return commands().xform(n,q=True,worldSpace=True,matrix=True)
def _position(n):return tuple(_matrix(n)[12:15])
def _cm_to_ui():
    from maya.api import OpenMaya as om
    return om.MDistance(1.,om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit())
def _put(n,point):commands().xform(n,worldSpace=True,translation=mul(point,_cm_to_ui()))
def _point(p,m):
    from maya.api import OpenMaya as om
    return tuple(om.MPoint(*p)*om.MMatrix(m))[:3]
def _inverse(m):
    from maya.api import OpenMaya as om
    return list(om.MMatrix(m).inverse())
def _axis(p,m):return unit(sub(_point(p,m),_point((0,0,0),m)))
def _state(n):
    cmds=commands();data={a:tuple(cmds.getAttr(n+'.'+a)[0]) for a in CHANNELS};data.update(rotateOrder=cmds.getAttr(n+'.rotateOrder'),segmentScaleCompensate=cmds.getAttr(n+'.segmentScaleCompensate'),offsetParentMatrix=cmds.getAttr(n+'.offsetParentMatrix'));return data
def _write(n,data):
    cmds=commands()
    for a in CHANNELS:cmds.setAttr(n+'.'+a,*data[a])
    cmds.setAttr(n+'.rotateOrder',data['rotateOrder']);cmds.setAttr(n+'.segmentScaleCompensate',data['segmentScaleCompensate'])
    cmds.setAttr(n+'.offsetParentMatrix',*data['offsetParentMatrix'],type='matrix')
def _joints(nodes,hierarchy,stretch):
    cmds=commands();selected=resolve_nodes(nodes)
    if any(cmds.nodeType(n)!='joint' for n in selected):raise ValueError('用户需要选择骨骼。')
    picked=list(selected)
    if hierarchy:
        for n in selected:picked.extend(cmds.listRelatives(n,allDescendents=True,fullPath=True,type='joint') or [])
    picked=sorted(set(picked),key=lambda n:(n.count('|'),n));children={};skipped={}
    from maya.api import OpenMaya as om
    for n in picked:
        s=om.MSelectionList();s.add(n)
        if len(om.MDagPath.getAllPathsTo(s.getDagPath(0).node()))!=1:raise ValueError('弹簧骨骼具有多个实例路径。')
        tips=cmds.listRelatives(n,children=True,type='joint',fullPath=True) or []
        if not tips:skipped[n]='末端骨骼保留。';continue
        if len(tips)!=1:raise ValueError('骨骼有多个直接子骨骼。用户需要选择单条骨链上的对象。')
        if not cmds.listRelatives(n,parent=True):skipped[n]='场景根骨骼作为动画输入保留。';continue
        children[n]=tips[0]
    if not children:raise ValueError('选择中没有具有父对象和单个子骨骼的可计算骨骼。用户可以开启处理子骨骼。')
    outputs=[(n,'rotate'+axis) for n in children for axis in 'XYZ']
    if stretch:outputs.extend((tip,'translate'+axis) for tip in dict.fromkeys(children.values()) for axis in 'XYZ')
    for n,a in outputs:
        if node_edit_reason(n) or cmds.getAttr(n+'.'+a,lock=True):raise ValueError('弹簧输出骨骼或通道已锁定或来自引用。')
        incoming=cmds.listConnections(n+'.'+a,s=True,d=False,plugs=True) or []
        if any(not cmds.nodeType(p.split('.')[0]).startswith('animCurve') for p in incoming):raise ValueError('弹簧输出通道带有约束或动画层输入。用户需要先使用独立代理骨骼。')
    return children,outputs,skipped

def _environment(data,proxies):
    from maya.api import OpenMaya as om
    out=[]
    for e in data:
        value=dict(e);matrix=e['matrix']
        if e['follow'] in proxies:matrix=list(om.MMatrix(e['relative'])*om.MMatrix(_matrix(proxies[e['follow']])))
        value['matrix']=matrix
        if e['kind']=='capsule':
            scales=[length(tuple(matrix[i:i+3])) for i in (0,4,8)]
            if min(scales)<=1e-8 or max(scales)-min(scales)>1e-5*max(scales):raise ValueError('胶囊碰撞对象需要正的均匀世界缩放。')
            value.update(a=_point((-e['length']*.5,0,0),matrix),b=_point((e['length']*.5,0,0),matrix),r=e['radius']*scales[0])
        out.append(value)
    return out

def _contacts(base,previous,target,environment,fast):
    contacts=0
    for e in environment:
        if e['kind']=='capsule':
            contact=segment_capsule_contact(previous,target,e['a'],e['b'],e['r'])
            if contact is not None:target=contact;contacts+=1;previous=contact if fast else previous
        elif e['kind']=='plane':
            inverse=_inverse(e['matrix']);local=plane_contact(_point(base,inverse),_point(target,inverse),None,e['width'],e['depth'])
            if local is not None:target=_point(local,e['matrix']);contacts+=1;previous=target if fast else previous
    return previous,target,contacts

def _aim(proxy,args,weights,aim,local_up,up,rotate_axis):
    cmds=commands();constraint=cmds.aimConstraint(*(args+[proxy]),aimVector=_axis(aim,list(rotate_axis)),upVector=_axis(local_up,list(rotate_axis)),worldUpType='vector',worldUpVector=up)[0]
    for attr,value in zip(cmds.aimConstraint(constraint,q=True,weightAliasList=True),weights):cmds.setAttr(constraint+'.'+attr,value)
    rotation=cmds.getAttr(proxy+'.rotate')[0];cmds.delete(constraint);cmds.setAttr(proxy+'.rotate',*rotation)

def _endpoint_contact(base,point,e):
    if e['kind']=='capsule':return fixed_length_capsule(base,point,e['a'],e['b'],e['r'])
    if e['kind']!='plane':return point
    from maya.api import OpenMaya as om
    inverse=_inverse(e['matrix']);local=plane_contact(_point(base,inverse),_point(point,inverse),None,e['width'],e['depth'])
    if local is None:return point
    normal=_axis((0,1,0),list(om.MMatrix(inverse).transpose()));height=dot(sub(base,tuple(e['matrix'][12:15])),normal);bone_length=length(sub(point,base));horizontal=sub(sub(point,base),mul(normal,dot(sub(point,base),normal)))
    direction=unit(horizontal,_axis((1,0,0),e['matrix']));return add(base,add(mul(direction,math.sqrt(max(0.,bone_length*bone_length-height*height))),mul(normal,-height)))

def bake_spring_chain(spring=.7,twist=.7,tension=.5,stretch=0.,inertia=0.,substeps=1,playback=True,start=1.,end=24.,hierarchy=True,pose_match=True,cycle=False,collisions=True,fast_move=False,whole_frames=True,wind=True,nodes=None):
    cmds=commands();start,end=frame_range(playback,start,end)
    for value in (spring,twist,tension,stretch,inertia):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=1:raise ValueError('摆动、扭转、张力、伸缩和惯性需要是 0 到 1 的数值。')
    if type(substeps) is not int or not 1<=substeps<=64:raise ValueError('每帧子步数需要是 1 到 64 的整数。')
    if end<=start or (end-start)*substeps>100000:raise ValueError('弹簧结束时间需要晚于开始时间，范围最多包含十万次采样。')
    children,outputs,skipped=_joints(nodes,hierarchy,stretch);bones=list(children);all_nodes=sorted(set(bones+list(children.values())),key=lambda n:(n.count('|'),n))
    frames=[start+i/substeps for i in range(int(math.floor((end-start)*substeps))+1)]
    if frames[-1]<end-1e-9:frames.append(end)
    before=cmds.currentTime(q=True);reference=[];result=SpringResult(changed=bones,skipped=skipped,samples=len(frames))
    # Snapshot all source motion before any output animation is changed.
    try:
        for time in frames:
            cmds.currentTime(time);states={n:_state(n) for n in all_nodes};matrices={n:_matrix(n) for n in all_nodes};parents={n:cmds.listRelatives(n,parent=True,fullPath=True)[0] for n in bones}
            parent_matrices={n:_matrix(p) for n,p in parents.items()};env=[]
            for root,e in inspect_spring_environment().details.items() if collisions or wind else []:
                if e['kind']=='wind' and not wind or e['kind']!='wind' and not collisions:continue
                if any(not math.isfinite(v) for v in e['matrix']):raise ValueError('弹簧环境矩阵包含无效数值。')
                follow=max((n for n in bones if root.startswith(n+'|')),key=len,default=None)
                e=dict(e)
                for attr in ('length','radius','width','depth'):
                    if attr in e:
                        if not math.isfinite(e[attr]) or e[attr]<=0:raise ValueError('碰撞对象尺寸无效。')
                        if cmds.getAttr(root+'.'+attr,type=True)=='doubleLinear':e[attr]/=_cm_to_ui()
                from maya.api import OpenMaya as om
                env.append(dict(e,follow=follow,relative=list(om.MMatrix(e['matrix'])*om.MMatrix(matrices[follow]).inverse()) if follow else None))
                if e['kind']=='wind' and (any(not math.isfinite(e[a]) for a in ('minForce','maxForce','frequency')) or e['minForce']>e['maxForce'] or e['frequency']<0):raise ValueError('风力对象的范围或频率无效。')
            for n,tip in children.items():
                if length(states[tip]['translate'])<=1e-8:raise ValueError('骨骼的直接子级位置重合，工具无法确定方向。')
            reference.append(dict(states=states,matrices=matrices,parents=parents,parent_matrices=parent_matrices,environment=env))
    finally:cmds.currentTime(before)
    root=None;proxies={};parent_refs={};history={};calculated={n:[] for n in bones};translations={n:[] for n in dict.fromkeys(children.values())} if stretch else {}
    ratio=(1.-spring)/substeps;twist_ratio=(1.-twist)/substeps
    tension_ratio=tension*(1./(1.+math.exp(substeps-1.))+.5)
    period=360. if cmds.currentUnit(q=True,angle=True)=='deg' else math.tau
    with atomic_undo_group('计算并烘焙骨链弹簧动画'):
        try:
            root=cmds.createNode('transform',name=':ubikSpringCalculation');cmds.setAttr(root+'.visibility',False)
            for n in all_nodes:
                parent=cmds.listRelatives(n,parent=True,fullPath=True) or [];parent=parent[0] if parent else None
                if parent in proxies:p=proxies[parent]
                else:p=cmds.createNode('transform',name='springParentReference',parent=root);parent_refs[n]=p
                proxy=cmds.createNode('joint',name='springCalculationBone',parent=p);proxy=cmds.ls(proxy,long=True)[0];proxies[n]=proxy
                for plug in cmds.listConnections(proxy+'.inverseScale',s=True,d=False,plugs=True) or []:cmds.disconnectAttr(plug,proxy+'.inverseScale')
            target=cmds.spaceLocator(name='springCalculationTarget')[0];target=cmds.parent(target,root)[0];up_target=cmds.spaceLocator(name='springCalculationPrevious')[0];up_target=cmds.parent(up_target,root)[0]
            grand_target=cmds.spaceLocator(name='springCalculationTension')[0];grand_target=cmds.parent(grand_target,root)[0]
            for pass_index in range(2 if cycle else 1):
                for index,(time,ref) in enumerate(zip(frames,reference)):
                    for n in all_nodes:
                        data=dict(ref['states'][n])
                        if not pose_match:data.update(rotate=reference[0]['states'][n]['rotate'])
                        _write(proxies[n],data)
                        if n in parent_refs:
                            parent=cmds.listRelatives(n,parent=True,fullPath=True) or []
                            matrix=ref['parent_matrices'][n] if n in ref['parent_matrices'] else (ref['matrices'][parent[0]] if parent and parent[0] in ref['matrices'] else _matrix(parent[0]) if parent else [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1])
                            cmds.xform(parent_refs[n],worldSpace=True,matrix=matrix)
                    for n,tip in children.items():
                        proxy=proxies[n];parent_matrix=_matrix(cmds.listRelatives(proxy,parent=True,fullPath=True)[0]);base=_position(proxy);old=history.get(n);source=ref if pose_match else reference[0]
                        relative_child=_point(tuple(source['matrices'][tip][12:15]),_inverse(source['parent_matrices'][n]));desired=_point(relative_child,parent_matrix)
                        aim=unit(ref['states'][tip]['translate']);local_up=(0.,0.,1.) if abs(dot(aim,(0.,1.,0.)))>.95 else (0.,1.,0.)
                        from maya.api import OpenMaya as om
                        reference_matrix=list(om.MMatrix(source['matrices'][n])*om.MMatrix(source['parent_matrices'][n]).inverse()*om.MMatrix(parent_matrix))
                        reference_up=_axis(local_up,reference_matrix);env=_environment(ref['environment'],proxies)
                        env=[e for e in env if e['kind']=='wind' or not (e['follow'] and (e['follow']==n or e['follow'].startswith(n+'|')))]
                        hit=0
                        if old is not None:
                            previous=old['child'];velocity=sub(old['child'],old['previous'])
                            if inertia:desired=add(desired,mul(sub(desired,previous),(1.-ratio)*(1.-inertia)/substeps))
                            desired=add(desired,mul(velocity,inertia/substeps))
                            for e in env:
                                if e['kind']=='wind':
                                    force=(e['maxForce']+e['minForce'])*.5+math.sin((time-start)*e['frequency'])*(e['maxForce']-e['minForce'])*.5
                                    desired=add(desired,mul(_axis((1,0,0),e['matrix']),force/substeps))
                            previous,desired,hit=_contacts(base,previous,desired,env,fast_move)
                            up=unit(lerp(old['up'],reference_up,twist_ratio),reference_up)
                            _put(target,desired);_put(up_target,previous)
                            args=[target,up_target];weights=[ratio,1.-ratio]
                            grand=children.get(tip)
                            if tension and old['child_hit'] and grand and tip in history:
                                _put(grand_target,history[tip]['child']);args.append(grand_target);weights.append((1.-ratio)*tension_ratio)
                            if length(sub(lerp(previous,desired,ratio),base))>1e-9:
                                axis_scale=math.pi/180. if period==360. else 1.
                                rotate_axis=om.MEulerRotation(*(v*axis_scale for v in ref['states'][n]['rotateAxis'])).asMatrix()
                                _aim(proxy,args,weights,aim,local_up,up,rotate_axis)
                            if stretch:
                                local=ref['states'][tip]['translate'];desired_length=length(local)*(1.-stretch)+length(sub(previous,base))*_cm_to_ui()*stretch
                                cmds.setAttr(proxies[tip]+'.translate',*mul(unit(local),desired_length))
                            # Enforce contacts on the actual fixed-length endpoint.
                            for _ in range(8):
                                endpoint=_position(proxies[tip]);corrected=endpoint
                                for e in env:corrected=_endpoint_contact(base,corrected,e)
                                if length(sub(corrected,endpoint))<1e-7:break
                                _put(target,corrected);_aim(proxy,[target],[1.],aim,local_up,up,rotate_axis);hit+=1
                            endpoint=_position(proxies[tip])
                            if any(length(sub(_endpoint_contact(base,endpoint,e),endpoint))>1e-5 for e in env):raise ValueError('多个碰撞对象的限制无法同时满足。用户需要调整碰撞对象。')
                            result.collision_contacts+=hit
                        child_pos=_position(proxies[tip]);up=_axis(local_up,_matrix(proxy))
                        history[n]=dict(child=child_pos,previous=old['child'] if old else child_pos,up=up,child_hit=bool(hit))
                        values=list(cmds.getAttr(proxy+'.rotate')[0]);prior=calculated[n][-1] if calculated[n] else list(ref['states'][n]['rotate'])
                        values=[value+round((last-value)/period)*period for value,last in zip(values,prior)]
                        if pass_index==0:calculated[n].append(values)
                        else:calculated[n][index]=values
                        if tip in translations:
                            value=cmds.getAttr(proxies[tip]+'.translate')[0]
                            if pass_index==0:translations[tip].append(value)
                            else:translations[tip][index]=value
            # Temporary DG objects never replace animator curves or constraints.
            cmds.delete(root);root=None
            from .overlap import _outside_guards
            for n,a in outputs:_outside_guards(n,a,start,end);cmds.cutKey(n,attribute=a,time=(start,end),clear=True)
            indices=[i for i,t in enumerate(frames) if not whole_frames or abs(t-round(t))<1e-8 or i in (0,len(frames)-1)]
            for n,values in calculated.items():
                for index in indices:
                    for axis,value in zip('XYZ',values[index]):cmds.setKeyframe(n,attribute='rotate'+axis,time=frames[index],value=value,inTangentType='linear',outTangentType='linear')
            for n,values in translations.items():
                for index in indices:
                    for axis,value in zip('XYZ',values[index]):cmds.setKeyframe(n,attribute='translate'+axis,time=frames[index],value=value,inTangentType='linear',outTangentType='linear')
        finally:
            if root and cmds.objExists(root):cmds.delete(root)
            cmds.currentTime(before)
    result.message=f'工具已烘焙 {len(bones)} 个骨骼，采样 {len(frames)} 次，记录 {result.collision_contacts} 次碰撞接触。';return result
