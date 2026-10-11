"""Whole-mesh zero-influence cleanup and native vertex display settings."""
from ..host.scene import commands,atomic_undo_group,node_edit_reason,plug_edit_reason
from ..host.skin_weights import skin_data,validate_weight_plugs,validate_blend_plugs,write_weights
from .skin_editing import _targets,_locked,WeightResult
from .skin_presets import paint_snapshot,finish_paint,mesh_list
from .skin_rebinding import _highlight_bookend
from ..core.weight_edit import number

def clean_unused_influences(nodes=None):
    from maya.api import OpenMaya as om
    cmds=commands();plans=[];result=WeightResult()
    for shape,selected,skin in _targets(nodes):
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        if any(node_edit_reason(n) for n in (shape,parent,skin)):raise ValueError('模型或蒙皮已锁定或来自引用。')
        selection=om.MSelectionList();selection.add(shape)
        if len(om.MDagPath.getAllPathsTo(selection.getDependNode(0)))>1:raise ValueError('工具需要独立的模型形状。')
        if len(cmds.skinCluster(skin,q=True,geometry=True) or [])!=1:raise ValueError('蒙皮需要只影响一个模型。')
        fn,path,comp,joints,weights=skin_data(skin,shape);count=len(weights)//len(joints);zeros=[i for i in range(len(joints)) if all(v==0. for v in weights[i::len(joints)])];locked=_locked(joints);remove=[]
        for i in zeros:
            if i in locked or node_edit_reason(joints[i]):result.skipped[joints[i]]='影响对象已锁定或来自引用。'
            else:remove.append(joints[i])
        if len(remove)==len(joints):keep=remove.pop(0);result.skipped[keep]='工具保留一个影响对象，使模型保持蒙皮状态。'
        if not remove:continue
        validate_weight_plugs(fn,range(len(joints)),count);validate_blend_plugs(fn,range(count))
        if fn.findPlug('paintWeights',False).isLocked or fn.findPlug('paintWeights',False).isDestination or fn.findPlug('paintTrans',False).isLocked:raise ValueError('蒙皮绘制缓存已锁定或带有输入。')
        plans.append((shape,skin,joints,weights,list(fn.getBlendWeights(path,comp)),remove))
    if plans:
        highlight=cmds.ls(hilite=True,long=True) or [];selected=cmds.ls(sl=True,long=True) or []
        with atomic_undo_group('清理模型零权重影响对象',restore_selection=False):
            painting=paint_snapshot();_highlight_bookend(highlight)
            for shape,skin,joints,weights,blend,remove in plans:
                write_weights(skin,shape,weights,blend_weights=blend)
                for joint in remove:cmds.skinCluster(skin,e=True,removeInfluence=joint)
                remaining=skin_data(skin,shape)[3];indices=[joints.index(j) for j in remaining];values=[weights[v*len(joints)+i] for v in range(len(weights)//len(joints)) for i in indices]
                write_weights(skin,shape,values,blend_weights=blend);result.changed.extend(j+' · '+shape for j in remove)
            cmds.select(selected,replace=True) if selected else cmds.select(clear=True);finish_paint(painting);_highlight_bookend(highlight)
    result.message=f'工具已移除 {len(result.changed)} 项整张模型的零权重影响，保留原骨架、权重数值和混合权重。';return result

def set_vertex_display(size=3.,visible=True,nodes=None):
    cmds=commands();size=number(size,.1,100.);shapes=mesh_list(nodes)
    for shape in shapes:
        parent=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
        if node_edit_reason(shape) or node_edit_reason(parent) or any(plug_edit_reason(shape+'.'+a) for a in ('vertexSize','displayVertices')):raise ValueError('模型显示设置已锁定、来自引用或带有输入。')
    with atomic_undo_group('设置模型顶点显示'):
        for shape in shapes:
            cmds.setAttr(shape+'.vertexSize',size);cmds.setAttr(shape+'.displayVertices',bool(visible))
    return WeightResult(changed=shapes,message=f'工具已设置 {len(shapes)} 个模型的顶点大小为 {size:g}。')
