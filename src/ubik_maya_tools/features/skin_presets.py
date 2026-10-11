"""Native bindSkinPlus presets and reversible seam-mesh preparation."""
from ..host.scene import commands,atomic_undo_group,resolve_nodes,node_edit_reason
from ..host.skin_weights import skin_data,validate_weight_plugs,validate_blend_plugs,write_weights
from ..core.weight_edit import number
from .attachments import surface_shape
from .skinning import skin_cluster,SkinResult
from .skin_rebinding import _joints,_highlight_bookend
from .skin_lod import _paint_bookend


def paint_snapshot():
    cmds=commands()
    if cmds.about(batch=True):return None
    context=cmds.currentCtx()
    if cmds.contextInfo(context,c=True) not in {'artAttr','artAttrSkin'}:return None
    selected=cmds.artAttrSkinPaintCtx(context,q=True,paintNodeArray=True)
    if not isinstance(selected,str):return None
    skins=list(dict.fromkeys(n for n in selected.split() if cmds.objExists(n) and cmds.nodeType(n)=='skinCluster'))
    if len(skins)!=1:return None
    skin=skins[0];geometry=cmds.skinCluster(skin,q=True,geometry=True) or [];joint=cmds.ls(cmds.listConnections(skin+'.paintTrans',s=True,d=False) or [],long=True)
    if len(geometry)!=1 or len(joint)!=1:return None
    shape=surface_shape(geometry[0],('mesh',));_paint_bookend('begin',skin,shape,joint[0],context)
    return shape,joint[0],context


def finish_paint(snapshot):
    if not snapshot:return
    shape,joint,context=snapshot;skin=skin_cluster(shape);joints=skin_data(skin,shape)[3]
    _paint_bookend('end',skin,shape,joint if joint in joints else joints[0],context)


def source_data(source):
    cmds=commands();shape=surface_shape(source,('mesh',));skin=skin_cluster(shape)
    if len(cmds.skinCluster(skin,q=True,geometry=True) or [])!=1:raise ValueError('来源蒙皮需要只影响一个模型。')
    return shape,skin,skin_data(skin,shape)[3]


def mesh_list(nodes=None):
    return list(dict.fromkeys(surface_shape(n,('mesh',)) for n in resolve_nodes(nodes)))


def influence_guard(joints):
    cmds=commands()
    for joint in joints:
        if node_edit_reason(joint):raise ValueError('影响骨骼已锁定或来自引用。')
        if cmds.objExists(joint+'.liw') and (cmds.getAttr(joint+'.liw') or cmds.getAttr(joint+'.liw',lock=True) or cmds.listConnections(joint+'.liw',s=True,d=False)):raise ValueError('影响骨骼的权重锁定属性已锁定或带有输入。')


def target_guard(shape,reset=False,allow_skin=False):
    cmds=commands();parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];skin=skin_cluster(shape,required=False)
    if any(node_edit_reason(n) for n in (shape,parent)+((skin,) if skin else ())):raise ValueError('目标模型或蒙皮已锁定或来自引用。')
    if skin and not reset and not allow_skin:raise ValueError('绑定预设要求目标模型尚未蒙皮。')
    if skin and not reset:
        if len(cmds.skinCluster(skin,q=True,geometry=True) or [])!=1:raise ValueError('目标蒙皮需要只影响一个模型。')
        fn,path,component,joints,values=skin_data(skin,shape);validate_weight_plugs(fn,range(len(joints)),len(values)//len(joints));validate_blend_plugs(fn,range(len(values)//len(joints)));influence_guard(joints)
        if any(fn.findPlug(attr,False).isLocked or (attr=='paintWeights' and fn.findPlug(attr,False).isDestination) for attr in ('paintWeights','paintTrans')):raise ValueError('目标蒙皮绘制缓存已锁定或带有输入。')
    if reset:
        if cmds.listRelatives(parent,children=True,fullPath=True,type='transform'):raise ValueError('冻结目标变换前，用户需要移出目标模型下的子对象。')
        for attr in ('tx','ty','tz','rx','ry','rz','sx','sy','sz'):
            if cmds.listConnections(parent+'.'+attr,s=True,d=False):raise ValueError('目标变换属性带有输入，工具无法冻结。')
        for node in cmds.listHistory(shape,pruneDagObjects=True) or []:
            if node_edit_reason(node):raise ValueError('目标历史含有已锁定或引用节点。')
            if 'geometryFilter' in (cmds.nodeType(node,inherited=True) or []) and len(cmds.deformer(node,q=True,geometry=True) or [])>1:raise ValueError('目标历史中的变形器也影响其他模型，工具无法删除这段历史。')
    return parent,skin


def reset_target(shape):
    cmds=commands();parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];locks={attr:cmds.getAttr(parent+'.'+attr,lock=True) for attr in ('tx','ty','tz','rx','ry','rz','sx','sy','sz')}
    cmds.delete(parent,constructionHistory=True)
    for attr,locked in locks.items():
        if locked:cmds.setAttr(parent+'.'+attr,lock=False)
    try:cmds.makeIdentity(parent,apply=True,translate=True,rotate=True,scale=True,normal=0)
    finally:
        for attr,locked in locks.items():
            if locked:cmds.setAttr(parent+'.'+attr,lock=True)
    return surface_shape(parent,('mesh',))


