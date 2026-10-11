"""Movable division guides and native mesh/surface blend targets."""
import json,math
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .deformer_rigs import _editable,_meta,_link,_role
from .joints import positive,name_value

@dataclass
class DivisionResult(OperationResult):
    metadata:list[str]=field(default_factory=list)
    guides:list[str]=field(default_factory=list)
    controls:list[str]=field(default_factory=list)
    targets:list[str]=field(default_factory=list)
    deformers:list[str]=field(default_factory=list)
    weights:list[str]=field(default_factory=list)

def _geometry(node):
    cmds=commands();node=resolve_nodes([node])[0]
    if cmds.nodeType(node) not in ('mesh','nurbsSurface'):
        shapes=[s for s in cmds.listRelatives(node,shapes=True,fullPath=True) or [] if cmds.nodeType(s) in ('mesh','nurbsSurface') and not cmds.getAttr(s+'.intermediateObject')]
        if len(shapes)!=1:raise ValueError('请选择只有一个有效多边形模型或 NURBS 曲面的对象。')
        node=shapes[0]
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(node);path=selection.getDagPath(0)
    if len(om.MDagPath.getAllPathsTo(path.node()))!=1:raise ValueError('请使用独立模型，模型实例不适合目标拆分。')
    if cmds.nodeType(node)=='mesh':
        fn=om.MFnMesh(path);counts,indices=fn.getVertices();topology=['mesh',fn.numVertices,list(counts),list(indices)]
        components=[f'.vtx[{i}]' for i in range(fn.numVertices)];points=fn.getPoints(om.MSpace.kObject)
    else:
        fn=om.MFnNurbsSurface(path)
        if fn.formInU!=om.MFnNurbsSurface.kOpen or fn.formInV!=om.MFnNurbsSurface.kOpen:raise ValueError('目标拆分支持两个方向均开放的 NURBS 曲面。')
        topology=['nurbsSurface',fn.numCVsInU,fn.numCVsInV,fn.degreeInU,fn.degreeInV,list(fn.knotsInU()),list(fn.knotsInV())]
        components=[f'.cv[{u}][{v}]' for u in range(fn.numCVsInU) for v in range(fn.numCVsInV)]
        points=fn.cvPositions(om.MSpace.kObject)
    return node,topology,components,[(p.x,p.y,p.z) for p in points]

def _parents(shape):return commands().listRelatives(shape,parent=True,fullPath=True)[0]

def _pair(base,target):
    cmds=commands()
    if not target:
        selected=resolve_nodes()
        if len(selected)!=1:raise ValueError('请选择一个目标模型，或载入目标模型。')
        target=selected[0]
    target_data=_geometry(target)
    if not base:
        candidates=[s for s in cmds.listRelatives(_parents(target_data[0]),shapes=True,fullPath=True) or [] if cmds.nodeType(s)==cmds.nodeType(target_data[0]) and cmds.getAttr(s+'.intermediateObject')]
        if len(candidates)!=1:raise ValueError('目标没有唯一的原始形状，请载入基础模型。')
        base=candidates[0]
    base_data=_geometry(base)
    if base_data[0]==target_data[0] or base_data[1]!=target_data[1]:raise ValueError('基础与目标应为不同形状，且顶点编号和连接关系应相同。')
    return base_data,target_data

