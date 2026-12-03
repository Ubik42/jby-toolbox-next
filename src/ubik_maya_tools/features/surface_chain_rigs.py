"""Surface ribbon wrapper (ao_ribbonizer workflow) and skirt chain grid.

rig.ribbonize reuses features.jt_ribbon and adds the ao_ribbonizer 2.0
behaviours that jt.ribbon lacks: long-direction detection and FK controls
(MST_DATA/scripts/ao_ribbonizer.py, (C) 2018 Orkhan Ashrafov, no licence text).
Periodic surfaces (cylinders) and the wire deformer mode use a native builder
after ao_ribbonizer 255-261, 264-507.
rig.skirt is an independent implementation after skirtRig v1.5 / createCtrl.py
(MST_DATA/scripts, ChenLiang.Miao, no licence text).
"""
from ..host.scene import commands, resolve_nodes, atomic_undo_group
from .controller_library import _long, _uid, _byid, _matrix_driver, _editable
from .attachments import surface_shape
from .joints import name_value, count_value
from .jt_ribbon import create_jt_ribbon, _follicle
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


def _curve_samples(curve, count, closed, world=False):
    """ao_ribbonizer.param_from_length 119-160: equal arc-length samples, normalized parameters or world points."""
    from maya.api import OpenMaya as om
    selection = om.MSelectionList(); selection.add(curve)
    fn = om.MFnNurbsCurve(selection.getDagPath(0))
    length = fn.length(); low, high = fn.knotDomain
    divider = count if closed else max(count-1, 1)
    params = [fn.findParamFromLength(min(i*length/divider, length*(1-1e-9))) for i in range(count)]
    if world:
        return [tuple(fn.getPointAtParam(p, om.MSpace.kWorld))[:3] for p in params]
    return [(p-low)/(high-low) for p in params], params


def _rig_space_skin(skin, joints, root, prefix):
    """jt_ribbon 150-159: skin works in the rig's initial frame so moving the root does not deform twice."""
    cmds = commands()
    root_matrix = cmds.xform(root, q=True, ws=True, matrix=True)
    for i, joint in enumerate(joints):
        matrix = cmds.createNode('multMatrix', name=':'+prefix+f'_ctrl_jnt_{i+1:02d}_rigMatrix')
        cmds.connectAttr(joint+'.worldMatrix[0]', matrix+'.matrixIn[0]')
        cmds.connectAttr(root+'.worldInverseMatrix[0]', matrix+'.matrixIn[1]')
        cmds.setAttr(matrix+'.matrixIn[2]', *root_matrix, type='matrix')
        cmds.connectAttr(matrix+'.matrixSum', skin+f'.matrix[{i}]', force=True)


