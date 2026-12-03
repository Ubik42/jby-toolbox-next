"""Light arrays on NURBS carriers, rebuilt from animate8/渲染/灯光创建工具.mel (老船, animate8.com).

Original procedures: gtLightRendering 141-155 (carrier render flags), gtConnectLight 157-548 (control
attributes on the carrier drive every light shape, intensity 3/n), gtLightscylinder 550-656,
gtLightsSphere 659-788, gtLightsplane 790-888. Lights sit at the carrier CVs; sphere and cylinder lights
aim -Z at the carrier centre. This version reads unique CV positions instead of fixed CV index loops.
"""
from ..host.scene import atomic_undo_group, commands
from .render_tools import RenderResult

LIGHT_TYPES = ('directional', 'point', 'spot', 'ambient', 'area', 'volume')
# carrier attribute -> (light attribute, type, default); only attributes the light shape owns are created
CONTROLS = (
    ('lightColor', 'color', 'float3', 1.0), ('intensity', 'intensity', 'float', None),
    ('emitDiffuse', 'emitDiffuse', 'bool', 1), ('emitSpecular', 'emitSpecular', 'bool', 1),
    ('ambientShade', 'ambientShade', 'float', .45), ('coneAngle', 'coneAngle', 'float', 60.),
    ('penumbraAngle', 'penumbraAngle', 'float', 10.), ('dropoff', 'dropoff', 'float', 5.),
    ('shadowColor', 'shadowColor', 'float3', 0.0), ('useRayTraceShadows', 'useRayTraceShadows', 'bool', 0),
    ('lightRadius', 'lightRadius', 'float', 5.), ('lightAngle', 'lightAngle', 'float', 5.),
    ('shadowRadius', 'shadowRadius', 'float', 5.), ('shadowRays', 'shadowRays', 'long', 8),
    ('rayDepthLimit', 'rayDepthLimit', 'long', 1), ('useDepthMapShadows', 'useDepthMapShadows', 'bool', 1),
    ('useMidDistDmap', 'useMidDistDmap', 'bool', 1), ('useDmapAutoFocus', 'useDmapAutoFocus', 'bool', 1),
    ('dmapResolution', 'dmapResolution', 'long', 512), ('dmapFilterSize', 'dmapFilterSize', 'float', 6.),
    ('dmapBias', 'dmapBias', 'float', .01), ('dmapFocus', 'dmapFocus', 'float', 90.),
    ('dmapWidthFocus', 'dmapWidthFocus', 'float', 90.), ('centerOfIllumination', 'centerOfIllumination', 'float', 5.),
)
CARRIER_FLAGS = (('castsShadows', 0), ('receiveShadows', 0), ('motionBlur', 0), ('smoothShading', 0),
                 ('visibleInReflections', 0), ('visibleInRefractions', 0), ('doubleSided', 0),
                 ('opposite', 1), ('primaryVisibility', 0))


def _make_light(cmds, light_type):
    if light_type == 'directional':
        shape = cmds.directionalLight()
    elif light_type == 'point':
        shape = cmds.pointLight()
    elif light_type == 'spot':
        shape = cmds.spotLight(coneAngle=40)
    elif light_type == 'ambient':
        shape = cmds.ambientLight(ambientShade=.45)
    else:
        shape = cmds.shadingNode(light_type + 'Light', asLight=True)
        shape = (cmds.listRelatives(shape, shapes=True, fullPath=True) or [shape])[0]
    return cmds.listRelatives(shape, parent=True, fullPath=True)[0]


def _cv_positions(cmds, surface, tolerance):
    shape = cmds.listRelatives(surface, shapes=True, fullPath=True)[0]
    unique = []
    points = [cmds.pointPosition(cv, world=True) for cv in cmds.ls(shape + '.cv[*][*]', flatten=True)]
    for p in points:
        if all(sum((a - b) ** 2 for a, b in zip(p, q)) > tolerance ** 2 for q in unique):
            unique.append(p)
    return unique


