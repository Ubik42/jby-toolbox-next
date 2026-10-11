"""Native movable-center and surface-projected soft modification rigs."""
import math
import re
from dataclasses import dataclass,field

from ..host.scene import atomic_undo_group,commands
from .attachments import surface_shape,attach_follicles
from .deformer_rigs import DeformerRigResult,_editable,_meta,_link,_mark,_role,_control
from .joints import positive,name_value


@dataclass
class SoftModResult(DeformerRigResult):
    center_controls:list[str]=field(default_factory=list)
    reference_controls:list[str]=field(default_factory=list)


def _radius(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:raise ValueError('影响半径应为零或大于零的有限数值。')


def _closest(shape,position):
    from maya.api import OpenMaya as om
    sel=om.MSelectionList();sel.add(shape);path=sel.getDagPath(0)
    if commands().nodeType(shape)=='mesh':point,normal,_=om.MFnMesh(path).getClosestPointAndNormal(om.MPoint(*position),om.MSpace.kWorld)
    else:
        fn=om.MFnNurbsSurface(path);point,u,v=fn.closestPoint(om.MPoint(*position),space=om.MSpace.kWorld);normal=fn.normal(u,v,om.MSpace.kWorld)
    if normal.length()<1e-8:raise ValueError('所选表面位置没有有效法线。')
    return (point.x,point.y,point.z),normal.normal()


def _rotation(normal,axis=(0,0,1)):
    from maya.api import OpenMaya as om
    euler=om.MVector(*axis).rotateTo(normal).asEulerRotation()
    return tuple(math.degrees(v) for v in (euler.x,euler.y,euler.z))


def _movable_plan(items):
    cmds=commands();items=cmds.ls(selection=True,long=True,flatten=True) if items is None else cmds.ls(items,long=True,flatten=True)
    if not items:raise ValueError('请选择一个多边形模型，或同一模型上的顶点、边或面。')
    shapes=list(dict.fromkeys(surface_shape(item.split('.',1)[0],('mesh',)) for item in items))
    if len(shapes)!=1:raise ValueError('独立中心软修改应使用同一模型上的选择。')
    shape=shapes[0];_editable(shape)
    if any('.' in item for item in items):
        if any(not re.fullmatch(r'.+\.(?:vtx|e|f)\[\d+\]',item) for item in items):raise ValueError('组件应为模型顶点、边或面。')
        vertices=cmds.ls(cmds.polyListComponentConversion(items,toVertex=True),long=True,flatten=True) or []
        points=[cmds.pointPosition(v,world=True) for v in dict.fromkeys(vertices)]
        if not points:raise ValueError('所选组件没有有效顶点。')
        position=tuple(sum(p[i] for p in points)/len(points) for i in range(3))
    else:
        if len(items)!=1:raise ValueError('请选择一个模型。')
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];position=cmds.xform(parent,query=True,worldSpace=True,translation=True)
    return shape,*_closest(shape,position)


def _color(control,index):
    cmds=commands()
    for shape in cmds.listRelatives(control,shapes=True,fullPath=True) or []:
        cmds.setAttr(shape+'.overrideEnabled',True);cmds.setAttr(shape+'.overrideColor',index)
        if cmds.attributeQuery('lineWidth',node=shape,exists=True):cmds.setAttr(shape+'.lineWidth',2)


def create_movable_softmod(radius=1.0,control_size=1.0,prefix='softMod',items=None):
    cmds=commands();_radius(radius);positive(control_size,'控制器大小');name_value(prefix)
    shape,position,normal=_movable_plan(items);result=SoftModResult()
    with atomic_undo_group('创建独立中心软修改'):
        root=cmds.createNode('transform',name=':'+prefix+'_group');name=root.rsplit('|',1)[-1]
        cmds.xform(root,worldSpace=True,translation=position,rotation=_rotation(normal))
        center=cmds.circle(name=':'+name+'_center',normal=(0,0,1),radius=2.5*control_size,constructionHistory=False)[0]
        center=cmds.parent(center,root,relative=True)[0]
        points=[(0,0,-2),(0,0,2),(0,0,0),(2,0,0),(-2,0,0),(0,0,0),(0,2,0),(0,-2,0)]
        control=cmds.curve(name=':'+name+'_move',degree=1,point=[tuple(v*control_size for v in p) for p in points]);control=cmds.parent(control,center,relative=True)[0]
        center=cmds.ls(center,long=True)[0];control=cmds.ls(control,long=True)[0]
        locator=cmds.createNode('locator',name=':'+name+'_centerLocator',parent=center);cmds.setAttr(locator+'.visibility',False)
        _color(center,6);_color(control,17)
        for attr,value in [('radius',radius),('scaleValue',1)]:cmds.addAttr(control,longName=attr,attributeType='double',minValue=0,defaultValue=value,keyable=True)
        softmod=cmds.softMod(shape,weightedNode=(control,control),name=':'+name+'_deformer')[0]
        cmds.connectAttr(control+'.parentInverseMatrix[0]',softmod+'.bindPreMatrix',force=True)
        cmds.connectAttr(shape+'.worldMatrix[0]',softmod+'.geomMatrix[0]',force=True)
        cmds.connectAttr(locator+'.worldPosition[0]',softmod+'.falloffCenter',force=True)
        multiply=cmds.createNode('multiplyDivide',name=':'+name+'_radius')
        cmds.connectAttr(control+'.radius',multiply+'.input1X');cmds.connectAttr(control+'.scaleValue',multiply+'.input2X');cmds.connectAttr(multiply+'.outputX',softmod+'.falloffRadius',force=True)
        meta=_meta(name,'softmod-movable-v1')
        for role,node in [('geometry',shape),('root',root),('control',control),('centerControl',center),('deformer',softmod),('centerLocator',locator),('radiusNetwork',multiply)]:_link(meta,role,node)
        for node in (control,center,softmod):_mark(node,meta)
        result.controls=[control];result.center_controls=[center];result.deformers=[softmod];result.groups=cmds.ls(root,long=True);result.metadata=[meta];result.changed=[control,center]
    return result