def _native_ribbon(uid, prefix, control_count, joint_count, add_fk, deformer):
    """ao_ribbonizer.ribbonize 255-507 for periodic surfaces and the wire deformer mode."""
    cmds = commands()
    surface = _byid(uid); shape = cmds.listRelatives(surface, shapes=True, noIntermediate=True, fullPath=True)[0]
    shape_uid = _uid(shape)
    periodic = cmds.getAttr(shape+'.formU') == 2  # ao 255-261: periodic U spaces samples by 1/n.
    v_range = cmds.getAttr(shape+'.minMaxRangeV')[0]
    base = cmds.duplicateCurve(f'{surface}.v[{sum(v_range)/2}]', constructionHistory=False, local=False)[0]
    length = cmds.arclen(base)
    joint_params = _curve_samples(base, joint_count, periodic)[0]
    control_params = _curve_samples(base, control_count, periodic)[0]
    wire_points = _curve_samples(base, 2*control_count if periodic else 2*control_count-1, periodic, world=True)
    cmds.delete(base)
    box = cmds.exactWorldBoundingBox(surface)
    center = [(box[i]+box[i+3])/2 for i in range(3)]
    bind_radius = (length/60)/(joint_count/40.)
    ctrl_radius = length/(7.*control_count)  # ao 365: (length/35)/(count/5)
    root = cmds.createNode('transform', name=':'+prefix+'_ribbon_grp'); root_uid = _uid(root)
    rig = cmds.createNode('transform', name=':'+prefix+'_rig_grp', parent=root); rig_uid = _uid(rig)
    follicles = _long(cmds.createNode('transform', name=':'+prefix+'_follicles_grp', parent=rig))
    joints_grp = _long(cmds.createNode('transform', name=':'+prefix+'_ctrl_joints_grp', parent=rig))
    offset = cmds.createNode('transform', name=':'+prefix+'_ctrl_main_offset', parent=root)
    cmds.setAttr(offset+'.translate', *center)
    main = _long(cmds.parent(_circle(prefix+'_ctrl_main', length/5, normal=(0, 1, 0), color=17), offset, relative=True)[0])
    for axis in 'yz':
        cmds.connectAttr(main+'.scaleX', main+'.scale'+axis.upper())
    controls_grp = _long(cmds.createNode('transform', name=':'+prefix+'_ctrls_grp', parent=main))
    surface = _long(cmds.parent(_byid(uid), _byid(rig_uid), absolute=True)[0]); shape = _byid(shape_uid)
    bind = []
    for i, u in enumerate(joint_params):
        # ao 298-323: one follicle and bind joint per sample; follicles scale with the main control (ao 424-425).
        fol = _follicle(shape, follicles, prefix+f'_follicle_{i+1:02d}', u)
        cmds.connectAttr(main+'.scale', fol+'.scale')
        joint = cmds.createNode('joint', name=':'+prefix+f'_bnd_jnt_{i+1:02d}', parent=fol)
        cmds.setAttr(joint+'.radius', bind_radius); bind.append(_uid(joint))
    controls = []; constr = []; drivers = []
    for i, u in enumerate(control_params):
        # ao 329-397: temporary follicles place the IK controls and control joints.
        temp = _follicle(shape, follicles, prefix+'_temporary', u)
        matrix = cmds.xform(temp, q=True, ws=True, matrix=True); cmds.delete(temp)
        group = cmds.createNode('transform', name=':'+prefix+f'_ctrl_{i+1:02d}_offset', parent=controls_grp)
        cmds.xform(group, ws=True, matrix=matrix)
        holder = cmds.createNode('transform', name=':'+prefix+f'_ctrl_{i+1:02d}_constr_grp', parent=group)
        control = cmds.parent(_circle(prefix+f'_ctrl_{i+1:02d}', ctrl_radius, normal=(1, 0, 0), color=14), holder, relative=True)[0]
        controls.append(_uid(control)); constr.append(_uid(holder))
        joint_offset = cmds.createNode('transform', name=':'+prefix+f'_ctrl_jnt_{i+1:02d}_offset', parent=joints_grp)
        cmds.xform(joint_offset, ws=True, matrix=matrix)
        joint = cmds.createNode('joint', name=':'+prefix+f'_ctrl_jnt_{i+1:02d}', parent=joint_offset)
        cmds.setAttr(joint+'.radius', bind_radius*2); drivers.append(_uid(joint))
        cmds.parentConstraint(_byid(controls[-1]), joint)  # ao 418-421
        cmds.scaleConstraint(_byid(controls[-1]), joint)
    driver_paths = [_byid(u) for u in drivers]
    wire = ''
    if deformer == 'wire':
        # ao 429-462: a curve through 2n-1 samples drives the surface; the control joints skin the curve.
        curve = cmds.curve(point=wire_points, degree=1 if control_count == 2 and not periodic else 3)
        if periodic:
            curve = cmds.closeCurve(curve, preserveShape=0, replaceOriginal=True, constructionHistory=False)[0]
        curve = cmds.rename(curve, prefix+'_wire_crv'); curve_uid = _uid(curve)
        wire = cmds.wire(surface, groupWithBase=False, envelope=1.0, crossingEffect=0.0, localInfluence=0.0,
                         dropoffDistance=(0, 50), wire=curve, name=':'+prefix+'_wire')[0]
        cmds.connectAttr(main+'.scaleX', wire+'.scale[0]')
        curve = _byid(curve_uid)
        for p in _curve_samples(curve, control_count, periodic)[1]:
            cmds.select(f'{curve}.u[{p}]', replace=True)
            cmds.dropoffLocator(1.0, 1.0, wire)
        cmds.select(clear=True)
        for i, uid_ in enumerate(controls):
            cmds.connectAttr(_byid(uid_)+'.rotateX', f'{wire}.wireLocatorTwist[{i}]')
        base_shape = cmds.listConnections(wire+'.baseWire[0]', source=True, destination=False, shapes=True)[0]
        base_transform = cmds.listRelatives(base_shape, parent=True, fullPath=True)[0]
        wire_grp = cmds.createNode('transform', name=':'+prefix+'_wire_crv_grp', parent=_byid(rig_uid))
        cmds.parent(_byid(curve_uid), base_transform, wire_grp, absolute=True)
        skin = cmds.skinCluster(driver_paths, _byid(curve_uid), toSelectedBones=True, dropoffRate=2, maximumInfluences=2,
                                bindMethod=0, name=':'+prefix+'_wire_skinCluster')[0]
    else:
        # ao 464-467
        skin = cmds.skinCluster(driver_paths, _byid(uid), toSelectedBones=True, dropoffRate=2,
                                maximumInfluences=max(control_count-1, 1), nurbsSamples=control_count*5,
                                bindMethod=0, name=':'+prefix+'_skinCluster')[0]
        cmds.skinPercent(skin, _byid(uid), pruneWeights=0.2)
    _rig_space_skin(skin, driver_paths, _byid(root_uid), prefix)
    fk = []
    if add_fk and not periodic:
        # ao 511-541: FK chain over the IK controls; the last IK control follows the last FK control.
        parent = cmds.createNode('transform', name=':'+prefix+'_fk', parent=controls_grp)
        for i, uid_ in enumerate(controls[:-1]):
            group = cmds.createNode('transform', name=':'+prefix+f'_fk_{i+1:02d}_offset', parent=parent)
            cmds.xform(group, ws=True, matrix=cmds.xform(_byid(uid_), q=True, ws=True, matrix=True))
            ctrl = cmds.parent(_circle(prefix+f'_fk_ctrl_{i+1:02d}', ctrl_radius*2, normal=(1, 0, 0), color=6), group, relative=True)[0]
            fk.append(_uid(ctrl)); parent = _byid(fk[-1])
        for i, uid_ in enumerate(constr):
            cmds.parentConstraint(_byid(fk[min(i, len(fk)-1)]), _byid(uid_), maintainOffset=True)
    cmds.setAttr(_byid(rig_uid)+'.visibility', False)  # ao 474-475
    cmds.select(clear=True)
    return {'root': _byid(root_uid), 'surface': _byid(uid), 'skin': skin, 'wire': wire, 'periodic': periodic,
            'controls': [_byid(u) for u in controls], 'drivers': driver_paths, 'joints': [_byid(u) for u in bind],
            'fk': [_byid(u) for u in fk], 'main': _byid(_uid(main))}


