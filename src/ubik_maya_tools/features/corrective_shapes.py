"""Maya-native pre-skin corrective inversion with recorded poses and SDKs."""
import json,math,re,sys
from pathlib import Path
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,node_edit_reason,atomic_undo_group,OperationResult
from .target_symmetry import _mesh,_points,_topology
from .blend_divider import _duplicate
from .deformer_rigs import _editable,_meta,_link,_role
from .skinning import skin_cluster
from .joints import name_value

@dataclass
class CorrectiveResult(OperationResult):
    metadata:list[str]=field(default_factory=list)
    targets:list[str]=field(default_factory=list)
    weights:list[str]=field(default_factory=list)
    max_error:float=0.

def _parent(shape):return commands().listRelatives(shape,parent=True,fullPath=True)[0]
def _joint(node):
    node=resolve_nodes([node])[0]
    if commands().nodeType(node)!='joint':raise ValueError('驱动对象应为关节。')
    return node
def _matrices(skin):
    cmds=commands();return [list(cmds.getAttr(skin+f'.matrix[{i}]')) for i in cmds.getAttr(skin+'.matrix',multiIndices=True) or []]
def _same(a,b,tolerance=1e-5):return len(a)==len(b) and all(max(abs(x-y) for x,y in zip(p,q))<=tolerance for p,q in zip(a,b))

def create_sculpt_duplicate(mesh='',driver='',controller='',hide_original=True,prefix='corrective'):
    cmds=commands();name_value(prefix)
    if not mesh:
        selected=resolve_nodes()
        if len(selected)!=1:raise ValueError('请选择一个蒙皮模型，或载入角色模型。')
        mesh=selected[0]
    shape=_mesh(mesh)[0];_editable(shape);skin=skin_cluster(shape);driver=_joint(driver)
    if controller:
        controller=resolve_nodes([controller])[0]
        if cmds.nodeType(controller)!='transform':raise ValueError('FK 控制器应为变换节点。')
    parent=_parent(shape)
    if hide_original and not cmds.getAttr(parent+'.visibility',settable=True):raise ValueError('角色模型的显示属性已锁定或有输入连接，请关闭隐藏角色选项。')
    data=dict(topology=_topology(shape),points=_points(shape,'object'),matrices=_matrices(skin),rotation=list(cmds.getAttr(driver+'.rotate')[0]),controller_rotation=list(cmds.getAttr(controller+'.rotate')[0]) if controller else None,visibility=cmds.getAttr(parent+'.visibility'),hide_original=hide_original,prefix=prefix)
    with atomic_undo_group('复制蒙皮雕刻模型'):
        sculpt,g=_duplicate(shape,prefix+'_sculpt')
        for attr in ('tx','ty','tz','rx','ry','rz','sx','sy','sz','v'):cmds.setAttr(sculpt+'.'+attr,lock=False,keyable=True)
        cmds.setAttr(sculpt+'.visibility',True);meta=_meta(prefix,'corrective-sculpt-v1');_link(meta,'base',shape);_link(meta,'sculpt',g[0]);_link(meta,'driver',driver);_link(meta,'skin',skin)
        if controller:_link(meta,'controller',controller)
        cmds.addAttr(meta,longName='settings',dataType='string');cmds.setAttr(meta+'.settings',json.dumps(data),type='string')
        if hide_original:cmds.setAttr(parent+'.visibility',False)
    return CorrectiveResult(metadata=[meta],targets=[sculpt],changed=[sculpt,meta])

