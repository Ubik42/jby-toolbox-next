"""Surface ribbon wrapper (ao_ribbonizer workflow) and skirt chain grid.

rig.ribbonize reuses features.jt_ribbon and adds the ao_ribbonizer 2.0
behaviours that jt.ribbon lacks: long-direction detection and FK controls
(MST_DATA/scripts/ao_ribbonizer.py, (C) 2018 Orkhan Ashrafov, no licence text).
rig.skirt is an independent implementation after skirtRig v1.5 / createCtrl.py
(MST_DATA/scripts, ChenLiang.Miao, no licence text).
"""
from ..host.scene import commands, resolve_nodes, atomic_undo_group
from .controller_library import _long, _uid, _byid, _matrix_driver
from .attachments import surface_shape
from .joints import name_value, count_value
from .jt_ribbon import create_jt_ribbon
from .vehicle_rigs import VehicleResult, _leaf, _circle


def _surface(nodes):
    cmds = commands()
    items = resolve_nodes(nodes)
    if len(items) != 1:
        raise ValueError('请选择一个 NURBS 曲面。')
    shape = surface_shape(items[0], allowed=('nurbsSurface',))
    return cmds.listRelatives(shape, parent=True, fullPath=True)[0], shape


def _iso_length(transform, direction, value):
    cmds = commands()
    curve = cmds.duplicateCurve(f'{transform}.{direction}[{value}]', constructionHistory=False, local=False)[0]
    length = cmds.arclen(curve)
    cmds.delete(curve)
    return length


def ribbonize(prefix='ribbon', control_count=5, joint_count=29, add_fk=False, nodes=None):
    """ao_ribbonizer.ribbonize (213-571) mapped onto jt.ribbon."""
    cmds = commands()
    name_value(prefix); count_value(control_count, 2); count_value(joint_count, 2)
    transform, shape = _surface(nodes)
    if cmds.getAttr(shape+'.formU') == 2 or cmds.getAttr(shape+'.formV') == 2:
        raise ValueError('周期曲面（圆柱）不受支持。用户应先把曲面断开为开放曲面。')
    u_range = cmds.getAttr(shape+'.minMaxRangeU')[0]; v_range = cmds.getAttr(shape+'.minMaxRangeV')[0]
    u_length = _iso_length(transform, 'v', sum(v_range)/2)
    v_length = _iso_length(transform, 'u', sum(u_range)/2)
    uid = _uid(transform)
    out = VehicleResult()
    with atomic_undo_group('一键创建曲面拉伸绑定'):
        # ao_ribbonizer 240-245: the longer direction becomes U.
        swapped = u_length < v_length
        if swapped:
            cmds.reverseSurface(_byid(uid), direction=3, constructionHistory=False, replaceOriginal=True)
            cmds.reverseSurface(_byid(uid), direction=0, constructionHistory=False, replaceOriginal=True)
        width = min(u_length, v_length)
        rig = create_jt_ribbon(source=_byid(uid), mode='surface', bind_count=joint_count, driver_count=control_count,
                               width=width, prefix=prefix, control_style='circle')
        fk = []
        if add_fk:
            # ao_ribbonizer 511-548: FK chain above every IK control; the last follows the last FK.
            groups = []
            for control in rig.controls:
                head, sep, tail = control.partition('|'+prefix+'_controls|')
                groups.append(head+sep+tail.split('|', 1)[0])
            fk_group = cmds.createNode('transform', name=':'+prefix+'_fk', parent=rig.root)
            parent = fk_group
            for i, control in enumerate(rig.controls[:-1]):
                offset = cmds.createNode('transform', name=':'+prefix+f'_fk_{i+1:02d}_offset', parent=parent)
                cmds.xform(offset, ws=True, matrix=cmds.xform(control, q=True, ws=True, matrix=True))
                ctrl = cmds.parent(_circle(prefix+f'_fk_{i+1:02d}', width*1.2, normal=(1, 0, 0), color=6), offset, relative=True)[0]
                fk.append(_long(ctrl)); parent = fk[-1]
            for i, group in enumerate(groups):
                cmds.parentConstraint(fk[min(i, len(fk)-1)], group, maintainOffset=True)
        out.changed = [rig.root, rig.surface]+rig.joints+rig.controls+fk
        out.details.append({'root': rig.root, 'swapped_uv': swapped, 'controls': rig.controls, 'fk': fk, 'joints': rig.joints})
    out.message = f'已创建曲面拉伸绑定：{control_count} 个控制器，{joint_count} 个绑定骨骼' + ('，并添加 FK 控制器。' if fk else '。')
    return out


def _params(count, closed):
    if count == 1:
        return [.5]
    step = 1./count if closed else 1./(count-1)
    return [i*step for i in range(count)]


