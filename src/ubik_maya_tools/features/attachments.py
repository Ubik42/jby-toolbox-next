"""Live surface attachment networks, built entirely with undoable commands."""
import math
import re
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .joints import name_value, positive


@dataclass
class AttachmentResult(OperationResult):
    drivers: list[str] = field(default_factory=list)
    network: list[str] = field(default_factory=list)


def surface_shape(node, allowed=('mesh','nurbsSurface')):
    cmds=commands()
    node=resolve_nodes([node])[0]
    shapes=[node] if cmds.nodeType(node) in allowed else cmds.listRelatives(node,shapes=True,noIntermediate=True,fullPath=True) or []
    shapes=[s for s in shapes if cmds.nodeType(s) in allowed]
    if len(shapes)!=1:
        raise ValueError('来源应包含恰好一个有效模型或曲面 shape。')
    shape=shapes[0]
    from maya.api import OpenMaya as om
    selection=om.MSelectionList(); selection.add(shape)
    paths=om.MDagPath.getAllPathsTo(selection.getDagPath(0).node())
    if len(paths)!=1:
        raise ValueError('附着来源具有多个实例路径，请使用独立模型。')
    return shape


def components(items=None, kind='e'):
    cmds=commands()
    items=cmds.ls(selection=True,long=True,flatten=True) if items is None else items
    if isinstance(items,str): items=[items]
    expanded=cmds.ls(items or [],long=True,flatten=True) or []
    if not expanded or any(not re.fullmatch(r'.+\.'+kind+r'\[\d+\]',n) for n in expanded):
        raise ValueError('请选择模型边。' if kind=='e' else '请选择模型顶点。')
    result=[]
    for component in dict.fromkeys(expanded):
        node,index=component.split('.'+kind+'[',1)
        shape=surface_shape(node,('mesh',))
        index=int(index[:-1])
        count=cmds.polyEvaluate(shape,edge=True) if kind=='e' else cmds.polyEvaluate(shape,vertex=True)
        if index>=count: raise ValueError('模型组件索引超出范围。')
        result.append((shape,index))
    return result


def _frame(posi,name):
    """Orthonormal rows: Y=normal, Z=surface V tangent, X=Y cross Z."""
    cmds=commands()
    x=cmds.createNode('vectorProduct',name=':'+name+'_crossX')
    z=cmds.createNode('vectorProduct',name=':'+name+'_crossZ')
    for node in (x,z):
        cmds.setAttr(node+'.operation',2); cmds.setAttr(node+'.normalizeOutput',1)
    cmds.connectAttr(posi+'.normalizedNormal',x+'.input1')
    cmds.connectAttr(posi+'.normalizedTangentV',x+'.input2')
    cmds.connectAttr(x+'.output',z+'.input1'); cmds.connectAttr(posi+'.normalizedNormal',z+'.input2')
    frame=cmds.createNode('fourByFourMatrix',name=':'+name+'_frame')
    for row,plug in enumerate((x+'.output',posi+'.normalizedNormal',z+'.output',posi+'.position')):
        for col,axis in enumerate('XYZ'):
            cmds.connectAttr(plug+axis,frame+f'.in{row}{col}')
    decompose=cmds.createNode('decomposeMatrix',name=':'+name+'_decompose')
    cmds.connectAttr(frame+'.output',decompose+'.inputMatrix')
    locator=cmds.spaceLocator(name=':'+name)[0]
    cmds.setAttr(locator+'.inheritsTransform',False)
    cmds.connectAttr(decompose+'.outputTranslate',locator+'.translate')
    cmds.connectAttr(decompose+'.outputRotate',locator+'.rotate')
    return locator,[x,z,frame,decompose]


