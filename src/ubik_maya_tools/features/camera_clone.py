"""Clone a camera into a baked world-space camera (batch 024).

Source (read only, independently reimplemented): 克隆摄像机 (MSTools/特效/克隆摄像机.mel,
201 lines). copy_cam (lines 1-178) creates copy_<camera>, point and orient constrains it to the
source, connects focalLength, horizontalFilmAperture, verticalFilmAperture, lensSqueezeRatio and
shutterAngle, runs BakeSimulation and deletes the constraints; for a stereoRigTransform it also
clones the left and right cameras found through the horizontalFilmAperture connections.
"""
from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, by_uuid, shapes, transforms, uuid_of

LENS = ('focalLength', 'horizontalFilmAperture', 'verticalFilmAperture', 'lensSqueezeRatio', 'shutterAngle')


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _cameras(nodes):
    cmds = commands()
    result = []
    for node in transforms(nodes, message='请选择摄像机或立体摄像机组。'):
        if cmds.nodeType(node) == 'stereoRigTransform' or (shapes(node, 'camera') and
                                                           cmds.listRelatives(node, children=True, type='transform')):
            for shape in cmds.listRelatives(node, allDescendents=True, fullPath=True, type='camera') or []:
                result.append(cmds.listRelatives(shape, parent=True, fullPath=True)[0])
        if shapes(node, 'camera'):
            result.append(node)
    result = list(dict.fromkeys(result))
    if not result:
        raise ValueError('请选择摄像机或立体摄像机组。')
    return result


def clone_camera(start=None, end=None, nodes=None):
    """Create copy_<camera> at the world root with transform and lens attributes baked per frame."""
    cmds = commands()
    cameras = _cameras(nodes)
    start = cmds.playbackOptions(query=True, minTime=True) if start is None else start
    end = cmds.playbackOptions(query=True, maxTime=True) if end is None else end
    if end < start:
        raise ValueError('结束帧不能早于开始帧。')
    result = ModelingResult()
    with atomic_undo_group('克隆摄像机并烘焙', restore_selection=False):
        copies = []
        for camera in cameras:
            shape = shapes(camera, 'camera')[0]
            new, new_shape = cmds.camera()
            new = cmds.rename(new, 'copy_' + _short(camera))
            new_shape = cmds.rename(shapes(new, 'camera')[0], _short(new) + 'Shape')
            new_shape = shapes(new, 'camera')[0]
            cmds.setAttr(new + '.rotateOrder', cmds.getAttr(camera + '.rotateOrder'))
            for attr in ('nearClipPlane', 'farClipPlane', 'filmFit', 'overscan'):
                cmds.setAttr(new_shape + '.' + attr, cmds.getAttr(shape + '.' + attr))
            for attr in LENS:
                cmds.connectAttr(shape + '.' + attr, new_shape + '.' + attr, force=True)
            cmds.pointConstraint(camera, new)
            cmds.orientConstraint(camera, new)
            copies.append(uuid_of(new))
        plugs = []
        for copy_id in copies:
            node = by_uuid(copy_id)
            plugs += [f'{node}.{c}{a}' for c in 'tr' for a in 'xyz']
            plugs += [shapes(node, 'camera')[0] + '.' + attr for attr in LENS]
        cmds.bakeResults(plugs, time=(start, end), simulation=True, sampleBy=1, disableImplicitControl=True,
                         preserveOutsideKeys=False, sparseAnimCurveBake=False, minimizeRotation=True)
        for copy_id in copies:
            node = by_uuid(copy_id)
            constraints = cmds.listRelatives(node, type='constraint', fullPath=True) or []
            if constraints:
                cmds.delete(constraints)
            result.changed.append(by_uuid(copy_id))
        cmds.select(result.changed)
    result.message = f'已克隆并烘焙 {len(result.changed)} 个摄像机（{start:g}–{end:g} 帧）。'
    return result