def ribbonize(prefix='ribbon', control_count=5, joint_count=29, add_fk=False, deformer='skin', nodes=None):
    """ao_ribbonizer.ribbonize (213-571). Open surfaces with skin use jt.ribbon; periodic surfaces or the
    wire deformer use the native builder."""
    cmds = commands()
    name_value(prefix); count_value(control_count, 2); count_value(joint_count, 2)
    if deformer not in ('skin', 'wire'):
        raise ValueError('变形方式应为 skin 或 wire。')
    transform, shape = _surface(nodes)
    periodic = cmds.getAttr(shape+'.formU') == 2 or cmds.getAttr(shape+'.formV') == 2
    native = periodic or deformer == 'wire'
    if native:
        _editable(transform); _editable(shape)
        if any(cmds.nodeType(n) in ('skinCluster', 'wire') for n in cmds.listHistory(shape) or []):
            raise ValueError('来源曲面已有蒙皮或线变形器。用户应提供尚未变形的曲面。')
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
        if native:
            d = _native_ribbon(uid, prefix, control_count, joint_count, add_fk, deformer)
            out.changed = [d['root'], d['surface']]+d['joints']+d['controls']+d['fk']
            out.details.append(dict(d, swapped_uv=swapped, deformer=deformer))
            out.message = (f'已创建曲面拉伸绑定：{control_count} 个控制器，{joint_count} 个绑定骨骼，'
                           + ('周期曲面，' if d['periodic'] else '') + ('线变形器驱动曲面' if deformer == 'wire' else '蒙皮驱动曲面')
                           + ('，并添加 FK 控制器。' if d['fk'] else ('。U 方向闭合，FK 控制器被跳过。' if add_fk else '。')))
            return out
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
