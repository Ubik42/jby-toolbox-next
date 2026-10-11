"""Explicit native Maya paint entry; no global jobs or legacy startup code."""
import json

from .scene import OperationResult,atomic_undo_group,commands,resolve_nodes
from ..features.deformers import deformer_node,_mesh_data,_weights,_assign


def _paint(mesh,deformer,kind):
    from maya import OpenMayaUI,mel
    cmds=commands()
    if not OpenMayaUI.MQtUtil.mainWindow(): raise RuntimeError('权重绘制需要 Maya 图形界面。')
    if not deformer:
        selected=resolve_nodes()
        if len(selected)!=1: raise ValueError('请选择一个变形器控制节点，或填写变形器名称。')
        deformer=selected[0]
    node=deformer_node(deformer,kind)
    shape,points,_=_mesh_data(mesh)
    _,values=_weights(node,shape)
    with atomic_undo_group('准备权重绘制成员',restore_selection=False):
        _assign(node,shape,values)
        token=f'{kind}.{node}.weights'
        mel.eval(f'artAttrToolScript 4 "{kind}";')
        cmds.select(cmds.listRelatives(shape,parent=True,fullPath=True)[0],replace=True)
        mel.eval('artSetToolAndSelectAttr("artAttrCtx",'+json.dumps(token,ensure_ascii=False)+');')
    return OperationResult(changed=[node])


def paint_cluster_weights(mesh,deformer=''):
    return _paint(mesh,deformer,'cluster')


def paint_wire_weights(mesh,deformer=''):
    return _paint(mesh,deformer,'wire')
