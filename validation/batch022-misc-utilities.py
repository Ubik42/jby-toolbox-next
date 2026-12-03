import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import misc_utilities as misc, scene_names, scene_security, texture_rename

passed = []
TEMP = Path(tempfile.mkdtemp(prefix='ubik022_'))


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(name, call):
    try:
        call()
    except ValueError:
        check(name, True)
    else:
        raise AssertionError(name)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)


# name.fix_duplicates
new()
a, b = cmds.group(empty=True, name='grpA'), cmds.group(empty=True, name='grpB')
for parent in (a, b):
    cmds.parent(cmds.polyCube(name='box1', constructionHistory=False)[0], parent)
result = scene_names.fix_duplicate_names()
leaves = [n.rsplit('|', 1)[-1] for n in cmds.ls(dag=True, long=True)]
check('duplicates-renamed-unique', len(leaves) == len(set(leaves)) and len(result.changed) >= 2)
cmds.undo()
check('duplicates-undo', len(cmds.ls('box1')) == 2)
rejects('duplicates-bad-scope', lambda: scene_names.fix_duplicate_names(scope='bad'))

# name.remove_namespaces
new()
cmds.namespace(add='ns1'); cmds.namespace(add='inner', parent=':ns1')
cmds.createNode('transform', name='ns1:inner:thing'); cmds.createNode('transform', name='ns1:other')
scene_names.remove_namespaces()
check('namespaces-removed', cmds.objExists('|thing') and cmds.objExists('|other') and not cmds.namespace(exists=':ns1'))
cmds.undo()
check('namespaces-undo', cmds.objExists('ns1:inner:thing'))
new()
rejects('namespaces-none', scene_names.remove_namespaces)

# curve.lock_objects
new()
curve = cmds.curve(degree=1, point=[(0, 0, 0), (10, 0, 0)], name='path')
result = misc.lock_to_curve(curve=curve, target='joints', count=3, create_controls=True, constraint='parent')
joints = cmds.ls('path_joint*', type='joint', long=True)
check('curve-joints-follow', len(joints) == 3 and abs(cmds.xform(joints[2], q=True, ws=True, t=True)[0]-10) < 1e-4)
check('curve-controls-created', len(cmds.ls('path_con*', type='transform')) >= 3 and len(cmds.ls(type='pointOnCurveInfo')) == 3)
cmds.undo()
check('curve-undo', not cmds.ls(type='pointOnCurveInfo') and not cmds.ls(type='joint'))
cube = cmds.polyCube(constructionHistory=False)[0]
cmds.select(cube)
misc.lock_to_curve(curve=curve, target='objects', group_objects=True)
check('curve-object-middle', abs(cmds.xform(cube, q=True, ws=True, rp=True)[0]-5) < 1e-4)
rejects('curve-not-curve', lambda: misc.lock_to_curve(curve=cube))

# mesh.rock
for kind in ('boulder', 'quartz', 'stalagmite'):
    new()
    result = misc.create_rocks(rock_type=kind, count=3, seed=4)
    meshes = cmds.ls(type='mesh')
    check(f'rock-{kind}', len(result.changed) == (1 if kind == 'stalagmite' else 3) and meshes)
cmds.undo()
check('rock-undo', not cmds.ls(type='mesh'))
rejects('rock-bad-scale', lambda: misc.create_rocks(scale_min=2, scale_max=1))

# file.export_sequence
new()
cube = cmds.polyCube(name='seqBox')[0]
cmds.setKeyframe(cube + '.ty', time=1, value=0); cmds.setKeyframe(cube + '.ty', time=2, value=5)
cmds.select(cube)
out = TEMP/'seq'; out.mkdir()
misc.export_sequence(directory=str(out), base_name='box', file_format='obj', start=1, end=2)
check('export-files', (out/'box0.1.obj').exists() and (out/'box0.2.obj').exists())
check('export-restores-time-selection', cmds.currentTime(q=True) == 1 and cmds.ls(sl=True) == ['seqBox'])
rejects('export-no-overwrite', lambda: misc.export_sequence(directory=str(out), base_name='box', start=1, end=1))

# attribute.move_user
new()
node = cmds.createNode('transform', name='attrs')
for attr in ('xa', 'xb', 'xc'):
    cmds.addAttr(node, longName=attr, keyable=True)
cmds.setAttr(node + '.xb', 3)
misc.move_user_attributes(direction='up', attributes=['xb'], nodes=[node])
check('move-up', cmds.listAttr(node, userDefined=True) == ['xb', 'xa', 'xc'] and cmds.getAttr(node + '.xb') == 3)
misc.move_user_attributes(direction='down', attributes=['xb'], nodes=[node])
check('move-down', cmds.listAttr(node, userDefined=True) == ['xa', 'xb', 'xc'])
rejects('move-at-end', lambda: misc.move_user_attributes(direction='down', attributes=['xc'], nodes=[node]))

