"""Native input-graph duplication and world-plane rig/skin mirroring."""
import re
from collections import deque
from dataclasses import dataclass,field
from ..host.scene import commands,resolve_nodes,atomic_undo_group,OperationResult,node_edit_reason
from .controller_library import _long,_uid,_byid
from .attachments import surface_shape
from .skinning import skin_cluster
from .joints import name_value
from .deformer_rigs import _meta,_link
from .jt_controllers import _cycle

@dataclass
class MirrorResult(OperationResult):
    root:str=''
    roots:list[str]=field(default_factory=list)
    joints:list[str]=field(default_factory=list)
    graph:list[str]=field(default_factory=list)
    node_map:dict[str,str]=field(default_factory=dict)
    skin:str=''
    metadata:str=''

def _snapshot():
    cmds=commands()
    return {_uid(n):n for n in cmds.ls(long=True)}

def _pairs(roots,copies,created):
    """Discover identities through DAG structure and exact destination plugs."""
    cmds=commands();queue=deque(zip(roots,copies));pairs={};seen=set()
    while queue:
        source,copy=queue.popleft();sid=_uid(source);cid=_uid(copy)
        if cid not in created or (sid,cid) in seen:continue
        seen.add((sid,cid))
        if cmds.nodeType(source)!=cmds.nodeType(copy):raise ValueError('复制后的节点类型与来源不一致。')
        if sid in pairs and pairs[sid]!=cid:raise ValueError('Maya 为同一来源创建了多个输入副本，工具无法确定骨骼对应关系。')
        pairs[sid]=cid
        if cmds.objectType(source,isAType='dagNode'):
            a=cmds.listRelatives(source,children=True,fullPath=True) or []
            b=cmds.listRelatives(copy,children=True,fullPath=True) or []
            if len(a)!=len(b):raise ValueError('复制后的 DAG 层级与来源不一致。')
            queue.extend(zip(a,b))
            a=cmds.listRelatives(source,parent=True,fullPath=True) or []
            b=cmds.listRelatives(copy,parent=True,fullPath=True) or []
            if a and b and _uid(b[0]) in created:queue.append((a[0],b[0]))
        connections=cmds.listConnections(source,s=True,d=False,c=True,p=True) or []
        for destination,original_input in zip(connections[::2],connections[1::2]):
            attr=destination.split('.',1)[1];plug=copy+'.'+attr
            if not cmds.objExists(plug):continue
            inputs=cmds.listConnections(plug,s=True,d=False,p=True) or []
            if len(inputs)==1:
                old=resolve_nodes([original_input.split('.',1)[0]])[0]
                new=resolve_nodes([inputs[0].split('.',1)[0]])[0]
                if _uid(new) in created:queue.append((old,new))
    return pairs

def _rename(name,direction,search,replacement):
    ns,sep,leaf=name.rsplit('|',1)[-1].rpartition(':')
    if not sep:ns=''
    if search:
        leaf=leaf.replace(search,replacement)
    else:
        a,b=('l','r') if direction=='positive_to_negative' else ('r','l')
        # Whole side tokens keep names such as 'clavicle' and 'ribbon' intact.
        leaf=re.sub(r'(?:(?<=_)|^)'+a+r'(?=_|$)',b,leaf)
        leaf=re.sub(r'(?:(?<=_)|^)'+a.upper()+r'(?=_|$)',b.upper(),leaf)
    return (ns+':' if ns else '')+leaf

def _normalized_input(plug,created):
    """A copied rig-space matrix already removes common world reflection."""
    cmds=commands();pending=[plug];seen=set()
    while pending:
        p=pending.pop()
        if p in seen:continue
        seen.add(p);inputs=cmds.listConnections(p,s=True,d=False,p=True) or []
        for incoming in inputs:
            node,attr=incoming.split('.',1)
            if attr.startswith('worldInverseMatrix') and _uid(node) in created:return True
            if cmds.nodeType(node)=='multMatrix':pending.append(node+'.matrixIn')
            elif cmds.nodeType(node)=='inverseMatrix':
                src=cmds.listConnections(node+'.inputMatrix',s=True,d=False,p=True) or []
                if any(p.split('.',1)[1].startswith('worldMatrix') and _uid(p.split('.',1)[0]) in created for p in src):return True
    return False

