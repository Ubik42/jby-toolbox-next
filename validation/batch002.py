"""Maya 2025 rename identity, controller data, selection and Undo validation."""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))


def check_scene(cmds):
    from ubik_maya_tools.features.rename import preview_rename, apply_rename, rename_nodes, select_by_name
    from ubik_maya_tools.features.controllers import replace_controller_shapes
    passed = []
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True)
    parent = cmds.createNode('transform', name='parent')
    child = cmds.createNode('transform', name='child', parent=parent)
    parent = cmds.ls(parent, long=True)[0]
    child = cmds.ls(child, long=True)[0]
    identity = cmds.ls(child, uuid=True)[0]
    cmds.select([parent, child])
    plan = preview_rename(mode='prefix', text='rig_', scope='hierarchy')
    assert not cmds.objExists('rig_parent')
    result = apply_rename(plan)
    assert cmds.objExists('|rig_parent|rig_child')
    assert set(cmds.ls(selection=True, long=True)) == set(result.changed)
    assert cmds.ls(identity, long=True)[0] == '|rig_parent|rig_child'
    cmds.undo()
    assert cmds.objExists(parent) and cmds.objExists(child)
    passed.append('hierarchy-preview-identity-selection-and-undo')

    cmds.namespace(add='char')
    nodes = [cmds.createNode('transform', name=f'char:item{i}') for i in range(28)]
    result = rename_nodes(nodes=nodes, mode='number', text='finger', lettering=True)
    assert cmds.objExists('char:finger_A') and cmds.objExists('char:finger_AB')
    assert len(result.changed) == 28
    cmds.undo()
    result = rename_nodes(nodes=nodes[:2], mode='number', text='part', start=8, padding=3)
    assert cmds.objExists('char:part_008') and cmds.objExists('char:part_009')
    cmds.undo()
    rename_nodes(nodes=nodes[:1], mode='suffix', text='_Ctrl')
    assert cmds.objExists('char:item0_Ctrl')
    cmds.undo()
    rename_nodes(nodes=nodes[:1], mode='replace', text='item', replacement='body')
    assert cmds.objExists('char:body0')
    cmds.undo()
    rename_nodes(nodes=nodes[:1], mode='trim', trim_start=1, trim_end=0)
    assert cmds.objExists('char:tem0')
    cmds.undo()
    pasted = cmds.createNode('transform', name='pasted__asset')
    rename_nodes(nodes=[pasted], mode='remove_pasted')
    assert cmds.objExists('asset')
    cmds.undo()
    passed.append('namespace-number-letter-prefix-suffix-replace-trim-and-pasted')

    cmds.createNode('transform', name='occupied')
    for kwargs in [dict(mode='replace', text='parent', replacement='occupied'),
                   dict(mode='trim', trim_start=99), dict(mode='number', text='bad name')]:
        try:
            preview_rename(nodes=[parent], **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid or colliding rename accepted')
    plan = preview_rename(nodes=[parent], mode='prefix', text='new_')
    cmds.rename(parent, 'changedOutsideTool')
    try:
        apply_rename(plan)
    except ValueError:
        pass
    else:
        raise AssertionError('Stale rename plan accepted')
    parent = cmds.rename('changedOutsideTool', 'parent')
    result = select_by_name('char:item*')
    assert len(result.changed) == 28
    cmds.undo()
    passed.append('name-conflict-invalid-name-stale-plan-and-pattern-selection')

    source = cmds.curve(name='sourceControl', degree=1, point=[(-2, 0, 0), (2, 0, 0), (0, 2, 0)])
    extra = cmds.curve(name='extraSource', degree=1, point=[(0, 0, -3), (0, 0, 3)])
    extra_shape = cmds.listRelatives(extra, shapes=True, fullPath=True)[0]
    cmds.parent(extra_shape, source, relative=True, shape=True)
    cmds.delete(extra)
    source_shapes = cmds.listRelatives(source, shapes=True, fullPath=True)
    source_data = [cmds.xform(s+'.cv[*]',query=True,objectSpace=True,translation=True) for s in source_shapes]
    target = cmds.circle(name='targetControl', constructionHistory=False)[0]
    old_shape = cmds.listRelatives(target, shapes=True, fullPath=True)[0]
    old_id = cmds.ls(old_shape, uuid=True)[0]
    driver = cmds.createNode('transform', name='displayDriver')
    cmds.addAttr(driver, longName='show', attributeType='bool', defaultValue=1)
    cmds.connectAttr(driver+'.show',old_shape+'.visibility')
    cmds.setAttr(old_shape+'.overrideEnabled',1)
    cmds.setAttr(old_shape+'.overrideColor',13)
    cmds.setAttr(target+'.translateX',7)
    cmds.addAttr(target,longName='customWeight',attributeType='double',defaultValue=0.7)
    matrix = cmds.xform(target, query=True, matrix=True, worldSpace=True)
    cmds.select(target)
    result = replace_controller_shapes(source)
    assert result.changed and not result.skipped, result
    shapes = cmds.listRelatives(target, shapes=True, fullPath=True)
    assert len(shapes)==2
    new_data = [cmds.xform(s+'.cv[*]',query=True,objectSpace=True,translation=True) for s in shapes]
    assert source_data == new_data, (source_data,new_data)
    assert cmds.xform(target,query=True,matrix=True,worldSpace=True)==matrix
    assert cmds.getAttr(target+'.customWeight')==0.7
    assert all(cmds.isConnected(driver+'.show',s+'.visibility') for s in shapes)
    assert all(cmds.getAttr(s+'.overrideColor')==13 for s in shapes)
    assert cmds.ls(selection=True,long=True)==cmds.ls(target,long=True)
    cmds.undo()
    assert cmds.ls(old_id,long=True) and len(cmds.listRelatives(target,shapes=True))==1
    assert cmds.isConnected(driver+'.show',cmds.ls(old_id,long=True)[0]+'.visibility')
    passed.append('multiple-curve-replacement-display-wiring-custom-transform-selection-and-undo')
    old_shape=cmds.ls(old_id,long=True)[0]
    receiver=cmds.createNode('transform',name='geometryConsumer')
    cmds.addAttr(receiver,longName='shapeData',dataType='nurbsCurve')
    cmds.connectAttr(old_shape+'.local',receiver+'.shapeData')
    result=replace_controller_shapes(source,[target])
    assert result.skipped and not result.changed
    assert cmds.isConnected(old_shape+'.local',receiver+'.shapeData')
    passed.append('curve-output-dependencies-preserved')
    scene=ROOT/'work/validation/batch002.ma'
    cmds.file(rename=str(scene))
    cmds.file(save=True,type='mayaAscii')
    return passed,str(scene)


def main():
    import maya.standalone
    initialized=False
    report={'batch':'002-rename-and-controller-shapes','status':'failed'}
    try:
        maya.standalone.initialize(name='python')
        initialized=True
        from maya import cmds
        report['maya_version']=cmds.about(version=True)
        assert report['maya_version']=='2025'
        report['passed'],report['scene']=check_scene(cmds)
        report['status']='passed'
    except Exception:
        report['error']=traceback.format_exc()
        raise
    finally:
        (ROOT/'reports/validation/batch002.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
        if initialized:
            maya.standalone.uninitialize()


if __name__=='__main__':
    main()
