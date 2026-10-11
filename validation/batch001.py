"""Validate first-batch scene results and Undo using Maya 2025 standalone."""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


def run_checks(cmds):
    from ubik_maya_tools.features import general as tools
    passed = []
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True)
    root = cmds.group(empty=True, name='controllerRoot')
    ctrl = cmds.curve(name='control', degree=1, point=[(-1, 0, 0), (1, 0, 0), (1, 1, 0)])
    cmds.parent(ctrl, root)
    ctrl = cmds.ls(ctrl, long=True)[0]
    shape = cmds.listRelatives(ctrl, shapes=True, fullPath=True)[0]
    child = cmds.circle(name='childControl', constructionHistory=False)[0]
    cmds.parent(child, ctrl)
    child = cmds.ls(child, long=True)[0]
    child_shape = cmds.listRelatives(child, shapes=True, fullPath=True)[0]
    second_shape = cmds.curve(name='secondCurve', degree=1, point=[(0, 0, 0), (0, 1, 0)])
    extra = cmds.listRelatives(second_shape, shapes=True, fullPath=True)[0]
    cmds.parent(extra, ctrl, shape=True, relative=True)
    cmds.delete(second_shape)
    shapes = cmds.listRelatives(ctrl, shapes=True, fullPath=True)
    cmds.select(ctrl)
    before = cmds.getAttr(shape + '.overrideColor')
    result = tools.set_controller_color(13)
    assert len(result.changed) == 2 and not result.skipped
    assert all(cmds.getAttr(s + '.overrideColor') == 13 for s in shapes)
    assert cmds.ls(selection=True, long=True) == [ctrl]
    cmds.undo()
    assert cmds.getAttr(shape + '.overrideColor') == before
    passed.append('controller-color-multiple-shapes-selection-and-undo')

    result = tools.select_child_controllers([root, ctrl])
    assert set(result.changed) == {ctrl, child}
    assert len(result.changed) == 2
    cmds.undo()
    assert cmds.ls(selection=True, long=True) == [ctrl]
    passed.append('descendant-controllers-deduplication-and-undo')

    cmds.addAttr(ctrl, longName='amount', attributeType='double', defaultValue=0.25, keyable=True)
    cmds.addAttr(ctrl, longName='vectorValue', attributeType='double3')
    for suffix, default in zip('XYZ', (1, 2, 3)):
        cmds.addAttr(ctrl, longName='vectorValue' + suffix, attributeType='double', parent='vectorValue', defaultValue=default)
    cmds.setAttr(ctrl + '.amount', 8)
    cmds.setAttr(ctrl + '.vectorValue', 8, 8, 8, type='double3')
    cmds.setAttr(ctrl + '.translateX', lock=True)
    driver = cmds.createNode('transform', name='driver')
    cmds.connectAttr(driver + '.translateY', ctrl + '.translateY')
    result = tools.reset_attributes([ctrl], ['amount', 'vectorValue', 'translateX', 'translateY'])
    assert cmds.getAttr(ctrl + '.amount') == 0.25
    assert cmds.getAttr(ctrl + '.vectorValue')[0] == (1, 2, 3)
    assert len(result.skipped) == 2
    cmds.undo()
    assert cmds.getAttr(ctrl + '.amount') == 8
    assert cmds.getAttr(ctrl + '.vectorValue')[0] == (8, 8, 8)
    passed.append('numeric-and-compound-defaults-lock-connection-and-undo')

    before_points = cmds.xform(shape + '.cv[*]', query=True, objectSpace=True, translation=True)
    before_transform = cmds.xform(ctrl, query=True, objectSpace=True, matrix=True)
    result = tools.scale_controller_shapes(2, [ctrl])
    assert len(result.changed) == 2
    after = cmds.xform(shape + '.cv[*]', query=True, objectSpace=True, translation=True)
    assert all(abs(a - b * 2) < 1e-8 for a, b in zip(after, before_points))
    assert cmds.xform(ctrl, query=True, objectSpace=True, matrix=True) == before_transform
    cmds.undo()
    assert cmds.xform(shape + '.cv[*]', query=True, objectSpace=True, translation=True) == before_points
    passed.append('curve-cv-scale-preserves-transform-and-undo')

    result = tools.set_node_locked(True, [ctrl], descendants=True)
    assert result.changed and all(cmds.lockNode(n, query=True, lock=True)[0] for n in result.changed)
    cmds.undo()
    assert not any(cmds.lockNode(n, query=True, lock=True)[0] for n in result.changed)
    cmds.lockNode(ctrl, lock=True)
    tools.set_node_locked(False, [ctrl])
    assert not cmds.lockNode(ctrl, query=True, lock=True)[0]
    cmds.undo()
    assert cmds.lockNode(ctrl, query=True, lock=True)[0]
    cmds.lockNode(ctrl, lock=False)
    passed.append('recursive-node-lock-unlock-and-undo')

    cmds.select(clear=True)
    j1 = cmds.joint(name='boneA', position=(0, 0, 0))
    j2 = cmds.joint(name='boneB', position=(2, 0, 0))
    tools.set_joint_display(2, [j1], descendants=True)
    assert cmds.getAttr(j1 + '.drawStyle') == 2 and cmds.getAttr(j2 + '.drawStyle') == 2
    cmds.undo()
    assert cmds.getAttr(j1 + '.drawStyle') == 0 and cmds.getAttr(j2 + '.drawStyle') == 0
    passed.append('recursive-joint-display-and-undo')

    result = tools.add_numeric_attributes(['weight', 'amount'], [ctrl], default=0.5, minimum=0, maximum=1)
    assert len(result.changed) == 1 and len(result.skipped) == 1
    assert cmds.getAttr(ctrl + '.weight') == 0.5
    assert cmds.attributeQuery('weight', node=ctrl, minimum=True) == [0]
    cmds.undo()
    assert not cmds.objExists(ctrl + '.weight') and cmds.getAttr(ctrl + '.amount') == 8
    tools.add_numeric_attributes(['steps'], [ctrl], kind='long', default=2)
    assert cmds.getAttr(ctrl + '.steps', type=True) == 'long'
    cmds.undo()
    tools.add_numeric_attributes(['enabled'], [ctrl], kind='bool', default=1)
    assert cmds.getAttr(ctrl + '.enabled') == 1
    cmds.undo()
    passed.append('numeric-types-range-existing-attribute-and-undo')

    target = cmds.createNode('transform', name='target')
    prior = cmds.createNode('transform', name='priorDriver')
    cmds.connectAttr(prior + '.translateX', target + '.translateX')
    result = tools.connect_attributes(driver + '.translateX', 'translateX', [target])
    assert not result.changed and result.skipped
    result = tools.connect_attributes(driver + '.translateX', 'translateX', [target], replace=True)
    assert len(result.changed) == 1
    cmds.setAttr(driver + '.translateX', 5)
    assert cmds.getAttr(target + '.translateX') == 5
    cmds.undo()  # Undo the driver's last value edit.
    cmds.undo()  # Undo the complete tool connection, restoring the prior input.
    assert cmds.isConnected(prior + '.translateX', target + '.translateX')
    result = tools.connect_attributes(driver + '.translateX', 'translateX', [driver])
    assert result.skipped and not result.changed
    passed.append('numeric-connection-existing-input-self-connection-and-undo')

    for call in (lambda: tools.set_controller_color(32, [ctrl]),
                 lambda: tools.scale_controller_shapes(float('nan'), [ctrl]),
                 lambda: tools.add_numeric_attributes(['bad name'], [ctrl]),
                 lambda: tools.set_controller_color(6, [])):
        try:
            call()
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid input accepted')
    parent2 = cmds.group(empty=True, name='otherRoot')
    cmds.createNode('transform', name='control', parent=parent2)
    try:
        tools.set_node_locked(True, ['control'])
    except ValueError:
        pass
    else:
        raise AssertionError('Ambiguous node accepted')
    passed.append('invalid-input-and-ambiguous-name-preflight')
    cmds.connectAttr(driver + '.translateX', target + '.translateY')
    result = tools.connect_attributes(target + '.translateX', 'translateY', [driver])
    assert not result.changed and result.skipped
    passed.append('dependency-cycle-rejected')
    reference_scene = ROOT / 'work' / 'validation' / 'reference.ma'
    reference_scene.parent.mkdir(parents=True, exist_ok=True)
    cmds.select(child)
    cmds.file(str(reference_scene), exportSelected=True, force=True, type='mayaAscii')
    cmds.file(str(reference_scene), reference=True, namespace='external')
    ref = cmds.ls('external:childControl', long=True)[0]
    result = tools.set_controller_color(10, [ref])
    assert not result.changed and result.skipped
    passed.append('referenced-controller-preserved')
    scene = ROOT / 'work' / 'validation' / 'batch001.ma'
    scene.parent.mkdir(parents=True, exist_ok=True)
    cmds.file(rename=str(scene))
    cmds.file(save=True, type='mayaAscii')
    return passed, str(scene)


def main():
    print('Loading Maya standalone', flush=True)
    import maya.standalone
    report = {'batch': '001-general-utilities', 'status': 'failed', 'passed': []}
    initialized = False
    try:
        print('Initializing Maya standalone', flush=True)
        maya.standalone.initialize(name='python')
        initialized = True
        print('Maya initialized', flush=True)
        from maya import cmds
        report['maya_version'] = cmds.about(version=True)
        report['maya_api_version'] = cmds.about(apiVersion=True)
        assert report['maya_version'] == '2025'
        report['passed'], report['scene'] = run_checks(cmds)
        report['status'] = 'passed'
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        target = ROOT / 'reports' / 'validation' / 'batch001.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if initialized:
            maya.standalone.uninitialize()


if __name__ == '__main__':
    main()