def _skin_preflight(surface):
    cmds=commands();shape=surface_shape(surface,('mesh',));parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0];cluster=skin_cluster(shape)
    if any(node_edit_reason(n) for n in (shape,parent,cluster)):raise ValueError('目标模型或蒙皮来自引用或已锁定。')
    if len(cmds.skinCluster(cluster,q=True,geometry=True) or [])!=1:raise ValueError('目标蒙皮应只影响一个模型。')
    influences=cmds.ls(cmds.skinCluster(cluster,q=True,influence=True),long=True) or []
    for n in influences:
        if cmds.objExists(n+'.lockInfluenceWeights') and cmds.getAttr(n+'.lockInfluenceWeights'):raise ValueError('目标蒙皮的影响骨骼权重已锁定：'+n)
    for p in cmds.ls(cluster+'.weightList[*].weights[*]',flatten=True) or []:
        if cmds.getAttr(p,lock=True) or cmds.listConnections(p,s=True,d=False):raise ValueError('目标蒙皮权重已锁定或有输入连接。')
    return shape,cluster,{_uid(n) for n in influences}

def _follicle_frame(follicle,reflection,prefix):
    """Evaluate attachment in the original frame, then reflect its full matrix.

    Recomputing a proper rotation on reflected surface derivatives cannot
    retain the handedness of the original bone frame. A matrix can retain it.
    """
    cmds=commands();parent=cmds.listRelatives(follicle,parent=True,fullPath=True)[0]
    incoming=cmds.listConnections(follicle+'.inputWorldMatrix',s=True,d=False,p=True) or []
    if not incoming:return
    surface_frame=cmds.createNode('multMatrix',name=':'+prefix+'_surfaceFrame')
    cmds.connectAttr(incoming[0],surface_frame+'.matrixIn[0]')
    cmds.connectAttr(reflection+'.worldInverseMatrix[0]',surface_frame+'.matrixIn[1]')
    cmds.connectAttr(surface_frame+'.matrixSum',follicle+'.inputWorldMatrix',force=True)
    compose=cmds.createNode('composeMatrix',name=':'+prefix+'_attachmentFrame')
    cmds.connectAttr(follicle+'.outTranslate',compose+'.inputTranslate')
    cmds.connectAttr(follicle+'.outRotate',compose+'.inputRotate')
    cmds.connectAttr(parent+'.rotateOrder',compose+'.inputRotateOrder')
    scale_sources=cmds.listConnections(parent+'.scale',s=True,d=False,p=True) or []
    if len(scale_sources)==1:
        source=scale_sources[0];node,attr=source.split('.',1)
        world=cmds.listConnections(node+'.inputMatrix',s=True,d=False,p=True) if cmds.nodeType(node)=='decomposeMatrix' and attr=='outputScale' else []
        if world:
            scale_frame=cmds.createNode('multMatrix',name=':'+prefix+'_scaleFrame')
            cmds.connectAttr(world[0],scale_frame+'.matrixIn[0]')
            cmds.connectAttr(reflection+'.worldInverseMatrix[0]',scale_frame+'.matrixIn[1]')
            decode=cmds.createNode('decomposeMatrix',name=':'+prefix+'_attachmentScale')
            cmds.connectAttr(scale_frame+'.matrixSum',decode+'.inputMatrix');source=decode+'.outputScale'
        cmds.connectAttr(source,compose+'.inputScale')
    elif scale_sources:
        for axis in 'XYZ':
            values=cmds.listConnections(parent+'.scale'+axis,s=True,d=False,p=True) or []
            if values:cmds.connectAttr(values[0],compose+'.inputScale'+axis)
            else:cmds.setAttr(compose+'.inputScale'+axis,cmds.getAttr(parent+'.scale'+axis))
    else:cmds.setAttr(compose+'.inputScale',*cmds.getAttr(parent+'.scale')[0])
    matrix=cmds.createNode('multMatrix',name=':'+prefix+'_reflectedAttachment')
    cmds.connectAttr(compose+'.outputMatrix',matrix+'.matrixIn[0]')
    if cmds.getAttr(parent+'.inheritsTransform'):
        ancestors=cmds.listRelatives(parent,parent=True,fullPath=True) or []
        if ancestors:cmds.connectAttr(ancestors[0]+'.worldMatrix[0]',matrix+'.matrixIn[1]')
        else:cmds.connectAttr(reflection+'.worldMatrix[0]',matrix+'.matrixIn[1]')
    else:cmds.connectAttr(reflection+'.worldMatrix[0]',matrix+'.matrixIn[1]')
    decode=cmds.createNode('decomposeMatrix',name=':'+prefix+'_reflectedAttachmentTRS')
    cmds.connectAttr(matrix+'.matrixSum',decode+'.inputMatrix')
    cmds.connectAttr(parent+'.rotateOrder',decode+'.inputRotateOrder')
    cmds.setAttr(parent+'.inheritsTransform',False)
    for output,target in [('outputTranslate','translate'),('outputRotate','rotate'),('outputScale','scale'),('outputShear','shear')]:
        plug=parent+'.'+target;locked=[]
        for p in [plug]+[parent+'.'+a for a in cmds.attributeQuery(target,node=parent,listChildren=True) or []]:
            if cmds.getAttr(p,lock=True):locked.append(p);cmds.setAttr(p,lock=False)
        cmds.connectAttr(decode+'.'+output,plug,force=True)
        for p in locked:cmds.setAttr(p,lock=True)

