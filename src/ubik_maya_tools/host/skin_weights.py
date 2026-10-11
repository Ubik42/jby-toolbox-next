"""Bulk API weight reads and one native undoable command per write."""
from pathlib import Path
import uuid
from .scene import commands
_requests={}

def take_request(key): return _requests.pop(key)

def skin_data(skin,shape,vertices=None):
    from maya.api import OpenMaya as om,OpenMayaAnim as oma
    selection=om.MSelectionList(); selection.add(skin); fn=oma.MFnSkinCluster(selection.getDependNode(0))
    selection.clear(); selection.add(shape); path=selection.getDagPath(0)
    component_fn=om.MFnSingleIndexedComponent(); component=component_fn.create(om.MFn.kMeshVertComponent)
    component_fn.addElements(range(om.MFnMesh(path).numVertices) if vertices is None else vertices)
    values,count=fn.getWeights(path,component)
    return fn,path,component,[p.fullPathName() for p in fn.influenceObjects()],list(values)

def validate_weight_plugs(fn,indices,vertex_count,vertices=None):
    root=fn.findPlug('weightList',False)
    if root.isLocked or root.isDestination: raise ValueError('权重列表已锁定或带有输入。')
    paths=fn.influenceObjects(); logical=[fn.indexForInfluenceObject(paths[i]) for i in indices]
    for v in (range(vertex_count) if vertices is None else vertices):
        row=root.elementByLogicalIndex(v); array=row.child(0)
        if row.isLocked or array.isLocked or row.isDestination or array.isDestination: raise ValueError('顶点权重已锁定或带有输入。')
        for i in logical:
            plug=array.elementByLogicalIndex(i)
            if plug.isLocked or plug.isDestination: raise ValueError('骨骼权重属性已锁定或带有输入。')

def validate_blend_plugs(fn,vertices):
    root=fn.findPlug('blendWeights',False)
    if root.isLocked or root.isDestination:raise ValueError('双四元数混合权重列表已锁定或带有输入。')
    for vertex in vertices:
        plug=root.elementByLogicalIndex(vertex)
        if plug.isLocked or plug.isDestination:raise ValueError('顶点双四元数混合权重已锁定或带有输入。')


def write_weights(skin,shape,values,vertices=None,blend_weights=None):
    cmds=commands(); path=Path(__file__).with_name('weight_command.py')
    if not cmds.pluginInfo(str(path),query=True,loaded=True): cmds.loadPlugin(str(path),quiet=True)
    if not cmds.pluginInfo(str(path),query=True,loaded=True) or not hasattr(cmds,'ubikSetSkinWeights'):
        raise RuntimeError('Maya 未加载本工程的权重撤销插件。用户需要检查插件安全提示，并将本工程 host 目录加入受信任插件位置。')
    key=uuid.uuid4().hex; _requests[key]=(skin,shape,list(values),None if vertices is None else list(vertices),None if blend_weights is None else list(blend_weights))
    try: cmds.ubikSetSkinWeights(key)
    finally: _requests.pop(key,None)
