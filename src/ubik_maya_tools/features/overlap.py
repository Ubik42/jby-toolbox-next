"""Native delayed offset trajectories, aim, axial twist and baked overlap.

Independent implementation of the behavior documented in batch 012.
Temporary constraints are owned by this operation; original rig constraints
are preserved. Debug data can be removed without changing the baked motion.
"""
import math,random
from dataclasses import dataclass,field
from ..host.scene import OperationResult,atomic_undo_group,commands,resolve_nodes,node_edit_reason
from .joints import positive,name_value
from .deformer_rigs import _meta,_link,_role

CHANNELS=[kind+axis for kind in ('translate','rotate') for axis in 'XYZ']
@dataclass
class OverlapResult(OperationResult):
    metadata:list[str]=field(default_factory=list)
    layers:list[str]=field(default_factory=list)
    selection_sets:list[str]=field(default_factory=list)
    debug_roots:list[str]=field(default_factory=list)

def _range(start,end):
    cmds=commands()
    if start is None or end is None:
        a,b=cmds.playbackOptions(q=True,minTime=True),cmds.playbackOptions(q=True,maxTime=True)
        try:
            if not cmds.about(batch=True):
                from maya import mel
                slider=mel.eval('$ubikOverlapSlider=$gPlayBackSlider');selected=cmds.timeControl(slider,q=True,rangeArray=True)
                if selected[1]-selected[0]>1:a,b=selected
        except RuntimeError:pass
        start=a if start is None else start;end=b if end is None else end
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (start,end)) or end-start<1:raise ValueError('帧范围应为有限数值，结束帧应至少比开始帧晚一帧。')
    return start,end

def _chains(nodes,hierarchy):
    cmds=commands();selected=resolve_nodes(nodes)
    for node in selected:
        if not cmds.objectType(node,isAType='transform') or node_edit_reason(node,allow_referenced=True):raise ValueError('请选择可编辑的控制器变换节点。')
    if not hierarchy:
        if len(selected)<2:raise ValueError('请选择至少两个按顺序排列的控制器，或启用层级处理。')
        return [selected]
    chains=[]
    for root in selected:
        descendants=cmds.listRelatives(root,allDescendents=True,fullPath=True,type='transform') or []
        controls=[root]+[n for n in descendants if cmds.listRelatives(n,shapes=True,type='nurbsCurve')]
        controls=list(dict.fromkeys(controls));children={n:[] for n in controls}
        for node in controls[1:]:
            parents=[p for p in controls if node.startswith(p+'|')]
            if parents:children[max(parents,key=lambda p:p.count('|'))].append(node)
        def walk(node,chain):
            if not children[node]:
                if len(chain)>1:chains.append(chain)
            else:
                for child in sorted(children[node]):walk(child,chain+[child])
        walk(root,[root])
    if not chains:raise ValueError('所选层级中需要至少两个曲线控制器。')
    return chains

def _locator(name,parent=None):
    cmds=commands();node=cmds.spaceLocator(name=':'+name)[0]
    if parent:node=cmds.parent(node,parent,relative=True)[0]
    return cmds.ls(node,long=True)[0]

def _snap(source,target):
    cmds=commands();cmds.delete(cmds.parentConstraint(source,target,maintainOffset=False))

def _bake(nodes,start,end,attrs=CHANNELS,layer=False,destination=None):
    commands().bakeResults(nodes,time=(start,end),sampleBy=1,simulation=False,animation='objects',attribute=attrs,
        disableImplicitControl=False,preserveOutsideKeys=True,sparseAnimCurveBake=False,shape=False,
        minimizeRotation=True,bakeOnOverrideLayer=layer,removeBakedAnimFromLayer=False,removeBakedAttributeFromLayer=False,
        **({'destinationLayer':destination} if destination else {}))

def _shift(node,start,delay):
    cmds=commands();curves=cmds.listConnections(node,source=True,destination=False,type='animCurve') or []
    for curve in dict.fromkeys(curves):
        cmds.keyframe(curve,e=True,relative=True,timeChange=delay)
        first=(cmds.keyframe(curve,q=True,timeChange=True) or [start+delay])[0]
        cmds.keyframe(curve,e=True,time=(first,first),absolute=True,timeChange=start)