def _motion_frame(parent,path,reflection,prefix):
    cmds=commands();geometry=cmds.listConnections(path+'.geometryPath',s=True,d=False,p=True) or []
    if geometry and geometry[0].split('.',1)[1].startswith('worldSpace'):
        transform=cmds.createNode('transformGeometry',name=':'+prefix+'_pathGeometryFrame')
        cmds.connectAttr(geometry[0],transform+'.inputGeometry')
        cmds.connectAttr(reflection+'.worldInverseMatrix[0]',transform+'.transform')
        cmds.connectAttr(transform+'.outputGeometry',path+'.geometryPath',force=True)
    up=cmds.listConnections(path+'.worldUpMatrix',s=True,d=False,p=True) or []
    if up and up[0].split('.',1)[1].startswith('worldMatrix'):
        matrix=cmds.createNode('multMatrix',name=':'+prefix+'_pathUpFrame')
        cmds.connectAttr(up[0],matrix+'.matrixIn[0]');cmds.connectAttr(reflection+'.worldInverseMatrix[0]',matrix+'.matrixIn[1]')
        cmds.connectAttr(matrix+'.matrixSum',path+'.worldUpMatrix',force=True)
    compose=cmds.createNode('composeMatrix',name=':'+prefix+'_pathFrame')
    for attr in ('translate','rotate','scale','shear'):
        incoming=cmds.listConnections(parent+'.'+attr,s=True,d=False,p=True) or []
        if len(incoming)==1:
            cmds.connectAttr(incoming[0],compose+'.input'+attr.capitalize())
            continue
        for axis in 'XYZ':
            leaf=('shear'+{'X':'XY','Y':'XZ','Z':'YZ'}[axis]) if attr=='shear' else attr+axis
            incoming=cmds.listConnections(parent+'.'+leaf,s=True,d=False,p=True) or []
            target=compose+'.input'+attr.capitalize()+axis
            if incoming:cmds.connectAttr(incoming[0],target)
            else:cmds.setAttr(target,cmds.getAttr(parent+'.'+leaf))
    cmds.connectAttr(parent+'.rotateOrder',compose+'.inputRotateOrder')
    matrix=cmds.createNode('multMatrix',name=':'+prefix+'_reflectedPath')
    cmds.connectAttr(compose+'.outputMatrix',matrix+'.matrixIn[0]')
    parents=cmds.listRelatives(parent,parent=True,fullPath=True) or []
    cmds.connectAttr((parents[0]+'.worldMatrix[0]') if parents and cmds.getAttr(parent+'.inheritsTransform') else reflection+'.worldMatrix[0]',matrix+'.matrixIn[1]')
    decode=cmds.createNode('decomposeMatrix',name=':'+prefix+'_reflectedPathTRS')
    cmds.connectAttr(matrix+'.matrixSum',decode+'.inputMatrix');cmds.connectAttr(parent+'.rotateOrder',decode+'.inputRotateOrder')
    cmds.setAttr(parent+'.inheritsTransform',False)
    for a in ('translate','rotate','scale','shear'):cmds.connectAttr(decode+'.output'+a.capitalize(),parent+'.'+a,force=True)