def create_skirt_rig(chains=8, joints=5, along='V', end_control=False, prefix='skirt', nodes=None):
    """createCtrl.skirtBuildCtrl (17-339): surface-following FK chains and skin joints."""
    cmds = commands()
    count_value(chains); count_value(joints, 2); name_value(prefix)
    if along not in ('U', 'V'):
        raise ValueError('骨骼方向应为 U 或 V。')
    transform, shape = _surface(nodes)
    spread = 'U' if along == 'V' else 'V'
    # skirtRig.getUV 104-150: closed spread direction uses 1/n spacing.
    closed = cmds.getAttr(shape+'.form'+spread) != 0
    spread_values = _params(chains, closed)
    chain_values = _params(joints, False)
    out = VehicleResult()
    with atomic_undo_group('创建裙摆绑定'):
        rig = cmds.createNode('transform', name=':'+prefix+'_skirtRig'); rig_uid = _uid(rig)
        base_root = cmds.createNode('transform', name=':'+prefix+'_skirtBase', parent=rig)
        cmds.setAttr(base_root+'.inheritsTransform', False); cmds.setAttr(base_root+'.visibility', False)
        controls_root = _long(cmds.createNode('transform', name=':'+prefix+'_skirtControls', parent=rig))
        joints_root = _long(cmds.createNode('transform', name=':'+prefix+'_skirtJoints', parent=rig))
        base_root = _long(base_root)
        all_controls = []; all_joints = []
        for i, s in enumerate(spread_values):
            bases = []
            for k, t in enumerate(chain_values):
                info = cmds.createNode('pointOnSurfaceInfo', name=':'+prefix+f'_pos_{i:02d}_{k:02d}')
                cmds.connectAttr(shape+'.worldSpace[0]', info+'.inputSurface')
                cmds.setAttr(info+'.turnOnPercentage', True)
                cmds.setAttr(info+'.parameter'+spread, s); cmds.setAttr(info+'.parameter'+along, t)
                base = cmds.createNode('transform', name=':'+prefix+f'_base_{i:02d}_{k:02d}', parent=base_root)
                cmds.connectAttr(info+'.position', base+'.translate')
                bases.append((_long(base), info))
            # createCtrl 196-249: X aims at the next sample, Y follows the surface normal.
            for k, (base, info) in enumerate(bases):
                last = k == len(bases)-1
                target = bases[k-1][0] if last else bases[k+1][0]
                constraint = cmds.aimConstraint(target, base, aimVector=(-1, 0, 0) if last else (1, 0, 0),
                                                upVector=(0, 1, 0), worldUpType='vector')[0]
                cmds.connectAttr(info+'.normalizedNormal', constraint+'.worldUpVector')
            spacing = max(sum((a-b)**2 for a, b in zip(cmds.xform(bases[0][0], q=True, ws=True, t=True),
                                                        cmds.xform(bases[1][0], q=True, ws=True, t=True)))**.5, 1e-3)
            chain_root = cmds.createNode('transform', name=':'+prefix+f'_chain_{i:02d}', parent=controls_root)
            parent = _long(chain_root); previous_base = parent; controls = []
            joint_parent = joints_root
            for k, (base, info) in enumerate(bases):
                # createCtrl 156-172: offset group = base matrix relative to the previous base.
                group = cmds.createNode('transform', name=':'+prefix+f'_ctrl_{i:02d}_{k:02d}_offset', parent=parent)
                group = _long(group)
                relative = cmds.createNode('multMatrix', name=':'+prefix+f'_offset_{i:02d}_{k:02d}_matrix')
                cmds.connectAttr(base+'.worldMatrix[0]', relative+'.matrixIn[0]')
                cmds.connectAttr(previous_base+'.worldInverseMatrix[0]', relative+'.matrixIn[1]')
                decompose = cmds.createNode('decomposeMatrix', name=':'+prefix+f'_offset_{i:02d}_{k:02d}_decompose')
                cmds.connectAttr(relative+'.matrixSum', decompose+'.inputMatrix')
                for a in ('Translate', 'Rotate'):
                    cmds.connectAttr(decompose+'.output'+a, group+'.'+a.lower())
                driver = group
                if end_control or k < len(bases)-1:
                    driver = _long(cmds.parent(_circle(prefix+f'_ctrl_{i:02d}_{k:02d}', spacing*.4, normal=(1, 0, 0), color=18), group, relative=True)[0])
                    controls.append(driver)
                joint = _long(cmds.createNode('joint', name=':'+prefix+f'_joint_{i:02d}_{k:02d}', parent=joint_parent))
                cmds.setAttr(joint+'.segmentScaleCompensate', False)
                cmds.setAttr(joint+'.radius', spacing*.2)
                # createCtrl 326-339: skin joints follow the control chain.
                _matrix_driver(driver, joint, joint_parent)
                all_joints.append(joint); joint_parent = joint
                parent = driver; previous_base = base
            all_controls.extend(controls)
        out.changed = [_byid(rig_uid)]+all_controls+all_joints
        out.details.append({'rig': _byid(rig_uid), 'chains': len(spread_values), 'joints_per_chain': joints,
                            'closed': closed, 'controls': all_controls, 'joints': all_joints})
    out.message = f'已在曲面上创建 {len(spread_values)} 条裙摆链，每条 {joints} 个骨骼。控制器随曲面变形，骨骼跟随控制器。'
    return out