def create_division_guides(base='',target='',divisions=2,axis='X',tolerance=.001,prefix='blendDivision'):
    cmds=commands();name_value(prefix);positive(tolerance,'改动容差')
    if type(divisions)!=int or not 2<=divisions<=20:raise ValueError('分区数量应为 2 到 20 的整数。')
    if axis not in ('X','Y','Z'):raise ValueError('分割轴应为 X、Y 或 Z。')
    b,t=_pair(base,target);_editable(t[0]);a='XYZ'.index(axis);changed=[p for p,q in zip(t[3],b[3]) if max(abs(u-v) for u,v in zip(p,q))>tolerance]
    if not changed:raise ValueError('目标与基础模型没有超过容差的形态差异。')
    low=[min(p[i] for p in changed) for i in range(3)];high=[max(p[i] for p in changed) for i in range(3)]
    if high[a]-low[a]<=tolerance:raise ValueError('改动区域在分割轴上过窄，请选择其他轴或扩大目标改动范围。')
    result=DivisionResult()
    with atomic_undo_group('创建目标分割平面'):
        meta=_meta(prefix,'blend-division-v1');_link(meta,'base',b[0]);_link(meta,'target',t[0]);cmds.addAttr(meta,longName='settings',dataType='string')
        cmds.setAttr(meta+'.settings',json.dumps(dict(axis=axis,topology=b[1],prefix=prefix,divisions=divisions)),type='string')
        root=cmds.group(empty=True,name=':'+prefix+'_guides');root=cmds.parent(root,_parents(t[0]),relative=True)[0];_link(meta,'guideRoot',root)
        for attr in ('tx','ty','tz','rx','ry','rz','sx','sy','sz'):cmds.setAttr(root+'.'+attr,lock=True,keyable=False)
        other=[i for i in range(3) if i!=a]
        for i in range(divisions):
            p=[(u+v)/2 for u,v in zip(low,high)];p[a]=low[a]+(high[a]-low[a])*i/(divisions-1)
            # Curves remain visible when the changed region is a flat ribbon.
            r=[max((high[j]-low[j])*.55,.05) for j in other];corners=[]
            for signs in [(-1,-1),(1,-1),(1,1),(-1,1),(-1,-1)]:
                q=[0.,0.,0.]
                for j,sign,size in zip(other,signs,r):q[j]=sign*size
                corners.append(q)
            guide=cmds.curve(degree=1,point=corners,name=':'+prefix+f'_plane{i+1}');guide=cmds.parent(guide,root,relative=True)[0];cmds.setAttr(guide+'.translate',*p)
            for attr in ['rx','ry','rz','sx','sy','sz','v']+['t'+'xyz'[j] for j in other]:cmds.setAttr(guide+'.'+attr,lock=True,keyable=False)
            _link(meta,'guides',guide,i);result.guides.append(cmds.ls(guide,long=True)[0])
        result.metadata=[meta];result.changed=result.guides[:]+[meta]
    return result

def _record(record):
    cmds=commands()
    if record:
        selected=resolve_nodes([record]);node=selected[0]
        if cmds.nodeType(node)=='network':candidates=[node]
        else:
            candidates=[]
            for n in [node]+(cmds.listRelatives(node,shapes=True,fullPath=True) or []):candidates+=cmds.listConnections(n+'.message',s=False,d=True,type='network') or []
    else:
        selected=cmds.ls(sl=True,long=True) or [];candidates=[]
        for node in selected:
            if cmds.nodeType(node)=='network':candidates.append(node)
            else:
                for n in [node]+(cmds.listRelatives(node,shapes=True,fullPath=True) or []):candidates+=cmds.listConnections(n+'.message',s=False,d=True,type='network') or []
        if not candidates:candidates=cmds.ls(type='network') or []
    candidates=list(dict.fromkeys(n for n in candidates if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='blend-division-v1'))
    if len(candidates)!=1:raise ValueError('请载入或选择一组目标分割记录。')
    meta=candidates[0]
    if node_edit_reason(meta):raise ValueError('分割记录来自引用或已锁定。')
    return meta,json.loads(cmds.getAttr(meta+'.settings'))

def region_weights(position,centers):
    weights=[]
    for i,center in enumerate(centers):
        if position==center:w=1.
        elif position<center:
            if i==0:w=1.
            elif position<=centers[i-1]:w=0.
            else:
                t=(position-centers[i-1])/(center-centers[i-1]);w=t*t*(3-2*t)
        else:
            if i==len(centers)-1:w=1.
            elif position>=centers[i+1]:w=0.
            else:
                t=(position-center)/(centers[i+1]-center);w=1-t*t*(3-2*t)
        weights.append(w)
    return weights