def create_light_array(shape='sphere', light_type='directional', size=10., ratio=1., height=2., u_count=6, v_count=6,
                       bottom=True, name='sky', nodes=None):
    """Create a carrier surface with one light per CV and shared control attributes on the carrier."""
    cmds = commands()
    if shape not in ('sphere', 'plane', 'cylinder'):
        raise ValueError('载体形状只能是 sphere、plane 或 cylinder。')
    if light_type not in LIGHT_TYPES:
        raise ValueError('灯光类型只能是 ' + '、'.join(LIGHT_TYPES) + '。')
    u_count, v_count, size = int(u_count), int(v_count), float(size)
    if u_count < 4 or v_count < 4 or u_count > 40 or v_count > 40:
        raise ValueError('U、V 段数应在 4 到 40 之间。')
    if size <= 0 or ratio <= 0 or height <= 0:
        raise ValueError('尺寸、长宽比和高度应大于 0。')
    base = (name or 'sky').split('_')[0]
    carrier_name = base + 'SkyLights'
    if not base.isidentifier() or cmds.objExists(carrier_name):
        raise ValueError(f'名称无效或 {carrier_name} 已存在，请换一个名称。')
    result = RenderResult()
    with atomic_undo_group('创建灯光阵列', restore_selection=False):
        if shape == 'sphere':  # gtLightsSphere 682
            carrier = cmds.sphere(radius=size, sections=v_count, spans=u_count - 3, degree=3, axis=(0, 1, 0),
                                  name=carrier_name, constructionHistory=False)[0]
        elif shape == 'plane':  # gtLightsplane 813
            carrier = cmds.nurbsPlane(width=size, lengthRatio=ratio, degree=3, axis=(0, 1, 0), patchesU=u_count - 3,
                                      patchesV=v_count - 3, name=carrier_name, constructionHistory=False)[0]
        else:  # gtLightscylinder 574
            carrier = cmds.cylinder(radius=size, heightRatio=height, sections=v_count, spans=u_count - 3, degree=3,
                                    axis=(0, 1, 0), name=carrier_name, constructionHistory=False)[0]
        carrier = cmds.ls(carrier, long=True)[0]
        points = _cv_positions(cmds, carrier, size * 1e-4)
        if shape == 'sphere' and not bottom:
            points = [p for p in points if p[1] >= -size * 1e-4]  # upper half only (lines 752-768)
        lights = []
        for index, point in enumerate(points, 1):
            light = _make_light(cmds, light_type)
            light = cmds.rename(light, f'{base}_light{index}')
            if light_type in ('area', 'volume'):
                cmds.setAttr(light + '.scale', size / 5, size / 5, size / 5)
            cmds.xform(light, worldSpace=True, translation=point)
            if shape == 'plane':
                if light_type in ('directional', 'spot', 'area'):
                    cmds.setAttr(light + '.rotateX', 90)  # gtLightsplane 821, 838, 851
            else:
                constraint = cmds.aimConstraint(carrier, light, aimVector=(0, 0, -1), upVector=(0, 1, 0),
                                                worldUpType='vector', worldUpVector=(0, 1, 0))
                cmds.delete(constraint)
            lights.append(cmds.parent(light, carrier)[0])
        lights = cmds.ls(lights, long=True)
        light_shapes = [cmds.listRelatives(l, shapes=True, fullPath=True)[0] for l in lights]
        first = light_shapes[0]
        for control, attr, kind, default in CONTROLS:
            if not cmds.attributeQuery(attr, node=first, exists=True):
                continue
            if default is None:
                default = 3.0 / len(lights)  # gtConnectLight 195
            if kind == 'float3':
                cmds.addAttr(carrier, longName=control, attributeType='float3', usedAsColor=True)
                for c in 'RGB':
                    cmds.addAttr(carrier, longName=control + c, attributeType='float', defaultValue=default, parent=control)
            else:
                cmds.addAttr(carrier, longName=control, attributeType=kind, defaultValue=default, keyable=True)
            for light_shape in light_shapes:
                cmds.connectAttr(carrier + '.' + control, light_shape + '.' + attr, force=True)
        if light_type in ('area', 'volume'):  # lightScale drives transform scale (lines 391-399)
            cmds.addAttr(carrier, longName='lightScale', attributeType='float', defaultValue=size / 5, keyable=True)
            for light in lights:
                for axis in 'XYZ':
                    cmds.connectAttr(carrier + '.lightScale', light + '.scale' + axis, force=True)
        carrier_shape = cmds.listRelatives(carrier, shapes=True, fullPath=True)[0]
        for attr, value in CARRIER_FLAGS:
            cmds.setAttr(carrier_shape + '.' + attr, 0 if attr == 'opposite' and shape == 'plane' else value)
        cmds.select(carrier, replace=True)
    result.changed = [carrier] + lights
    result.details = [{'carrier': carrier, 'lights': len(lights), 'type': light_type}]
    result.message = f'工具在 {carrier} 上创建了 {len(lights)} 个{light_type}灯光，控制属性位于载体上。'
    return result