def _reference(shape,prefix):
    cmds=commands();found=[]
    for meta in cmds.listConnections(shape+'.message',source=False,destination=True,type='network') or []:
        if cmds.attributeQuery('ubikRigType',node=meta,exists=True) and cmds.getAttr(meta+'.ubikRigType')=='softmod-reference-v1':found.append(meta)
    found=list(dict.fromkeys(found))
    if len(found)>1:raise ValueError('模型对应多个软修改参考系统，请先整理重复系统。')
    if found:
        meta=found[0];return _role(meta,'reference')[0],_role(meta,'master')[0],meta
    root=cmds.createNode('transform',name=':'+prefix+'_referenceRoot')
    cmds.connectAttr(shape+'.worldMatrix[0]',root+'.offsetParentMatrix')
    master=cmds.spaceLocator(name=':'+prefix+'_referenceControl')[0];master=cmds.parent(master,root,relative=True)[0];master=cmds.ls(master,long=True)[0]
    geometry=cmds.createNode('transform',name=':'+prefix+'_referenceGeometry',parent=master)
    clone=cmds.duplicate(shape,returnRootsOnly=True)[0];cmds.delete(clone,constructionHistory=True)
    clone_shape=surface_shape(clone);reference=cmds.parent(clone_shape,geometry,shape=True,relative=True)[0];cmds.delete(clone)
    reference=cmds.ls(reference,long=True)[0];cmds.setAttr(geometry+'.visibility',False)
    meta=_meta(prefix+'_reference','softmod-reference-v1')
    for role,node in [('geometry',shape),('reference',reference),('master',master),('root',root)]:_link(meta,role,node)
    return reference,master,meta