def _duplicate(shape,name):
    cmds=commands();node=cmds.duplicate(shape,name=':'+name)[0];node=cmds.ls(node,long=True)[0]
    # Maya duplicates a shape beneath a new transform, including intermediate shapes.
    output=_geometry(node)[0] if not cmds.getAttr((cmds.listRelatives(node,shapes=True,fullPath=True) or [node])[0]+'.intermediateObject') else (cmds.listRelatives(node,shapes=True,fullPath=True) or [node])[0]
    cmds.setAttr(output+'.intermediateObject',False);cmds.delete(node,constructionHistory=True)
    return node,_geometry(node)

def _controller_output(control,positive_direction):
    cmds=commands();attr='Pos_Y' if positive_direction else 'Neg_Y'
    if cmds.attributeQuery(attr,node=control,exists=True):return control+'.'+attr
    clamp=cmds.createNode('clamp',name=':'+control.rsplit('|',1)[-1]+'_divisionClamp');cmds.setAttr(clamp+'.minR',0 if positive_direction else -1);cmds.setAttr(clamp+'.maxR',1 if positive_direction else 0);cmds.connectAttr(control+'.translateY',clamp+'.inputR')
    output=clamp+'.outputR'
    if not positive_direction:
        multiply=cmds.createNode('multDoubleLinear',name=':'+control.rsplit('|',1)[-1]+'_divisionNegative');cmds.setAttr(multiply+'.input2',-1);cmds.connectAttr(output,multiply+'.input1');output=multiply+'.output'
    cmds.addAttr(control,longName=attr,attributeType='double');cmds.connectAttr(output,control+'.'+attr);return control+'.'+attr

