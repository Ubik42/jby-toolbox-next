"""Joint construction, mirror and subdivision through undoable Maya commands."""
import math
import re

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes


def positive(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(label + '应为大于零的有限数值。')
    return value


def count_value(value, minimum=1):
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= 10000:
        raise ValueError(f'数量应为 {minimum} 到 10000 之间的整数。')
    return value


def name_value(value):
    if not re.fullmatch(r'(?:[A-Za-z_][A-Za-z0-9_]*:)*[A-Za-z_][A-Za-z0-9_]*', value):
        raise ValueError('名称应使用字母、数字或下划线，并以字母或下划线开头。')
    cmds = commands()
    namespace = value.rpartition(':')[0]
    if namespace and not cmds.namespace(exists=':'+namespace):
        raise ValueError('名称指定的命名空间不存在。')
    return value


def joint_nodes(nodes=None, descendants=False):
    cmds = commands()
    roots = resolve_nodes(nodes)
    if any(cmds.nodeType(n) != 'joint' for n in roots):
        raise ValueError('请选择关节节点。')
    joints = list(roots)
    if descendants:
        for root in roots:
            joints.extend(cmds.listRelatives(root, allDescendents=True, type='joint', fullPath=True) or [])
    return sorted(dict.fromkeys(joints), key=lambda n: n.count('|'))


def root_nodes(nodes):
    return [n for n in nodes if not any(n.startswith(other+'|') for other in nodes if other != n)]


def insert_joints(count=1, nodes=None):
    """Insert evenly spaced joints on every unambiguous selected bone."""
    cmds = commands()
    count_value(count)
    plans=[]
    for parent in joint_nodes(nodes):
        children=cmds.listRelatives(parent, children=True, type='joint', fullPath=True) or []
        if len(children)!=1:
            raise ValueError(f'插段需要恰好一个直接子关节：{parent}')
        child=children[0]
        for node in (parent,child):
            if node_edit_reason(node):
                raise ValueError(f'关节来自引用或已锁定：{node}')
            if cmds.listConnections(node, type='skinCluster'):
                raise ValueError(f'关节已经参与蒙皮，请先完成骨架编辑：{node}')
            for attr in ('translate','rotate','scale','jointOrient','offsetParentMatrix'):
                if cmds.listConnections(node+'.'+attr, source=True, destination=False) or cmds.getAttr(node+'.'+attr, lock=True):
                    raise ValueError(f'关节存在锁定或输入连接：{node}.{attr}')
        start=cmds.xform(parent,query=True,worldSpace=True,translation=True)
        end=cmds.xform(child,query=True,worldSpace=True,translation=True)
        if math.dist(start,end)<1e-8:
            raise ValueError('重合关节之间无法插段。')
        plans.append((cmds.ls(parent,uuid=True)[0],cmds.ls(child,uuid=True)[0],start,end))
    result=OperationResult()
    identities=[]
    with atomic_undo_group('关节插段'):
        for parent_id,child_id,start,end in plans:
            parent=cmds.ls(parent_id,long=True)[0]
            child=cmds.ls(child_id,long=True)[0]
            leaf=parent.rsplit('|',1)[-1]
            previous=parent
            # Each new joint inherits the parent orientation and scale.
            for i in range(count):
                new=cmds.createNode('joint', name=':'+leaf+'_insert_'+str(i+1), parent=previous)
                cmds.setAttr(new+'.radius',cmds.getAttr(parent+'.radius'))
                point=[a+(b-a)*(i+1)/(count+1) for a,b in zip(start,end)]
                cmds.xform(new,worldSpace=True,translation=point)
                identities.append(cmds.ls(new,uuid=True)[0])
                previous=cmds.ls(new,long=True)[0]
            cmds.parent(child,previous,absolute=True)
        result.changed=[cmds.ls(uid,long=True)[0] for uid in identities]
    return result


def mirror_joints(plane='YZ', behavior=True, search='_l_', replacement='_r_', nodes=None):
    cmds=commands()
    if plane not in {'XY','YZ','XZ'} or not isinstance(behavior,bool):
        raise ValueError('请选择镜像平面与镜像方式。')
    roots=root_nodes(joint_nodes(nodes))
    for node in joint_nodes(roots,descendants=True):
        if node_edit_reason(node):
            raise ValueError(f'关节来自引用或已锁定：{node}')
        if cmds.listConnections(node,source=True,destination=False,type='constraint'):
            raise ValueError(f'请先处理关节约束：{node}')
    result=OperationResult()
    with atomic_undo_group('镜像关节'):
        for root in roots:
            # mirrorJoint changes selection internally; record the prior selection
            # explicitly so Undo can restore it as well as deleting the copy.
            cmds.select(root,replace=True)
            flags={'mirror'+plane:True,'mirrorBehavior':behavior}
            if search:
                flags['searchReplace']=(search,replacement)
            created=cmds.mirrorJoint(root,**flags) or []
            result.changed.extend(cmds.ls(created,long=True,type='joint') or [])
    return result


def _curve_nodes(nodes):
    from .general import _curve_shapes
    curves=[]
    for node in resolve_nodes(nodes):
        shapes=_curve_shapes(node)
        if not shapes:
            raise ValueError(f'节点没有曲线 shape：{node}')
        curves.extend(shapes)
    return list(dict.fromkeys(curves))


def _fn_curve(shape):
    from maya.api import OpenMaya as om
    selection=om.MSelectionList()
    selection.add(shape)
    return om.MFnNurbsCurve(selection.getDagPath(0))


def _samples(shape, mode, segments):
    from maya.api import OpenMaya as om
    fn=_fn_curve(shape)
    if mode=='cv':
        return [[p.x,p.y,p.z] for p in fn.cvPositions(om.MSpace.kWorld)]
    low,high=fn.knotDomain
    if mode=='parameter':
        params=[low+(high-low)*i/segments for i in range(segments+1)]
    else:
        # worldSpace curve data makes arc spacing correct under transformed parents.
        data=om.MFnNurbsCurveData().create()
        world_fn=om.MFnNurbsCurve()
        world_fn.copy(fn.object(),data)
        world_fn.setCVPositions(fn.cvPositions(om.MSpace.kWorld),om.MSpace.kObject)
        world_fn.updateCurve()
        length=world_fn.length()
        if length<1e-8:
            raise ValueError('曲线长度为零。')
        params=[world_fn.findParamFromLength(length*i/segments) for i in range(segments+1)]
    return [[p.x,p.y,p.z] for p in [fn.getPointAtParam(t,om.MSpace.kWorld) for t in params]]


def _make_chain(points, prefix, radius, orient):
    cmds=commands()
    if len(points)<2 or any(math.dist(a,b)<1e-8 for a,b in zip(points,points[1:])):
        raise ValueError('骨骼点数量不足，或相邻点重合。')
    ids=[]
    cmds.select(clear=True)
    for i,point in enumerate(points):
        joint=cmds.joint(name=':'+prefix+'_'+str(i+1).zfill(2),position=point,radius=radius)
        ids.append(cmds.ls(joint,uuid=True)[0])
    root=cmds.ls(ids[0],long=True)[0]
    if orient:
        cmds.joint(root,edit=True,orientJoint='xyz',secondaryAxisOrient='ydown',children=True,zeroScaleOrient=True)
        end=cmds.ls(ids[-1],long=True)[0]
        cmds.setAttr(end+'.jointOrient',0,0,0)
    return [cmds.ls(uid,long=True)[0] for uid in ids]


def joints_from_curve(mode='arc', segments=10, prefix='curve_joint', radius=1.0, orient=True, nodes=None):
    """Create independent chains from CVs, parameter steps or equal arc steps."""
    cmds=commands()
    if mode not in {'arc','parameter','cv'}:
        raise ValueError('请选择曲线采样方式。')
    count_value(segments); name_value(prefix); positive(radius,'关节半径')
    curves=_curve_nodes(nodes)
    result=OperationResult()
    with atomic_undo_group('曲线生成骨骼'):
        for i,shape in enumerate(curves):
            points=_samples(shape,mode,segments)
            name=prefix if len(curves)==1 else prefix+'_'+str(i+1)
            result.changed.extend(_make_chain(points,name,radius,orient))
    return result


def _rebuild(shape,spacing,linear):
    cmds=commands()
    length=cmds.arclen(shape)
    if length<1e-8:
        raise ValueError('曲线长度为零。')
    spans=max(1,int(length/spacing))
    if spans>10000:
        raise ValueError('曲线重建最多生成 10000 段。')
    cmds.rebuildCurve(shape,constructionHistory=False,replaceOriginal=True,rebuildType=0,endKnots=1,
                      keepRange=0,keepControlPoints=False,keepEndPoints=True,keepTangents=False,
                      spans=spans,degree=1 if linear else 3,tolerance=0.01)
    if not linear:
        cvs=cmds.ls(shape+'.cv[*]',flatten=True)
        # The original tool removes the second and penultimate CVs.
        if len(cvs)>=6:
            cmds.delete([cvs[1],cvs[-2]])


def rebuild_joint_curve(spacing=1.0, linear=False, create_joints=False, prefix='curve_joint', radius=1.0, nodes=None):
    """Rebuild selected source curves; optionally create chains on their CVs."""
    cmds=commands()
    positive(spacing,'曲线间距'); positive(radius,'关节半径'); name_value(prefix)
    shapes=_curve_nodes(nodes)
    for shape in shapes:
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        if node_edit_reason(shape) or node_edit_reason(parent):
            raise ValueError('曲线来自引用或已锁定。')
        if cmds.getAttr(shape+'.form')!=0:
            raise ValueError('曲线重建需要开放曲线。')
        if cmds.listConnections(shape+'.create',source=True,destination=False) or cmds.listConnections(shape+'.controlPoints',source=True,destination=False):
            raise ValueError('曲线已有生成或控制点输入，请先处理历史。')
    result=OperationResult()
    with atomic_undo_group('重建骨骼曲线'):
        for i,shape in enumerate(shapes):
            _rebuild(shape,spacing,linear)
            result.changed.append(shape)
            if create_joints:
                name=prefix if len(shapes)==1 else prefix+'_'+str(i+1)
                result.changed.extend(_make_chain(_samples(shape,'cv',1),name,radius,True))
    return result