def options(max_influences,prune,method):
    if type(max_influences) is not int or not 1<=max_influences<=64:raise ValueError('最大影响数需要是 1 到 64 的整数。')
    if type(method) is not int or method not in (0,1,2):raise ValueError('蒙皮方法需要是线性、双四元数或混合。')
    return number(prune,0.,1.)


def bind_one(shape,joints,maximum,prune,method,source_skin=None,remove_unused=False):
    cmds=commands();parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];skin=skin_cluster(shape,required=False);created=not skin
    if skin:
        fn,path,component,existing,values=skin_data(skin,shape)
        # Maya copySkinWeights does not restore the old DQ blend array on Undo.
        write_weights(skin,shape,values,blend_weights=list(fn.getBlendWeights(path,component)))
        for joint in joints:
            if joint not in existing:cmds.skinCluster(skin,e=True,addInfluence=joint,weight=0,lockWeights=False)
    else:skin=cmds.skinCluster(joints,parent,toSelectedBones=True,maximumInfluences=maximum,normalizeWeights=1,obeyMaxInfluences=True,skinMethod=method,bindMethod=1,name=':'+parent.rsplit('|',1)[-1]+'SkinCluster')[0]
    normalization=cmds.getAttr(skin+'.normalizeWeights')
    if source_skin:cmds.copySkinWeights(sourceSkin=source_skin,destinationSkin=skin,noMirror=True,influenceAssociation='name')
    cmds.setAttr(skin+'.normalizeWeights',1)
    try:cmds.skinPercent(skin,shape,pruneWeights=prune,normalize=True)
    finally:cmds.setAttr(skin+'.normalizeWeights',normalization)
    if not created:
        fn,path,component,ordered,values=skin_data(skin,shape);write_weights(skin,shape,values,blend_weights=list(fn.getBlendWeights(path,component)))
    if remove_unused:cmds.skinCluster(skin,e=True,removeUnusedInfluence=True)
    return parent,skin,created


def bind_skin_hierarchy(root='',max_influences=3,prune=.03,method=0,nodes=None):
    cmds=commands();prune=options(max_influences,prune,method)
    if not root:
        selected=resolve_nodes(nodes);joints=[n for n in selected if cmds.nodeType(n)=='joint']
        if len(joints)!=1:raise ValueError('用户需要选择一个骨骼和目标模型，或者载入骨骼根节点。')
        root=joints[0];nodes=[n for n in selected if n!=root]
    root=_joints([root])[0];parent=cmds.listRelatives(root,parent=True,fullPath=True) or []
    while parent:
        if cmds.nodeType(parent[0])=='joint':root=parent[0]
        parent=cmds.listRelatives(parent[0],parent=True,fullPath=True) or []
    joints=[root]+sorted(cmds.listRelatives(root,allDescendents=True,fullPath=True,type='joint') or [],key=lambda p:(p.count('|'),p));_joints(joints);influence_guard(joints);shapes=mesh_list(nodes)
    for shape in shapes:target_guard(shape)
    result=SkinResult();highlight=cmds.ls(hilite=True,long=True) or []
    selected=cmds.ls(sl=True,long=True) or []
    with atomic_undo_group('按整条骨架绑定模型',restore_selection=False):
        painting=paint_snapshot()
        _highlight_bookend(highlight)
        for shape in shapes:
            parent,skin,created=bind_one(shape,joints,max_influences,prune,method);result.changed.append(parent);result.clusters[parent]=skin;result.created.append(skin)
        cmds.select(selected,replace=True) if selected else cmds.select(clear=True);finish_paint(painting);_highlight_bookend(highlight)
    return result


def bind_skin_from_source(source='',max_influences=3,prune=.03,method=0,remove_unused=True,nodes=None):
    cmds=commands();prune=options(max_influences,prune,method)
    if not source:
        shapes=mesh_list([n for n in resolve_nodes(nodes) if cmds.nodeType(n)!='joint']);sources=[s for s in shapes if skin_cluster(s,required=False)]
        if len(sources)!=1:raise ValueError('用户需要选择一个来源蒙皮模型和未蒙皮的目标模型。')
        source=sources[0];nodes=[s for s in shapes if s!=source]
    source,source_skin,joints=source_data(source);influence_guard(joints);shapes=mesh_list(nodes)
    if source in shapes:raise ValueError('来源模型不能同时是目标模型。')
    for shape in shapes:target_guard(shape)
    result=SkinResult();highlight=cmds.ls(hilite=True,long=True) or []
    selected=cmds.ls(sl=True,long=True) or []
    with atomic_undo_group('按来源模型绑定与复制蒙皮',restore_selection=False):
        painting=paint_snapshot()
        _highlight_bookend(highlight)
        for shape in shapes:
            parent,skin,created=bind_one(shape,joints,max_influences,prune,method,source_skin,remove_unused);result.changed.append(parent);result.clusters[parent]=skin;result.created.append(skin)
        cmds.select(selected,replace=True) if selected else cmds.select(clear=True);finish_paint(painting);_highlight_bookend(highlight)
    return result