def create_rivet(u=0.5,v=0.5,name='rivet',items=None):
    """Accept two polygon edges, or one NURBS .uv[u][v] surface point."""
    cmds=commands(); name_value(name)
    if any(not isinstance(x,(float,int)) or isinstance(x,bool) or not math.isfinite(x) or not 0<=x<=1 for x in (u,v)):
        raise ValueError('边附着的 U、V 比例应位于 0 到 1。')
    selection=cmds.ls(selection=True,long=True,flatten=True) if items is None else items
    if isinstance(selection,str): selection=[selection]
    selection=cmds.ls(selection or [],long=True,flatten=True) or []
    surface_point=None
    if len(selection)==1:
        surface_point=re.fullmatch(r'(.+)\.uv\[([-+\d.eE]+)\]\[([-+\d.eE]+)\]',selection[0])
    if surface_point:
        shape=surface_shape(surface_point[1],('nurbsSurface',))
        a,b=float(surface_point[2]),float(surface_point[3])
        ru=cmds.getAttr(shape+'.minMaxRangeU')[0]; rv=cmds.getAttr(shape+'.minMaxRangeV')[0]
        if not ru[0]<=a<=ru[1] or not rv[0]<=b<=rv[1]: raise ValueError('曲面点参数超出范围。')
        edges=None
    else:
        edges=components(selection,'e')
        if len(edges)!=2 or edges[0][0]!=edges[1][0] or edges[0][1]==edges[1][1]:
            raise ValueError('请选择同一模型上的两条不同边，或一个曲面参数点。')
        shape=edges[0][0]
    result=AttachmentResult()
    with atomic_undo_group('创建 Rivet 附着'):
        posi=cmds.createNode('pointOnSurfaceInfo',name=':'+name+'_surfacePoint')
        result.network.append(posi)
        if edges:
            curves=[]
            for _,index in edges:
                edge=cmds.createNode('curveFromMeshEdge',name=':'+name+'_edgeCurve')
                cmds.setAttr(edge+'.edgeIndex[0]',index)
                cmds.connectAttr(shape+'.worldMesh[0]',edge+'.inputMesh')
                curves.append(edge)
            loft=cmds.createNode('loft',name=':'+name+'_loft')
            cmds.setAttr(loft+'.uniform',True); cmds.setAttr(loft+'.reverseSurfaceNormals',True)
            for i,curve in enumerate(curves): cmds.connectAttr(curve+'.outputCurve',loft+f'.inputCurve[{i}]')
            cmds.connectAttr(loft+'.outputSurface',posi+'.inputSurface')
            cmds.setAttr(posi+'.turnOnPercentage',True)
            a,b=u,v
            result.network.extend(curves+[loft])
        else:
            cmds.connectAttr(shape+'.worldSpace[0]',posi+'.inputSurface')
        cmds.setAttr(posi+'.parameterU',a); cmds.setAttr(posi+'.parameterV',b)
        normal=cmds.getAttr(posi+'.normalizedNormal')[0]
        tangent=cmds.getAttr(posi+'.normalizedTangentV')[0]
        if sum(x*x for x in normal)<1e-10 or sum(x*x for x in tangent)<1e-10:
            raise ValueError('附着曲面在该位置退化，请选择其他边或参数点。')
        locator,network=_frame(posi,name)
        result.network.extend(network); result.changed=cmds.ls(locator,long=True); result.drivers=result.changed[:]
    return result


def tracking_joints(radius=1.0,prefix='track_joint',items=None,uv_set=''):
    """Create one grouped joint and pointOnPolyConstraint per selected vertex."""
    cmds=commands(); positive(radius,'关节半径'); name_value(prefix)
    plans=[]
    for shape,index in components(items,'vtx'):
        sets=cmds.polyUVSet(shape,query=True,allUVSets=True) or []
        chosen=uv_set or (cmds.polyUVSet(shape,query=True,currentUVSet=True) or [''])[0]
        if chosen not in sets: raise ValueError(f'模型没有所需 UV 集：{shape}')
        from maya.api import OpenMaya as om
        sel=om.MSelectionList(); sel.add(shape); path=sel.getDagPath(0)
        it=om.MItMeshVertex(path); it.setIndex(index)
        us,vs,_=it.getUVs(chosen)
        coordinates=set(zip(us,vs))
        if len(coordinates)!=1: raise ValueError(f'顶点缺少 UV 或位于多组 UV 接缝，请选择其他点：{shape}.vtx[{index}]')
        plans.append((shape,index,chosen,next(iter(coordinates))))
    result=AttachmentResult()
    with atomic_undo_group('创建表面跟踪骨骼'):
        for i,(shape,index,chosen,(u,v)) in enumerate(plans):
            name=prefix+'_'+str(i+1).zfill(2)
            group=cmds.createNode('transform',name=':'+name+'_offset')
            joint=cmds.createNode('joint',name=':'+name,parent=group)
            cmds.setAttr(joint+'.radius',radius)
            parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
            constraint=cmds.pointOnPolyConstraint(parent,group,maintainOffset=False,name=':'+name+'_surfaceConstraint')[0]
            cmds.setAttr(constraint+'.target[0].targetUVSetName',chosen,type='string')
            for axis,value in [('U',u),('V',v)]:
                plug=constraint+'.target[0].target'+axis
                incoming=cmds.listConnections(plug,source=True,destination=False,plugs=True) or []
                # The native command creates editable UV attributes on our group.
                cmds.setAttr(incoming[0] if incoming else plug,value)
            expected=cmds.pointPosition(shape+f'.vtx[{index}]',world=True)
            actual=cmds.xform(group,query=True,worldSpace=True,translation=True)
            if math.dist(expected,actual)>1e-4:
                raise ValueError('UV 附着位置与所选顶点不一致，请检查重叠 UV。')
            result.changed.extend(cmds.ls(joint,long=True)); result.drivers.extend(cmds.ls(group,long=True)); result.network.append(constraint)
    return result