def _record(record):
    cmds=commands();nodes=resolve_nodes([record]) if record else (cmds.ls(sl=True,long=True) or []);candidates=[]
    for node in nodes:
        if cmds.nodeType(node)=='network':candidates.append(node)
        else:
            for n in [node]+(cmds.listRelatives(node,shapes=True,fullPath=True) or []):candidates+=cmds.listConnections(n+'.message',s=False,d=True,type='network') or []
    if not candidates and not record:candidates=cmds.ls(type='network') or []
    candidates=list(dict.fromkeys(n for n in candidates if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType') in ('corrective-sculpt-v1','corrective-rig-v1')))
    if len(candidates)!=1:raise ValueError('请载入或选择一组雕刻模型或修型记录。')
    meta=candidates[0]
    if node_edit_reason(meta):raise ValueError('修型记录来自引用或已锁定。')
    return meta,json.loads(cmds.getAttr(meta+'.settings'))

def restore_sculpt_pose(record=''):
    cmds=commands();meta,data=_record(record);controller=_role(meta,'controller') if cmds.attributeQuery('controller',node=meta,exists=True) else [];driver=_role(meta,'driver')
    if len(driver)!=1:raise ValueError('记录的驱动关节已丢失。')
    node=controller[0] if controller else driver[0];rotation=data['controller_rotation'] if controller else data['rotation']
    if node_edit_reason(node) or any(not cmds.getAttr(node+'.rotate'+a,settable=True) or cmds.listConnections(node+'.rotate'+a,s=True,d=False) for a in 'XYZ'):raise ValueError('姿势控制器的旋转已锁定或有输入连接，请通过上级控制器恢复姿势。')
    with atomic_undo_group('恢复雕刻姿势'):cmds.setAttr(node+'.rotate',*rotation)
    return CorrectiveResult(metadata=[meta],changed=[node])

def _native_inversion():
    cmds=commands();plugin=Path(sys.executable).resolve().parents[1]/'plug-ins/camd/plug-ins/invertShape.mll'
    if not plugin.is_file():raise RuntimeError('当前 Maya 安装缺少宿主自带的 invertShape 插件。')
    if cmds.pluginInfo('invertShape',q=True,loaded=True):
        if Path(cmds.pluginInfo('invertShape',q=True,path=True)).resolve()!=plugin.resolve():raise RuntimeError('已加载的 invertShape 路径与当前 Maya 安装不一致。')
    else:cmds.loadPlugin(str(plugin),quiet=True)
    return cmds.invertShape

def _input_mesh(node,index=0):
    from maya.api import OpenMaya as om
    selection=om.MSelectionList();selection.add(node+f'.input[{index}].inputGeometry');return om.MFnMesh(selection.getPlug(0).asMObject())

def mirror_displacements(fn,reference,points,axis='X'):
    """Project reflected rest points to triangles and interpolate reflected deltas."""
    from maya.api import OpenMaya as om
    a='XYZ'.index(axis);out=[];triangle_counts=fn.getTriangles()[0]
    for destination in reference:
        query=list(destination);query[a]*=-1;closest,face=fn.getClosestPoint(om.MPoint(*query),om.MSpace.kObject)
        chosen=None
        for triangle in range(triangle_counts[face]):
            ids=fn.getPolygonTriangleVertices(face,triangle);p,q,r=[om.MVector(*reference[i]) for i in ids];v0=q-p;v1=r-p;v2=om.MVector(closest)-p
            d00=v0*v0;d01=v0*v1;d11=v1*v1;d20=v2*v0;d21=v2*v1;den=d00*d11-d01*d01
            if abs(den)<1e-15:continue
            v=(d11*d20-d01*d21)/den;w=(d00*d21-d01*d20)/den;u=1-v-w
            if min(u,v,w)>=-1e-5:chosen=(ids,(u,v,w));break
        if chosen is None:raise ValueError('镜像参考表面包含无法投影的面，请修复退化或无效多边形。')
        ids,weights=chosen;delta=[sum(weight*(points[i][j]-reference[i][j]) for i,weight in zip(ids,weights)) for j in range(3)];delta[a]*=-1
        out.append(tuple(p+d for p,d in zip(destination,delta)))
    return out

def _mirror_driver(driver,explicit):
    if explicit:return _joint(explicit)
    cmds=commands();leaf=driver.rsplit('|',1)[-1];match=re.search(r'(^|_)([lLrR])(_|$)',leaf)
    if not match:raise ValueError('无法从名称推断镜像关节，请载入镜像驱动关节。')
    side=match.group(2);other={'l':'r','r':'l','L':'R','R':'L'}[side];candidate=leaf[:match.start(2)]+other+leaf[match.end(2):]
    return _joint(candidate)

def _sdk(weight,driver,axis,angle,neutral=0.,value=1.):
    cmds=commands();plug=driver+'.rotate'+axis
    if not math.isfinite(angle) or abs(angle-neutral)<1e-7:raise ValueError('驱动角度与中性角度应有明确间距。')
    cmds.setDrivenKeyframe(weight,currentDriver=plug,driverValue=neutral,value=0.,inTangentType='linear',outTangentType='linear')
    cmds.setDrivenKeyframe(weight,currentDriver=plug,driverValue=angle,value=value,inTangentType='linear',outTangentType='linear')

def generate_corrective(record='',blendshape='',target_index=None,driver_axis='auto',neutral_angle=0.,mirror=False,mirror_joint='',mirror_axis='X',delete_sculpt=True,keep_targets=False,validation_tolerance=.0001):
    cmds=commands();meta,data=_record(record);base=_role(meta,'base');sculpt=_role(meta,'sculpt');drivers=_role(meta,'driver');skins=_role(meta,'skin')
    if len(base)!=1 or len(sculpt)!=1 or len(drivers)!=1 or len(skins)!=1:raise ValueError('雕刻记录的模型、驱动或蒙皮已丢失。')
    shape=base[0];_editable(shape);skin=skins[0];driver=drivers[0]
    if _topology(shape)!=data['topology'] or _topology(sculpt[0])!=data['topology']:raise ValueError('角色与雕刻模型的顶点编号或连接关系已改变。')
    if not _same(_matrices(skin),data['matrices']) or not _same(_points(shape,'object'),data['points']):raise ValueError('角色姿势或基础形态已改变，请恢复雕刻姿势与原有目标权重。')
    if not math.isfinite(validation_tolerance) or validation_tolerance<=0:raise ValueError('结果检查容差应为正数。')
    if driver_axis=='auto':driver_axis='XYZ'[max(range(3),key=lambda i:abs(data['rotation'][i]))]
    if driver_axis not in ('X','Y','Z') or mirror_axis not in ('X','Y','Z'):raise ValueError('驱动与镜像轴应为 X、Y 或 Z。')
    angle=data['rotation']['XYZ'.index(driver_axis)]
    if not math.isfinite(neutral_angle) or abs(angle-neutral_angle)<1e-7:raise ValueError('雕刻姿势的驱动角度应与中性角度不同。')
    other=_mirror_driver(driver,mirror_joint) if mirror else None
    if other==driver:raise ValueError('镜像驱动应为另一关节。')
    if blendshape:
        blendshape=resolve_nodes([blendshape])[0];history=cmds.listHistory(shape,pruneDagObjects=True) or []
        if cmds.nodeType(blendshape)!='blendShape' or node_edit_reason(blendshape) or blendshape not in history or history.index(blendshape)<history.index(skin):raise ValueError('已有混合变形节点应位于该模型的蒙皮之前。')
    if target_index is not None:
        if not blendshape or int(target_index)!=target_index or target_index<0:raise ValueError('更新目标时，请指定已有节点与非负整数目标编号。')
        target_index=int(target_index)
        if target_index not in (cmds.getAttr(blendshape+'.weight',multiIndices=True) or []):raise ValueError('要更新的目标编号不存在。')
    if delete_sculpt and (node_edit_reason(sculpt[0]) or node_edit_reason(_parent(sculpt[0]))):raise ValueError('雕刻模型来自引用或已锁定，无法删除。')
    expected=_points(sculpt[0],'object');inversion=_native_inversion();result=CorrectiveResult(metadata=[meta]);prefix=data['prefix']
    with atomic_undo_group('生成蒙皮修型目标'):
        old_input=[];old_value=None
        if target_index is not None:
            weight=blendshape+f'.weight[{target_index}]';old_input=cmds.listConnections(weight,s=True,d=False,plugs=True) or [];old_value=cmds.getAttr(weight)
            for source in old_input:cmds.disconnectAttr(source,weight)
            cmds.setAttr(weight,0)
        aligned,g=_duplicate(sculpt[0],prefix+'_evaluation');cmds.xform(aligned,worldSpace=True,matrix=cmds.xform(_parent(shape),q=True,worldSpace=True,matrix=True))
        inverted=inversion(_parent(shape),aligned);inverted=cmds.rename(inverted,':'+prefix+'_target');cmds.delete(aligned)
        if not blendshape:blendshape=cmds.blendShape(shape,frontOfChain=True,origin='local',name=':'+prefix+'_blendShape')[0]
        index=target_index if target_index is not None else max(cmds.getAttr(blendshape+'.weight',multiIndices=True) or [-1])+1
        weight=blendshape+f'.weight[{index}]';cmds.blendShape(blendshape,e=True,target=(shape,index,inverted,1.),topologyCheck=True)
        if target_index is None:cmds.aliasAttr(prefix.replace(':','_')+f'_pose{index}',weight)
        cmds.setAttr(weight,1.);actual=_points(shape,'object');result.max_error=max(abs(x-y) for p,q in zip(actual,expected) for x,y in zip(p,q))
        if result.max_error>validation_tolerance:raise ValueError(f'修型结果与雕刻不一致，最大顶点误差为 {result.max_error:.6g}。本次操作已恢复。')
        if old_input:
            for source in old_input:cmds.connectAttr(source,weight)
        else:_sdk(weight,driver,driver_axis,angle,neutral_angle)
        result.weights=[weight];result.targets=[inverted];indices=[index];_link(meta,'blendShape',blendshape);_link(meta,'drivers',driver,0)
        if mirror:
            geometry=cmds.blendShape(blendshape,q=True,geometry=True);geometry_indices=cmds.blendShape(blendshape,q=True,geometryIndices=True)
            geometry_index=next(i for n,i in zip(geometry,geometry_indices) if _parent(_mesh(n)[0])==_parent(shape))
            fn=_input_mesh(blendshape,geometry_index);reference=[(p.x,p.y,p.z) for p in fn.getPoints()];mirrored_points=mirror_displacements(fn,reference,_points(inverted,'object'),mirror_axis)
            mirrored,g=_duplicate(_mesh(inverted)[0],prefix+'_mirrorTarget')
            for i,p in enumerate(mirrored_points):cmds.xform(g[0]+f'.vtx[{i}]',objectSpace=True,translation=p)
            mirror_index=max(cmds.getAttr(blendshape+'.weight',multiIndices=True) or [-1])+1;mirror_weight=blendshape+f'.weight[{mirror_index}]';cmds.blendShape(blendshape,e=True,target=(shape,mirror_index,g[0],1.),topologyCheck=True);cmds.aliasAttr(prefix.replace(':','_')+f'_mirror{mirror_index}',mirror_weight)
            _sdk(mirror_weight,other,driver_axis,angle,neutral_angle);_link(meta,'drivers',other,1);indices.append(mirror_index);result.weights.append(mirror_weight);result.targets.append(mirrored)
        for target in result.targets:
            if keep_targets:cmds.setAttr(target+'.visibility',False)
            else:cmds.delete(target)
        if not keep_targets:result.targets=[]
        if data['hide_original']:cmds.setAttr(_parent(shape)+'.visibility',data['visibility'])
        if delete_sculpt:cmds.delete(_parent(sculpt[0]))
        data.update(indices=indices,axis=driver_axis,angle=angle,neutral=neutral_angle);cmds.setAttr(meta+'.settings',json.dumps(data),type='string');cmds.setAttr(meta+'.ubikRigType','corrective-rig-v1',type='string')
        result.changed=result.weights[:]+result.targets+[meta]
    return result

def set_corrective_key(record='',side='original',angle=0.,value=0.):
    cmds=commands();meta,data=_record(record);i=0 if side=='original' else 1 if side=='mirror' else -1;nodes=_role(meta,'blendShape')
    if i<0 or len(nodes)!=1 or i>=len(data.get('indices',[])):raise ValueError('记录没有指定侧的修型目标。')
    drivers=cmds.listConnections(meta+f'.drivers[{i}]',s=True,d=False) or []
    if len(drivers)!=1 or not math.isfinite(angle) or not math.isfinite(value):raise ValueError('驱动关节或键值无效。')
    weight=nodes[0]+f'.weight[{data["indices"][i]}]'
    if node_edit_reason(nodes[0]) or cmds.getAttr(weight,lock=True):raise ValueError('混合变形节点或目标权重已锁定。')
    with atomic_undo_group('设置修型驱动关键帧'):cmds.setDrivenKeyframe(weight,currentDriver=drivers[0]+'.rotate'+data['axis'],driverValue=angle,value=value,inTangentType='linear',outTangentType='linear')
    return CorrectiveResult(metadata=[meta],weights=[weight],changed=[weight])

def set_corrective_weight(record='',side='original',value=1.):
    cmds=commands();meta,data=_record(record);i=0 if side=='original' else 1 if side=='mirror' else -1;nodes=_role(meta,'blendShape')
    if i<0 or len(nodes)!=1 or i>=len(data.get('indices',[])):raise ValueError('记录没有指定侧的修型目标。')
    weight=nodes[0]+f'.weight[{data["indices"][i]}]'
    if node_edit_reason(nodes[0]) or not math.isfinite(value) or not cmds.getAttr(weight,settable=True) or cmds.listConnections(weight,s=True,d=False):raise ValueError('权重有驱动连接或已锁定；用户应调整驱动角度或编辑驱动关键帧。')
    with atomic_undo_group('设置修型权重'):cmds.setAttr(weight,value)
    return CorrectiveResult(metadata=[meta],weights=[weight],changed=[weight])