def _editable_channels(node,translate):
    cmds=commands();attrs=[]
    for attr in CHANNELS:
        if attr.startswith('translate') and not translate:continue
        if cmds.getAttr(node+'.'+attr,keyable=True) and not cmds.getAttr(node+'.'+attr,lock=True):attrs.append(attr)
    return attrs

def _outside_guards(node,attr,start,end):
    """Split existing curves at subframe guards and freeze their outside shape."""
    cmds=commands();plug=node+'.'+attr;curves=cmds.listConnections(plug,source=True,destination=False,type='animCurve') or []
    guards=(start-.001,end+.001)
    if curves:
        for time in guards:cmds.setKeyframe(node,attribute=attr,time=(time,),insert=True)
    else:
        for time in guards:cmds.setKeyframe(node,attribute=attr,time=(time,),value=cmds.getAttr(plug,time=time))
        curves=cmds.listConnections(plug,source=True,destination=False,type='animCurve') or []
    for curve in curves:
        for time in cmds.keyframe(curve,q=True,timeChange=True) or []:
            if start<=time<=end:continue
            values={name:cmds.keyTangent(curve,q=True,time=(time,time),**{name:True})[0] for name in ('inAngle','outAngle','inWeight','outWeight')}
            cmds.keyTangent(curve,e=True,time=(time,time),lock=False,**values)