def attach_follicles(source,keep_position=True,nodes=None,uv_set=''):
    """Attach target transforms to nearest mesh or NURBS surface locations."""
    cmds=commands(); shape=surface_shape(source); targets=resolve_nodes(nodes)
    source_parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    history=set(cmds.ls(cmds.listHistory(shape) or [],long=True) or [])
    for target in targets:
        if cmds.nodeType(target) not in {'transform','joint'} or node_edit_reason(target):
            raise ValueError(f'目标应为可编辑的 transform 或 joint：{target}')
        if target in history or source_parent==target or source_parent.startswith(target+'|'):
            raise ValueError('目标已经影响来源模型，附着将产生依赖循环。')
        for attr in ('translateX','translateY','translateZ','rotateX','rotateY','rotateZ','offsetParentMatrix'):
            if cmds.getAttr(target+'.'+attr,lock=True) or cmds.listConnections(target+'.'+attr,source=True,destination=False):
                raise ValueError(f'目标已有变换输入或锁定：{target}.{attr}')
    mesh=cmds.nodeType(shape)=='mesh'
    if mesh:
        chosen=uv_set or (cmds.polyUVSet(shape,query=True,currentUVSet=True) or [''])[0]
        if chosen not in (cmds.polyUVSet(shape,query=True,allUVSets=True) or []): raise ValueError('来源模型没有所需 UV 集。')
    result=AttachmentResult()
    with atomic_undo_group('创建毛囊附着'):
        for target in targets:
            name=target.rsplit('|',1)[-1]+'_attachment'
            closest=cmds.createNode('closestPointOnMesh' if mesh else 'closestPointOnSurface',name=':'+name+'_closest')
            try:
                cmds.connectAttr(shape+('.worldMesh[0]' if mesh else '.worldSpace[0]'),closest+('.inMesh' if mesh else '.inputSurface'))
                if mesh:
                    if cmds.objExists(closest+'.uvSetName'): cmds.setAttr(closest+'.uvSetName',chosen,type='string')
                    # API uses the requested UV set, including sets other than map1.
                    from maya.api import OpenMaya as om
                    selection=om.MSelectionList(); selection.add(shape)
                    fn=om.MFnMesh(selection.getDagPath(0))
                    p=cmds.xform(target,query=True,worldSpace=True,translation=True)
                    uv=fn.getUVAtPoint(om.MPoint(*p),om.MSpace.kWorld,chosen)
                    u,v=uv[0],uv[1]
                    closest_point=fn.getClosestPoint(om.MPoint(*p),om.MSpace.kWorld)[0]
                else:
                    cmds.setAttr(closest+'.inPosition',*cmds.xform(target,query=True,worldSpace=True,translation=True))
                    u=cmds.getAttr(closest+'.parameterU'); v=cmds.getAttr(closest+'.parameterV')
                    ru=cmds.getAttr(shape+'.minMaxRangeU')[0]; rv=cmds.getAttr(shape+'.minMaxRangeV')[0]
                    u=(u-ru[0])/(ru[1]-ru[0]); v=(v-rv[0])/(rv[1]-rv[0])
            finally:
                cmds.delete(closest)
            transform=cmds.createNode('transform',name=':'+name)
            follicle=cmds.createNode('follicle',name=':'+name+'Shape',parent=transform)
            cmds.setAttr(transform+'.inheritsTransform',False)
            cmds.connectAttr(shape+('.outMesh' if mesh else '.local'),follicle+('.inputMesh' if mesh else '.inputSurface'))
            cmds.connectAttr(shape+'.worldMatrix[0]',follicle+'.inputWorldMatrix')
            if mesh: cmds.setAttr(follicle+'.mapSetName',chosen,type='string')
            cmds.setAttr(follicle+'.parameterU',u); cmds.setAttr(follicle+'.parameterV',v)
            cmds.connectAttr(follicle+'.outTranslate',transform+'.translate'); cmds.connectAttr(follicle+'.outRotate',transform+'.rotate')
            if mesh and not cmds.getAttr(follicle+'.validUv'): raise ValueError('毛囊无法在该 UV 位置求出有效附着点。')
            if mesh and math.dist(cmds.getAttr(follicle+'.outTranslate')[0],[closest_point.x,closest_point.y,closest_point.z])>1e-4:
                raise ValueError('UV 附着位置与最近表面点不一致，请检查重叠 UV。')
            if not keep_position:
                cmds.xform(target,worldSpace=True,translation=cmds.getAttr(follicle+'.outTranslate')[0])
            constraint=cmds.parentConstraint(transform,target,maintainOffset=True,name=':'+name+'_constraint')[0]
            result.changed.append(target); result.drivers.extend(cmds.ls(transform,long=True)); result.network.extend([follicle,constraint])
    return result