# transform.randomize
new()
nodes = [cmds.createNode('transform') for _ in range(5)]
misc.randomize_transforms(channel='scale', axes='xyz', minimum=2, maximum=3, uniform=True, seed=1, nodes=nodes)
values = [cmds.getAttr(n + '.scale')[0] for n in nodes]
check('random-scale-uniform', all(2 <= v[0] <= 3 and v[0] == v[1] == v[2] for v in values))
cmds.undo()
check('random-undo', all(cmds.getAttr(n + '.sx') == 1 for n in nodes))
cmds.setAttr(nodes[0] + '.tx', lock=True)
rejects('random-locked', lambda: misc.randomize_transforms(axes='x', nodes=nodes))

# select.random
cmds.select(nodes)
misc.random_select(mode='count', value=2, seed=3)
check('random-select-count', len(cmds.ls(sl=True)) == 2)
cmds.undo()
check('random-select-undo', len(cmds.ls(sl=True)) == 5)
rejects('random-select-too-many', lambda: misc.random_select(mode='count', value=5))

# attribute.channel_flags
new()
root = cmds.createNode('joint', name='root'); cmds.createNode('joint', name='child', parent=root)
misc.set_channel_flags(translate='hidden_locked', rotate='skip', scale='keyable_locked', visibility='hidden', hierarchy=True, nodes=[root])
check('channel-flags', cmds.getAttr('child.tx', lock=True) and not cmds.getAttr('child.tx', keyable=True)
      and cmds.getAttr('child.sx', keyable=True) and cmds.getAttr('child.sx', lock=True) and cmds.getAttr('child.rx', keyable=True))
cmds.undo()
check('channel-undo', not cmds.getAttr('child.tx', lock=True))
rejects('channel-all-skip', lambda: misc.set_channel_flags('skip', 'skip', 'skip', 'skip', nodes=[root]))

# attribute.toggle_visibility
new()
cube = cmds.polyCube()[0]
misc.toggle_visibility(nodes=[cube])
check('visibility-toggled-locked', not cmds.getAttr(cube + '.v') and cmds.getAttr(cube + '.v', lock=True))
cmds.undo()
check('visibility-undo', cmds.getAttr(cube + '.v') and not cmds.getAttr(cube + '.v', lock=True))
misc.toggle_visibility(shapes=True, lock=False, nodes=[cube])
check('visibility-shape', not cmds.getAttr(cmds.listRelatives(cube, shapes=True)[0] + '.v'))
loc = cmds.spaceLocator()[0]
cmds.connectAttr(cube + '.tx', loc + '.v')
rejects('visibility-connected', lambda: misc.toggle_visibility(nodes=[loc]))

# mesh.fix_far_smooth
new()
far = cmds.polyCube(name='far')[0]
cmds.polySmooth(far, divisions=1)
cmds.move(100000, 0, 100000, far + '.vtx[*]', relative=True)
result = misc.fix_far_smooth(nodes=[far])
copy = result.changed[0]
check('far-copy-near-origin-local', max(abs(v) for v in cmds.xform(copy + '.vtx[0]', q=True, os=True, t=True)) < 1e-3)
check('far-copy-world-match', all(abs(x-y) < 1e-2 for x, y in zip(cmds.exactWorldBoundingBox(copy), cmds.exactWorldBoundingBox(far))))
check('far-original-hidden-smooth-off', not cmds.getAttr(far + '.v') and cmds.getAttr(cmds.ls(type='polySmoothFace')[0] + '.divisions') == 0)
cmds.move(0, 5, 0, far + '.vtx[0]', relative=True)
check('far-copy-follows', abs(cmds.pointPosition(copy + '.vtx[0]', world=True)[1]-cmds.pointPosition(far + '.vtx[0]', world=True)[1]) < 1e-2)
cmds.undo(); cmds.undo()
check('far-undo', not cmds.ls('far_fix') and cmds.getAttr(far + '.v'))
rejects('far-not-mesh', lambda: misc.fix_far_smooth(nodes=[cmds.createNode('transform')]))

# mesh.select_duplicate_faces
new()
a = cmds.polyPlane(subdivisionsX=1, subdivisionsY=1)[0]
b = cmds.polyPlane(subdivisionsX=1, subdivisionsY=1)[0]
merged = cmds.polyUnite(a, b, constructionHistory=False)[0]
cmds.select(merged)
result = misc.select_duplicate_faces()
check('duplicate-faces', cmds.ls(sl=True, flatten=True) == [merged + '.f[1]'] or len(result.changed) == 1)
cmds.undo()
check('duplicate-faces-undo', cmds.ls(sl=True) == [merged])
rejects('duplicate-faces-bad-decimals', lambda: misc.select_duplicate_faces(decimals=20))

# file.open_project_folder
cmds.workspace(str(TEMP), openWorkspace=True)
(TEMP/'images').mkdir(exist_ok=True)
result = misc.open_project_folder(open_folder=False)
check('project-folders', 'images' in result.details['folders'])
rejects('project-missing-folder', lambda: misc.open_project_folder(folder='nope', open_folder=False))