def bake_overlap(softness=3.,amplitude=1.,translate=False,skip_first=False,hierarchy=False,cycle=False,
                 wind=False,wind_scale=1.,wind_speed=1.,adaptive_scale=True,on_layer=False,
                 selection_set=True,keep_debug=False,start_frame=None,end_frame=None,seed=0,prefix='overlap',nodes=None):
    cmds=commands();positive(amplitude,'摆动强度');positive(wind_speed,'风速');name_value(prefix)
    for value,label in ((softness,'延迟帧数'),(wind_scale,'风幅度')):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:raise ValueError(label+'应为零或大于零的有限数值。')
    if isinstance(seed,bool) or not isinstance(seed,int):raise ValueError('随机种子应为整数。')
    start,end=_range(start_frame,end_frame);chains=_chains(nodes,hierarchy);result=OverlapResult();rng=random.Random(seed)
    targets=list(dict.fromkeys(n for chain in chains for n in chain[(1 if skip_first else 0):]))
    editable={n:_editable_channels(n,translate) for n in targets}
    if not any(editable.values()):raise ValueError('控制器没有可写入的旋转或平移通道。')
    # Constraints and existing layer networks need an override result layer.
    use_layer=bool(on_layer)
    for node,attrs in editable.items():
        for attr in attrs:
            incoming=cmds.listConnections(node+'.'+attr,source=True,destination=False) or []
            if any(not cmds.nodeType(n).startswith('animCurve') or cmds.getAttr(n+'.preInfinity') or cmds.getAttr(n+'.postInfinity') for n in incoming):use_layer=True
    original_time=cmds.currentTime(q=True)
    layer_state={layer:{attr:cmds.getAttr(layer+'.'+attr) for attr in ('mute','solo','lock','preferred','selected')}
        for layer in cmds.ls(type='animLayer')}
    with atomic_undo_group('生成延迟跟随动画'):
        try:
            cmds.currentTime(start,e=True);root=cmds.createNode('transform',name=':'+prefix+'_debug');name=root.rsplit('|',1)[-1]
            meta=_meta(name,'overlap-animation-v1');_link(meta,'debugRoot',root);result.metadata=[meta]
            outputs={};joint_constraints=[]
            for chain_index,chain in enumerate(chains):
                cmds.currentTime(start,e=True);positions=[cmds.xform(n,q=True,ws=True,t=True) for n in chain]
                lengths=[math.dist(a,b) for a,b in zip(positions,positions[1:])]
                if any(v<1e-6 for v in lengths):raise ValueError('相邻控制器的位置过近，无法确定瞄准方向。')
                average=sum(lengths)/len(lengths);distance=(average if adaptive_scale else 5.)*5./amplitude
                joints=[]
                for i,position in enumerate(positions):
                    joint=cmds.createNode('joint',name=':'+name+f'_guide{chain_index}_{i}',parent=joints[-1] if joints else root)
                    cmds.xform(joint,ws=True,t=position);joints.append(cmds.ls(joint,long=True)[0])
                direction=[positions[-1][i]-positions[-2][i] for i in range(3)];norm=math.sqrt(sum(v*v for v in direction))
                tip=cmds.createNode('joint',name=':'+name+f'_tip{chain_index}',parent=joints[-1]);cmds.xform(tip,ws=True,t=[positions[-1][i]+direction[i]/norm*average for i in range(3)])
                cmds.joint(joints[0],e=True,orientJoint='xyz',secondaryAxisOrient='zup',children=True,zeroScaleOrient=True)
                constraints=[]
                for source,joint in zip(chain,joints):
                    constraints+=cmds.pointConstraint(source,joint,maintainOffset=True);constraints+=cmds.orientConstraint(source,joint,maintainOffset=True)
                _bake(joints,start,end);cmds.delete(constraints)
                extended=end
                if cycle:
                    period=end-start
                    for joint in joints:
                        cmds.copyKey(joint,time=(start,end),attribute=CHANNELS);cmds.pasteKey(joint,time=(end,),option='insert',copies=2)
                    extended=end+2*period
                for i,(source,joint) in enumerate(zip(chain,joints)):
                    cmds.currentTime(start,e=True)
                    delayed=_locator(name+f'_delayed{chain_index}_{i}',root);_snap(joint,delayed);cmds.move(distance,0,0,delayed,relative=True,objectSpace=True,worldSpaceDistance=True)
                    center=_locator(name+f'_center{chain_index}_{i}',root);_snap(joint,center)
                    constraints=cmds.parentConstraint(joint,delayed,maintainOffset=True)+cmds.parentConstraint(joint,center,maintainOffset=True)
                    _bake([delayed,center],start,extended);cmds.delete(constraints);_shift(delayed,start,softness);_shift(center,start,softness)
                    wind_node=_locator(name+f'_wind{chain_index}_{i}',delayed)
                    if wind and i==0:
                        spacing=20./wind_speed;frames=[start+k*spacing for k in range(int((extended-start)/spacing)+2)]
                        for axis,offset in (('Y',spacing/2),('Z',0)):
                            for k,frame in enumerate(frames):cmds.setKeyframe(wind_node,attribute='translate'+axis,time=(frame+offset,),value=0 if k==0 else rng.uniform(-1,1)*.07*distance*wind_scale)
                    origin=cmds.createNode('transform',name=':'+name+f'_origin{chain_index}_{i}',parent=joint)
                    axial=_locator(name+f'_axial{chain_index}_{i}',origin);aimed=_locator(name+f'_aimed{chain_index}_{i}',joint);cmds.setAttr(aimed+'.translateX',distance)
                    constraints=cmds.parentConstraint(wind_node,aimed,maintainOffset=True)
                    if translate:constraints+=cmds.pointConstraint(center,origin,maintainOffset=True)
                    constraints+=cmds.aimConstraint(aimed,origin,maintainOffset=True,aimVector=(1,0,0),upVector=(0,1,0),worldUpType='object',worldUpObject=aimed)
                    constraints+=cmds.orientConstraint(aimed,axial,maintainOffset=True,skip=('y','z'))
                    output=_locator(name+f'_result{chain_index}_{i}',root);constraints+=cmds.parentConstraint(axial,output,maintainOffset=False)
                    _bake(output,start,extended);cmds.delete(constraints)
                    if cycle:cmds.keyframe(output,e=True,relative=True,timeChange=-2*(end-start))
                    joint_constraints+=cmds.parentConstraint(output,joint,maintainOffset=True)
                    if source not in outputs:outputs[source]=output
            before_layers=set(cmds.ls(type='animLayer'))
            destination=cmds.animLayer(':'+name+'_animation',override=True) if use_layer else None
            for i,node in enumerate(targets):
                attrs=editable[node]
                if not attrs:result.skipped[node]='旋转与平移通道已锁定或不可关键帧。';continue
                output=outputs[node]
                cmds.currentTime(start,e=True)
                shadow=cmds.duplicate(node,parentOnly=True,name=':'+name+f'_shadow{i}')[0]
                shadow=cmds.ls(shadow,long=True)[0];shadow_constraints=[]
                for attr in CHANNELS:cmds.setAttr(shadow+'.'+attr,lock=False)
                for attr in ('offsetParentMatrix','rotateOrder'):
                    cmds.connectAttr(node+'.'+attr,shadow+'.'+attr,force=True)
                for kind,function in (('rotate',cmds.orientConstraint),('translate',cmds.pointConstraint)):
                    axes=[axis.lower() for axis in 'XYZ' if kind+axis not in attrs]
                    if len(axes)<3:shadow_constraints+=function(output,shadow,maintainOffset=True,skip=axes or 'none')
                _bake(shadow,start,end,attrs);cmds.delete(shadow_constraints)
                frames=[start+j for j in range(int(end-start)+1)]
                if frames[-1]<end:frames.append(end)
                sampled={attr:[cmds.getAttr(shadow+'.'+attr,time=frame) for frame in frames] for attr in attrs}
                cmds.delete(shadow)
                for attr,samples in sampled.items():
                    if destination:cmds.animLayer(destination,e=True,attribute=node+'.'+attr)
                    else:_outside_guards(node,attr,start,end)
                    for frame,value in zip(frames,samples):
                        cmds.setKeyframe(node,attribute=attr,time=(frame,),value=value,**({'animLayer':destination} if destination else {}))
                result.changed.append(node);_link(meta,'controls',node,i)
            root_layer=cmds.animLayer(q=True,root=True)
            result.layers=sorted(set(cmds.ls(type='animLayer'))-before_layers-{root_layer})
            for layer in result.layers:
                for frame,value in ((start-.001,0),(start,1),(end,1),(end+.001,0)):
                    cmds.setKeyframe(layer,attribute='weight',time=(frame,),value=value)
                cmds.keyTangent(layer+'.weight',e=True,inTangentType='linear',outTangentType='step')
            if cycle:
                for node in result.changed:
                    for attr in editable[node]:
                        # Endpoints describe the same pose; outside motion remains intact.
                        values=cmds.getAttr(node+'.'+attr,time=start)
                        if attr.startswith('rotate'):
                            last=cmds.getAttr(node+'.'+attr,time=end);values+=round((last-values)/360.)*360.
                        owner=next((layer for layer in result.layers if node+'.'+attr in (cmds.animLayer(layer,q=True,attribute=True) or [])),None)
                        cmds.setKeyframe(node,attribute=attr,time=(end,),value=values,**({'animLayer':owner} if owner else {}))
            if selection_set and result.changed:
                node=cmds.sets(result.changed,name=':'+name+'_controlsSet');_link(meta,'selectionSet',node);result.selection_sets=[node]
            if keep_debug:
                result.debug_roots=[cmds.ls(root,long=True)[0]]
                for i,node in enumerate(outputs.values()):_link(meta,'results',node,i)
            else:cmds.delete(root)
            for i,node in enumerate(result.layers):_link(meta,'layers',node,i)
            cmds.addAttr(meta,longName='settings',dataType='string')
            import json
            cmds.setAttr(meta+'.settings',json.dumps(dict(start=start,end=end,softness=softness,amplitude=amplitude,
                translate=translate,skip_first=skip_first,hierarchy=hierarchy,wind=wind,wind_scale=wind_scale,
                wind_speed=wind_speed,cycle=cycle,seed=seed,adaptive_scale=adaptive_scale,
                requested_layer=on_layer,override_layer=use_layer,keep_debug=keep_debug,selection_set=selection_set)),type='string')
        finally:
            for layer,attrs in layer_state.items():
                for attr,value in attrs.items():
                    if cmds.objExists(layer):cmds.setAttr(layer+'.'+attr,value)
            cmds.currentTime(original_time,e=True)
    return result

def cleanup_overlap(nodes=None):
    cmds=commands();data=[]
    for node in resolve_nodes(nodes):
        candidates=[node]+(cmds.listConnections(node+'.message',source=False,destination=True,type='network') or [])
        for meta in candidates:
            if cmds.attributeQuery('ubikRigType',node=meta,exists=True) and cmds.getAttr(meta+'.ubikRigType')=='overlap-animation-v1':data.append(meta)
    data=list(dict.fromkeys(data))
    if not data:raise ValueError('请选择本工程的延迟跟随记录节点、控制器或调试总组。')
    result=OperationResult()
    with atomic_undo_group('清理延迟跟随调试节点'):
        for meta in data:
            if node_edit_reason(meta):raise ValueError('延迟跟随记录来自引用或已锁定。')
            for role in ('debugRoot','selectionSet'):
                if cmds.attributeQuery(role,node=meta,exists=True):
                    owned=_role(meta,role)
                    if owned:cmds.delete(owned);result.changed.extend(owned)
            cmds.delete(meta);result.changed.append(meta)
    return result