def build_divided_targets(record='',destination='',blendshape='',controllers=None,create_controls=True,style='slider',positive_direction=True,keep_targets=False):
    cmds=commands();meta,data=_record(record);base=_role(meta,'base');target=_role(meta,'target');guides=_role(meta,'guides')
    if len(base)!=1 or len(target)!=1 or len(guides)!=data['divisions']:raise ValueError('分割基础、目标或平面已丢失。')
    b,t=_pair(base[0],target[0]);a='XYZ'.index(data['axis'])
    if b[1]!=data['topology']:raise ValueError('基础或目标的连接关系已改变，请重新创建分割平面。')
    guides=[_role_at(meta,'guides',i) for i in range(data['divisions'])];centers=[cmds.getAttr(n+'.translate'+'XYZ'[a]) for n in guides]
    if any(not math.isfinite(v) for v in centers) or any(y-x<1e-7 for x,y in zip(centers,centers[1:])):raise ValueError('分割平面应按原顺序排列，且位置应有间距。')
    destination=_geometry(destination or _parents(base[0]))[0]
    if _geometry(destination)[1]!=b[1]:raise ValueError('接收模型与基础模型的顶点编号和连接关系应相同。')
    _editable(destination)
    if style not in ('slider','circle'):raise ValueError('控制器样式应为滑杆或圆环。')
    controllers=resolve_nodes(controllers) if controllers else []
    if controllers and len(controllers)!=len(centers):raise ValueError('现有控制器数量应与分区数量相同。')
    for control in controllers:
        if cmds.nodeType(control)!='transform' or node_edit_reason(control) or not cmds.getAttr(control+'.translateY',settable=True):raise ValueError('现有控制器应为可编辑的变换节点，且 Y 平移可以修改。')
    destination_transform=_parents(destination);index=0
    if blendshape:
        blendshape=resolve_nodes([blendshape])[0]
        if cmds.nodeType(blendshape)!='blendShape' or node_edit_reason(blendshape):raise ValueError('请使用可编辑的混合变形节点。')
        geometry=cmds.blendShape(blendshape,q=True,geometry=True) or []
        if destination_transform not in [_parents(_geometry(n)[0]) for n in geometry]:raise ValueError('混合变形节点没有作用于指定接收模型。')
        index=max(cmds.getAttr(blendshape+'.weight',multiIndices=True) or [-1])+1
    result=DivisionResult(metadata=[meta]);prefix=data['prefix'];plans=[[] for _ in centers]
    for bp,tp in zip(b[3],t[3]):
        for i,w in enumerate(region_weights(tp[a],centers)):plans[i].append(tuple(u+(v-u)*w for u,v in zip(bp,tp)))
    with atomic_undo_group('生成局部混合变形目标'):
        if not blendshape:blendshape=cmds.blendShape(destination,name=':'+prefix+'_blendShape',origin='local')[0]
        result.deformers=[blendshape]
        controls_root=cmds.group(empty=True,name=':'+prefix+'_controls') if create_controls and not controllers else None
        for i,points in enumerate(plans):
            node,g=_duplicate(b[0],prefix+f'_target{i+1}')
            for component,p in zip(g[2],points):cmds.xform(g[0]+component,objectSpace=True,translation=p)
            weight=blendshape+f'.weight[{index+i}]';cmds.blendShape(blendshape,e=True,target=(destination,index+i,g[0],1.),topologyCheck=True)
            alias=prefix.replace(':','_')+f'_part{index+i+1}';cmds.aliasAttr(alias,weight);cmds.setAttr(weight,0);result.weights.append(weight)
            if create_controls or controllers:
                if controllers:control=controllers[i]
                else:
                    control=cmds.circle(name=':'+prefix+f'_control{i+1}',normal=(0,0,1),radius=.15,constructionHistory=False)[0]
                    group=cmds.group(control,name=':'+prefix+f'_control{i+1}_group');group=cmds.parent(group,controls_root,relative=True)[0];cmds.setAttr(group+'.translateX',(i+1)*.5);control=cmds.listRelatives(group,children=True,fullPath=True,type='transform')[0]
                    for attr in ('tx','tz','rx','ry','rz','sx','sy','sz','v'):cmds.setAttr(control+'.'+attr,lock=True,keyable=False)
                    if style=='slider':
                        curve=cmds.curve(degree=1,point=[(0,0,0),(0,1 if positive_direction else -1,0)],name=':'+prefix+f'_range{i+1}');cmds.setAttr(curve+'.template',True);curve=cmds.parent(curve,group,relative=True)[0]
                        cmds.addAttr(control,longName='divisionRange',attributeType='message');cmds.connectAttr(curve+'.message',control+'.divisionRange')
                output=_controller_output(control,positive_direction);limits=cmds.transformLimits(control,q=True,translationY=True);enabled=cmds.transformLimits(control,q=True,enableTranslationY=True)
                # Preserve the other direction when reusing a slider for a second target.
                bounds=(limits[0] if controllers and enabled[0] else 0,1) if positive_direction else (-1,limits[1] if controllers and enabled[1] else 0)
                cmds.transformLimits(control,translationY=bounds,enableTranslationY=(True,True));cmds.connectAttr(output,weight);result.controls.append(control)
                if cmds.attributeQuery('divisionRange',node=control,exists=True):
                    for curve in cmds.listConnections(control+'.divisionRange',s=True,d=False) or []:
                        cmds.xform(curve+'.cv[0]',objectSpace=True,translation=(0,bounds[0],0));cmds.xform(curve+'.cv[1]',objectSpace=True,translation=(0,bounds[1],0))
            if keep_targets:
                cmds.setAttr(node+'.visibility',False);result.targets.append(node)
            else:cmds.delete(node)
        root=_role(meta,'guideRoot')
        if root:cmds.delete(root)
        cmds.delete(meta);result.metadata=[];result.changed=result.weights[:]+result.controls+result.targets
    return result

def _role_at(meta,role,index):
    nodes=commands().listConnections(meta+f'.{role}[{index}]',s=True,d=False) or []
    if len(nodes)!=1:raise ValueError('分割平面已丢失，请重新创建分割记录。')
    return commands().ls(nodes[0],long=True)[0]