def mirror_jt_rig(roots='',plane='YZ',direction='positive_to_negative',skin='',
                  bind_joints='',search='',replacement='',prefix='jt_mirror',nodes=None):
    cmds=commands();name_value(prefix)
    if plane not in ('YZ','XZ','XY') or direction not in ('positive_to_negative','negative_to_positive'):
        raise ValueError('镜像平面或权重方向无效。')
    if search and not replacement:raise ValueError('自定义名称替换应填写替换文本。')
    if any(c in search+replacement for c in '|:.'):raise ValueError('名称替换文本不能含有路径、命名空间或属性分隔符。')
    source=resolve_nodes(roots.split() if isinstance(roots,str) and roots else roots or nodes)
    if any(not cmds.objectType(n,isAType='transform') for n in source):raise ValueError('用户应选择完整绑定的变换或骨骼根组。')
    source=[n for n in source if not any(n.startswith(other+'|') for other in source if other!=n)]
    from maya.api import OpenMaya as om
    for root in source:
        for node in [root]+(cmds.listRelatives(root,allDescendents=True,fullPath=True) or []):
            selection=om.MSelectionList();selection.add(node)
            if om.MFnDagNode(selection.getDependNode(0)).isInstanced():raise ValueError('来源层级含有实例。用户应先建立独立对象。')
    explicit=resolve_nodes(bind_joints.split() if isinstance(bind_joints,str) else bind_joints) if bind_joints else []
    if any(cmds.nodeType(n)!='joint' for n in explicit):raise ValueError('绑定骨骼字段应只包含关节。')
    skin_plan=_skin_preflight(skin) if skin else None
    old=_snapshot();root_ids=[_uid(n) for n in source];out=MirrorResult()
    with atomic_undo_group('镜像 JT 整套绑定'):
        copies=cmds.duplicate(source,upstreamNodes=True,returnRootsOnly=True)
        after=_snapshot();created=set(after)-set(old)
        copied_ids=[_uid(_long(n)) for n in copies]
        pairs=_pairs([_byid(u) for u in root_ids],[_byid(u) for u in copied_ids],created)
        reverse={v:k for k,v in pairs.items()}
        forest=[]
        for uid in created:
            node=_byid(uid)
            if cmds.objectType(node,isAType='transform'):
                parents=cmds.listRelatives(node,parent=True,fullPath=True) or []
                if not parents or _uid(parents[0]) not in created:forest.append(uid)
        reflection=cmds.createNode('transform',name=':'+prefix+'_rig');reflection_id=_uid(reflection)
        for i,uid in enumerate(sorted(forest)):
            node=_byid(uid);parents=cmds.listRelatives(node,parent=True,fullPath=True) or []
            offset=cmds.createNode('transform',name=':'+prefix+f'_input_{i+1:02d}',parent=reflection)
            if parents:cmds.xform(offset,matrix=cmds.xform(parents[0],q=True,ws=True,matrix=True))
            if any(cmds.lockNode(node,q=True,lock=True) or []):cmds.lockNode(node,lock=False)
            cmds.parent(node,offset,relative=True)
        for uid in created:
            node=_byid(uid)
            if cmds.nodeType(node)=='skinCluster':
                for index in cmds.getAttr(node+'.matrix',multiIndices=True) or []:
                    plug=node+f'.matrix[{index}]'
                    if _normalized_input(plug,created):continue
                    incoming=cmds.listConnections(plug,s=True,d=False,p=True) or []
                    if not incoming:continue
                    matrix=cmds.createNode('multMatrix',name=':'+prefix+f'_skinFrame_{index}')
                    cmds.connectAttr(incoming[0],matrix+'.matrixIn[0]')
                    cmds.connectAttr(reflection+'.worldInverseMatrix[0]',matrix+'.matrixIn[1]')
                    cmds.connectAttr(matrix+'.matrixSum',plug,force=True)
            elif cmds.nodeType(node)=='transform':
                inputs=cmds.listConnections(node+'.translate',s=True,d=False) or []
                paths=[n for n in inputs if cmds.nodeType(n)=='motionPath']
                if paths:_motion_frame(node,paths[0],reflection,prefix)
            elif cmds.nodeType(node)=='follicle':
                _follicle_frame(node,reflection,prefix)
        cmds.setAttr(reflection+'.scale'+{'YZ':'X','XZ':'Y','XY':'Z'}[plane],-1)
        # Rename deepest DAG nodes first. Source nodes retain their names.
        for uid in sorted(created,key=lambda u:_byid(u).count('|'),reverse=True):
            node=_byid(uid);original=old[reverse[uid]] if uid in reverse else node
            name=_rename(original,direction,search,replacement)
            name_value(name)
            if any(cmds.lockNode(node,q=True,lock=True) or []):cmds.lockNode(node,lock=False)
            cmds.rename(node,':'+name,ignoreShape=True)
        candidates={_uid(n) for n in explicit}
        if not candidates:
            candidates={sid for sid,cid in pairs.items() if cmds.nodeType(_byid(cid))=='joint' and
                        ('bind' in old[sid].rsplit('|',1)[-1] or (skin_plan and sid in skin_plan[2]))}
        missing=candidates-set(pairs)
        if missing:raise ValueError('部分绑定骨骼没有包含在复制范围中。用户应同时选择相应的骨骼根组。')
        bind_ids=[pairs[u] for u in sorted(candidates)]
        if skin_plan:
            if not bind_ids:raise ValueError('复制范围中没有找到绑定骨骼。用户应选择骨骼根组或填写绑定骨骼字段。')
            shape,cluster,influences=skin_plan
            for uid in bind_ids:
                cmds.skinCluster(cluster,e=True,addInfluence=_byid(uid),weight=0,lockWeights=False)
            cmds.copySkinWeights(sourceSkin=cluster,destinationSkin=cluster,mirrorMode=plane,
                                 mirrorInverse=direction=='negative_to_positive',
                                 influenceAssociation='closestJoint',surfaceAssociation='closestPoint',normalize=True)
            out.skin=cluster
        meta=_meta(prefix,'jt-rig-mirror-v1');out.metadata=meta
        _link(meta,'root',_byid(reflection_id))
        for i,uid in enumerate(root_ids):_link(meta,'sourceRoots',_byid(uid),i)
        for i,uid in enumerate(copied_ids):_link(meta,'copiedRoots',_byid(uid),i)
        for i,uid in enumerate(bind_ids):_link(meta,'bindJoints',_byid(uid),i)
        if out.skin:_link(meta,'skin',out.skin)
        _cycle([_byid(uid)+'.translateX' for uid in copied_ids+bind_ids])
        out.root=_byid(reflection_id);out.roots=[_byid(u) for u in copied_ids]
        out.joints=[_byid(u) for u in bind_ids];out.graph=[_byid(u) for u in sorted(created)]
        out.node_map={old[s]:_byid(c) for s,c in pairs.items()}
        out.changed=[out.root]+out.roots+out.joints+([out.skin] if out.skin else [])
    return out