def create_surface_softmods(geometries=None,radius=2.0,control_size=1.0,prefix='surfaceSoftMod',uv_set='',items=None):
    cmds=commands();_radius(radius);positive(control_size,'控制器大小');name_value(prefix)
    selected=cmds.ls(selection=True,long=True,flatten=True) if items is None else cmds.ls(items,long=True,flatten=True)
    if not selected:raise ValueError('请选择模型顶点或 NURBS 曲面控制点。')
    primary=surface_shape(selected[0].split('.',1)[0]);shapes=list(dict.fromkeys(surface_shape(n) for n in geometries)) if geometries else [primary]
    if shapes[0]!=primary:raise ValueError('所选组件应来自载入列表中的第一个模型。')
    for shape in shapes:_editable(shape)
    kind='vtx' if cmds.nodeType(primary)=='mesh' else 'cv';plans=[]
    for item in selected:
        if not re.fullmatch(r'.+\.'+kind+(r'\[\d+\]' if kind=='vtx' else r'\[\d+\]\[\d+\]'),item) or surface_shape(item.split('.',1)[0])!=primary:raise ValueError('请选择第一个模型的顶点或曲面控制点。')
        position=cmds.pointPosition(item,world=True);_,normal=_closest(primary,position)
        plans.append((item,position,normal))
    result=SoftModResult()
    with atomic_undo_group('创建表面投影软修改'):
        reference,master,refdata=_reference(primary,prefix)
        result.reference_controls=[master]
        from maya.api import OpenMaya as om
        sel=om.MSelectionList();sel.add(primary);inverse=sel.getDagPath(0).inclusiveMatrixInverse()
        for i,(item,position,normal) in enumerate(plans):
            root=cmds.createNode('transform',name=':'+prefix+'_controls');name=root.rsplit('|',1)[-1]+f'_{i}'
            hidden=cmds.createNode('transform',name=':'+name+'_hidden');cmds.setAttr(hidden+'.visibility',False)
            control,outer=_control(name,position,control_size,root);inner=cmds.listRelatives(control,parent=True,fullPath=True)[0]
            counter=cmds.createNode('multiplyDivide',name=':'+name+'_counter');cmds.setAttr(counter+'.input2',-1,-1,-1);cmds.connectAttr(control+'.translate',counter+'.input1');cmds.connectAttr(counter+'.output',inner+'.translate')
            follow=attach_follicles(primary,nodes=[outer],uv_set=uv_set);cmds.delete(follow.network[-1]);cmds.pointConstraint(follow.drivers[0],outer,maintainOffset=True);cmds.setAttr(follow.drivers[0]+'.visibility',False)
            cmds.addAttr(control,longName='influenceRadius',attributeType='double',minValue=0,defaultValue=radius,keyable=True)
            cmds.addAttr(control,longName='showCenterPivLoc',attributeType='bool',defaultValue=False,keyable=True)
            for axis in 'XYZ':cmds.addAttr(control,longName='centerPiv'+axis,attributeType='double',defaultValue=0,keyable=True)
            frame=cmds.createNode('transform',name=':'+name+'_centerFrame',parent=master);cmds.xform(frame,worldSpace=True,translation=position)
            cmds.delete(cmds.normalConstraint(reference,frame,aimVector=(1,0,0),upVector=(0,1,0),worldUpType='vector',worldUpVector=(0,1,0)))
            offset=cmds.createNode('transform',name=':'+name+'_centerOffset',parent=frame)
            center=cmds.spaceLocator(name=':'+name+'_centerControl')[0];center=cmds.parent(center,offset,relative=True)[0];center=cmds.ls(center,long=True)[0];locator=cmds.listRelatives(center,shapes=True,fullPath=True)[0]
            for axis in 'XYZ':cmds.connectAttr(control+'.centerPiv'+axis,offset+'.translate'+axis)
            cmds.connectAttr(control+'.showCenterPivLoc',center+'.visibility')
            for attr in ('rotate','scale'):
                for axis in 'XYZ':cmds.setAttr(center+'.'+attr+axis,lock=True,keyable=False)
            mesh=cmds.nodeType(reference)=='mesh';closest=cmds.createNode('closestPointOnMesh' if mesh else 'closestPointOnSurface',name=':'+name+'_projectedCenter')
            cmds.connectAttr(reference+('.outMesh' if mesh else '.worldSpace[0]'),closest+('.inMesh' if mesh else '.inputSurface'))
            if mesh:cmds.connectAttr(reference+'.worldMatrix[0]',closest+'.inputMatrix')
            cmds.connectAttr(locator+'.worldPosition[0]',closest+'.inPosition')
            pivot=cmds.createNode('vectorProduct',name=':'+name+'_bindPivot');cmds.setAttr(pivot+'.operation',4)
            point=om.MPoint(*position)*inverse;cmds.setAttr(pivot+'.input1',point.x,point.y,point.z);cmds.connectAttr(primary+'.worldMatrix[0]',pivot+'.matrix')
            meta=_meta(name,'softmod-surface-v1')
            for role,node in [('geometry',primary),('root',root),('hidden',hidden),('control',control),('centerControl',center),('referenceData',refdata),('projectedCenter',closest)]:_link(meta,role,node)
            handle=cmds.createNode('transform',name=':'+name+'_handle',parent=hidden)
            for attr in ('translate','rotate','scale'):cmds.connectAttr(control+'.'+attr,handle+'.'+attr)
            for attr in ('rotatePivot','scalePivot'):cmds.connectAttr(pivot+'.output',handle+'.'+attr)
            softmod=cmds.softMod(shapes,weightedNode=(handle,handle),falloffMode=1,falloffAroundSelection=False,name=':'+name+'_deformer')[0]
            from maya.api import OpenMayaAnim as oma
            selection=om.MSelectionList();selection.add(softmod);fn=oma.MFnGeometryFilter(selection.getDependNode(0))
            for j,shape in enumerate(shapes):
                selection.clear();selection.add(shape);index=fn.indexForOutputShape(selection.getDependNode(0))
                cmds.connectAttr(shape+'.worldMatrix[0]',softmod+f'.geomMatrix[{index}]',force=True);_link(meta,'geometries',shape,j)
            cmds.connectAttr(closest+'.position',softmod+'.falloffCenter',force=True);cmds.connectAttr(control+'.influenceRadius',softmod+'.falloffRadius',force=True)
            _link(meta,'deformer',softmod);_link(meta,'handle',handle);_mark(softmod,meta);result.deformers.append(softmod)
            for node in (control,center):_mark(node,meta)
            result.controls.append(control);result.center_controls.append(center);result.groups.extend(cmds.ls([root,hidden],long=True));result.metadata.append(meta)
        result.changed=result.controls+result.center_controls+result.reference_controls
    return result
