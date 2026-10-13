"""Solve Maya TRS channels from a desired local matrix and explicit transform data."""
import math


def compose_channels(values, settings):
    from maya.api import OpenMaya as om
    def translation(vector):
        item = om.MTransformationMatrix()
        item.setTranslation(om.MVector(*vector),om.MSpace.kTransform)
        return item.asMatrix()
    stretch = om.MTransformationMatrix()
    stretch.setScale(values['scale'],om.MSpace.kTransform)
    stretch.setShear(values['shear'],om.MSpace.kTransform)
    compensation = om.MTransformationMatrix()
    if settings['ssc']:
        compensation.setScale([1/v for v in settings['inverseScale']],om.MSpace.kTransform)
    rp,sp = settings['rotatePivot'],settings['scalePivot']
    return (translation([-v for v in sp])*stretch.asMatrix()*translation(sp)
            *translation(settings['scalePivotTranslate'])*translation([-v for v in rp])
            *om.MEulerRotation(*settings['rotateAxis']).asMatrix()
            *om.MEulerRotation(*values['rotate'],settings['rotateOrder']).asMatrix()
            *om.MEulerRotation(*settings['jointOrient']).asMatrix()*compensation.asMatrix()
            *translation(rp)*translation(settings['rotatePivotTranslate'])*translation(values['translate']))


def solve_channels(local, settings, previous=None):
    from maya.api import OpenMaya as om
    def translation(values):
        item = om.MTransformationMatrix()
        item.setTranslation(om.MVector(*values), om.MSpace.kTransform)
        return item.asMatrix()
    orient = om.MEulerRotation(*settings['jointOrient']).asMatrix()
    axis = om.MEulerRotation(*settings['rotateAxis']).asMatrix()
    compensate = om.MTransformationMatrix()
    if settings['ssc']:
        compensate.setScale([1 / v for v in settings['inverseScale']], om.MSpace.kTransform)
    # Strip joint orientation and inverse scale before decomposing scale/shear.
    reduced = om.MTransformationMatrix(local * compensate.asMatrix().inverse() * orient.inverse())
    scale = reduced.scale(om.MSpace.kTransform)
    shear = reduced.shear(om.MSpace.kTransform)
    rotation = om.MTransformationMatrix(axis.inverse() * reduced.rotation(asQuaternion=True).asMatrix()).rotation()
    rotation.reorderIt(settings['rotateOrder'])
    if previous is not None:
        rotation = rotation.closestSolution(om.MEulerRotation(*previous, settings['rotateOrder']))
    stretch = om.MTransformationMatrix()
    stretch.setScale(scale, om.MSpace.kTransform)
    stretch.setShear(shear, om.MSpace.kTransform)
    rp, sp = settings['rotatePivot'], settings['scalePivot']
    base = (translation([-v for v in sp]) * stretch.asMatrix() * translation(sp)
            * translation(settings['scalePivotTranslate']) * translation([-v for v in rp])
            * axis * rotation.asMatrix() * orient * compensate.asMatrix()
            * translation(rp) * translation(settings['rotatePivotTranslate']))
    position = [local[12+i] - base[12+i] for i in range(3)]
    result = dict(translate=position, rotate=list(rotation), scale=list(scale), shear=list(shear))
    if any(not math.isfinite(value) for values in result.values() for value in values):
        raise ValueError('变换矩阵无法分解为有限的通道数值。')
    return result