# security.scan_scene_scripts
new()
cmds.scriptNode(scriptType=1, beforeScript='global proc fuck_All_U(){}', name='UI_Mel_Configuration_think_a', sourceType='mel')
cmds.scriptNode(scriptType=0, beforeScript='print "ok";', name='harmless', sourceType='mel')
cmds.lockNode('UI_Mel_Configuration_think_a', lock=True)
report = scene_security.scan_scene_scripts()
check('scene-script-report-only', len(report.changed) == 1 and cmds.objExists('UI_Mel_Configuration_think_a'))
scene_security.scan_scene_scripts(remove=True)
check('scene-script-removed', not cmds.objExists('UI_Mel_Configuration_think_a') and cmds.objExists('harmless'))
cmds.undo()
check('scene-script-undo', cmds.objExists('UI_Mel_Configuration_think_a'))

# security.scan_user_scripts
scripts = TEMP/'scripts'; scripts.mkdir()
(scripts/'userSetup.mel').write_text('global int $PuTianTongQing = 1;', encoding='utf-8')
(scripts/'tool.py').write_text('open("a").write("b")', encoding='utf-8')
report = scene_security.scan_user_scripts(directories=[str(scripts)])
check('user-scripts-report-only', report.changed == [str(scripts/'userSetup.mel')] and (scripts/'userSetup.mel').exists())
scene_security.scan_user_scripts(directories=[str(scripts)], quarantine=True)
check('user-scripts-quarantine', not (scripts/'userSetup.mel').exists() and (scripts/'userSetup.mel.ubik_quarantine').exists())
rejects('user-scripts-missing-dir', lambda: scene_security.scan_user_scripts(directories=[str(TEMP/'none')]))

# security.scan_ma_files
mas = TEMP/'ma'; (mas/'sub').mkdir(parents=True)
infected = ('//Maya ASCII 2025 scene\ncreateNode transform -n "keep";\ncreateNode script -n "uiConfigurationScriptNode";\n'
            '\tsetAttr ".b" -type "string" "print 1;";\ncreateNode script -n "x";\n\tsetAttr ".b" -type "string" '
            '"fopen fprint fclose";\nselect -ne :time1;\n')
(mas/'sub'/'bad.ma').write_text(infected, encoding='utf-8')
(mas/'good.ma').write_text('//Maya ASCII\ncreateNode transform -n "a";\n', encoding='utf-8')
report = scene_security.scan_ma_files(directory=str(mas))
check('ma-scan-report', report.changed == [str(mas/'sub'/'bad.ma')] and (mas/'sub'/'bad.ma').read_text(encoding='utf-8') == infected)
check('ma-scan-nonrecursive', not scene_security.scan_ma_files(directory=str(mas), recursive=False).changed)
scene_security.scan_ma_files(directory=str(mas), fix=True)
cleaned = (mas/'sub'/'bad.ma').read_text(encoding='utf-8')
check('ma-fix', 'fopen' not in cleaned and 'uiConfigurationScriptNode' in cleaned and (mas/'sub'/'bad.ma.putiantongqing').exists())
rejects('ma-missing-dir', lambda: scene_security.scan_ma_files(directory=str(TEMP/'none')))

# file.rename_textures
new()
tex = TEMP/'tex'; tex.mkdir()
(tex/'diffuse.png').write_bytes(b'png')
(tex/'bump.png').write_bytes(b'png')
sphere = cmds.polySphere()[0]
shader = cmds.shadingNode('standardSurface', asShader=True)
sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
cmds.connectAttr(shader + '.outColor', sg + '.surfaceShader')
cmds.sets(sphere, edit=True, forceElement=sg)
color = cmds.shadingNode('file', asTexture=True); cmds.setAttr(color + '.fileTextureName', str(tex/'diffuse.png'), type='string')
cmds.connectAttr(color + '.outColor', shader + '.baseColor')
bump_file = cmds.shadingNode('file', asTexture=True); cmds.setAttr(bump_file + '.fileTextureName', str(tex/'bump.png'), type='string')
bump = cmds.shadingNode('bump2d', asUtility=True)
cmds.connectAttr(bump_file + '.outAlpha', bump + '.bumpValue'); cmds.connectAttr(bump + '.outNormal', shader + '.normalCamera')
cmds.select(sphere)
preview = texture_rename.rename_textures(template='Prj_Hero_Body_Attr', preview=True)
check('texture-preview', not (tex/'Prj_Hero_Body_BaseColor.png').exists() and len(preview.changed) == 2)
texture_rename.rename_textures(template='Prj_Hero_Body_Attr')
check('texture-copied', (tex/'Prj_Hero_Body_BaseColor.png').exists() and (tex/'Prj_Hero_Body_Bump.png').exists() and (tex/'diffuse.png').exists())
check('texture-node-path', cmds.getAttr(color + '.fileTextureName').endswith('Prj_Hero_Body_BaseColor.png'))
cmds.undo()
check('texture-undo-path', cmds.getAttr(color + '.fileTextureName').endswith('diffuse.png'))
rejects('texture-existing-target', lambda: texture_rename.rename_textures(template='Prj_Hero_Body_Attr'))

shutil.rmtree(TEMP, ignore_errors=True)
(ROOT/'reports/validation/batch022-misc-utilities.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
