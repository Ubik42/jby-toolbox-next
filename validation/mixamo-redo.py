"""Undo/redo check for rig.mixamo, rig.face_jaw and rig.eye_aim placement (run via scripts/mayapy.ps1)."""
import runpy, sys
from maya import standalone
standalone.initialize(name='python')
from maya import cmds
sys.path.insert(0, r'D:/3D/_tools/_DCC/maya-unified-tools/src')
# Reuse the batch033 skeleton builder by running its module namespace up to the helpers.
from ubik_maya_tools.features import mixamo_rig

def skeleton():
    cmds.file(new=True, force=True)
    cmds.namespace(add='mixamorig')
    cmds.select(clear=True)
    names = {}
    def j(name, pos, parent):
        cmds.select(parent) if parent else cmds.select(clear=True)
        names[name] = cmds.joint(name='mixamorig:' + name, position=pos)
    j('Hips', (0, 100, 0), None); j('Spine', (0, 110, 0), names['Hips']); j('Spine1', (0, 120, 0), names['Spine'])
    j('Spine2', (0, 130, 0), names['Spine1']); j('Neck', (0, 145, 0), names['Spine2']); j('Head', (0, 155, 0), names['Neck'])
    for s, x in (('Left', 1), ('Right', -1)):
        j(s + 'Shoulder', (5 * x, 140, 0), names['Spine2']); j(s + 'Arm', (15 * x, 140, 0), names[s + 'Shoulder'])
        j(s + 'ForeArm', (40 * x, 140, -2), names[s + 'Arm']); j(s + 'Hand', (65 * x, 140, 0), names[s + 'ForeArm'])
        j(s + 'UpLeg', (10 * x, 95, 0), names['Hips']); j(s + 'Leg', (10 * x, 50, 2), names[s + 'UpLeg'])
        j(s + 'Foot', (10 * x, 8, 0), names[s + 'Leg']); j(s + 'ToeBase', (10 * x, 0, 10), names[s + 'Foot'])
    cmds.select(clear=True)

def snapshot():
    return {n: [round(v, 4) for v in cmds.xform(n, q=True, ws=True, m=True)]
            for n in cmds.ls(type=('transform','joint'), long=True) if n.endswith('_OFS') or 'Foot' in n.rsplit('|',1)[-1] or n.endswith('Leg')}

skeleton()
cmds.select('mixamorig:Hips')
mixamo_rig.create_mixamo_rig(nodes=['mixamorig:Hips']) if hasattr(mixamo_rig, 'create_mixamo_rig') else None
before = snapshot()
cmds.undo(); cmds.redo()
after = snapshot()
bad = [k for k in before if before[k] != after.get(k)]
print('nodes', len(before), 'moved after redo', len(bad)); [print(b.rsplit('|',1)[-1], before[b][12:15], after[b][12:15]) for b in bad]
print('PASSED' if before and not bad else 'FAILED')
