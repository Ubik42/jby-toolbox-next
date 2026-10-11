"""Native animation baking and sampled mesh-to-blendShape sequences."""
from dataclasses import dataclass,field
import math
from ..host.scene import commands,atomic_undo_group,resolve_nodes,node_edit_reason,OperationResult
from .attachments import surface_shape

@dataclass
class CaptureResult(OperationResult):
    created:list[str]=field(default_factory=list)
    message:str=''

def frame_range(playback,start,end,integer=False):
    cmds=commands()
    if playback:start,end=cmds.playbackOptions(q=True,minTime=True),cmds.playbackOptions(q=True,maxTime=True)
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (start,end)) or end<start:raise ValueError('起止时间需要是有限数值，结束时间需要大于或等于开始时间。')
    if integer and any(v!=int(v) for v in (start,end)):raise ValueError('逐帧形状转换需要整数起止帧。')
    return start,end

def bake_animation(playback=True,start=1.,end=24.,sample=1.,simulation=False,nodes=None):
    cmds=commands();start,end=frame_range(playback,start,end)
    if isinstance(sample,bool) or not isinstance(sample,(int,float)) or not math.isfinite(sample) or sample<=0:raise ValueError('采样间隔需要大于零。')
    objects=resolve_nodes(nodes);plugs=[]
    for node in objects:
        if cmds.nodeType(node) not in ('transform','joint') or node_edit_reason(node):raise ValueError('烘焙对象需要是可编辑的模型、控制器或骨骼。')
        attrs=cmds.listAttr(node,keyable=True,scalar=True,unlocked=True) or []
        for attr in attrs:
            plug=node+'.'+attr
            if cmds.getAttr(plug,type=True) not in ('double','float','doubleLinear','doubleAngle','long','short','byte','bool','enum'):continue
            if cmds.getAttr(plug,lock=True):continue
            plugs.append(plug)
    if not plugs:raise ValueError('所选对象没有可烘焙的数值属性。')
    before=cmds.currentTime(q=True)
    with atomic_undo_group('烘焙所选对象动画'):
        try:count=cmds.bakeResults(plugs,animation='objects',time=(start,end),sampleBy=sample,disableImplicitControl=False,preserveOutsideKeys=True,sparseAnimCurveBake=False,removeBakedAttributeFromLayer=False,bakeOnOverrideLayer=False,minimizeRotation=True,shape=False,simulation=simulation)
        finally:cmds.currentTime(before)
    return CaptureResult(changed=objects,message=f'工具已烘焙 {count} 个属性，时间范围为 {start:g} 到 {end:g}。')

def _topology(shape):
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(shape);fn=om.MFnMesh(selection.getDagPath(0));counts,indices=fn.getVertices()
    return fn.numVertices,tuple(counts),tuple(indices)

def _snapshot(shape,name):
    cmds=commands();parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];matrix=cmds.xform(parent,q=True,ws=True,matrix=True)
    copy=cmds.duplicate(parent,returnRootsOnly=True,name=':'+name)[0];copy=cmds.ls(copy,long=True)[0]
    cmds.lockNode(copy,lock=False)
    for attr in ('tx','ty','tz','rx','ry','rz','sx','sy','sz','shearXY','shearXZ','shearYZ','offsetParentMatrix','visibility'):cmds.setAttr(copy+'.'+attr,lock=False)
    cmds.delete(copy,constructionHistory=True)
    if cmds.listRelatives(copy,parent=True):copy=cmds.parent(copy,world=True)[0]
    cmds.setAttr(copy+'.offsetParentMatrix',*[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],type='matrix');cmds.xform(copy,ws=True,matrix=matrix)
    cmds.makeIdentity(copy,apply=True,t=True,r=True,s=True,normal=0);cmds.setAttr(copy+'.visibility',True)
    return cmds.ls(copy,long=True)[0]

def deformer_sequence(playback=True,start=1,end=24,hide_source=True,repeats=0,nodes=None):
    cmds=commands();start,end=frame_range(playback,start,end,integer=True)
    if type(repeats) is not int or not 0<=repeats<=100:raise ValueError('重复次数需要是 0 到 100 的整数。')
    frames=list(range(int(start),int(end)+1));shapes=list(dict.fromkeys(surface_shape(n,('mesh',)) for n in resolve_nodes(nodes)));parents=[]
    for shape in shapes:
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];parents.append(parent)
        if cmds.listRelatives(parent,children=True,type='transform') or len(cmds.listRelatives(parent,shapes=True,noIntermediate=True) or [])!=1:raise ValueError('逐帧转换要求每个对象只有一个模型形状，并且没有子对象。')
        if hide_source and (node_edit_reason(parent) or not cmds.getAttr(parent+'.visibility',settable=True)):raise ValueError('来源显示属性无法修改。用户可以关闭隐藏来源选项。')
    before=cmds.currentTime(q=True);result=CaptureResult()
    with atomic_undo_group('变形模型转逐帧形状动画'):
        try:
            for shape,parent in zip(shapes,parents):
                cmds.currentTime(start);topology=_topology(shape);name=parent.rsplit('|',1)[-1].replace(':','_');base=_snapshot(shape,name+'_Baked');blend=cmds.blendShape(base,name=':'+name+'_BakedBlend',origin='local')[0]
                for index,frame in enumerate(frames):
                    cmds.currentTime(frame)
                    if _topology(shape)!=topology:raise ValueError(f'来源模型在第 {frame} 帧改变了顶点或面连接，工具无法建立形状序列。')
                    target=_snapshot(shape,name+'_frame');cmds.blendShape(blend,e=True,target=(base,index,target,1.));cmds.aliasAttr('frame_'+('n'+str(-frame) if frame<0 else str(frame)),blend+f'.weight[{index}]');cmds.delete(target)
                    times={frames[0],frames[-1],frame}
                    if index:times.add(frame-1)
                    if index<len(frames)-1:times.add(frame+1)
                    for repeat in range(repeats+1):
                        for time in sorted(times):cmds.setKeyframe(blend,attribute=f'weight[{index}]',time=time+repeat*len(frames),value=1. if time==frame else 0.,inTangentType='linear',outTangentType='linear')
                if hide_source:cmds.setAttr(parent+'.visibility',False)
                result.changed.append(base);result.created.extend((base,blend))
        finally:cmds.currentTime(before)
    result.message=f'工具已转换 {len(shapes)} 个模型，每个模型包含 {len(frames)} 个形状帧。'
    return result
