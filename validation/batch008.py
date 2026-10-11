"""Actual Maya IK poses, channel distribution, attributes, ownership and Undo."""
import json,math,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))


def run(cmds):
    from ubik_maya_tools.features.rig_helpers import create_ik_controls,create_single_ik,distribute_rotation,distribute_scale,create_twist_joints
    from ubik_maya_tools.features.attribute_batch import edit_scalar_attributes,edit_vector_attribute,clone_connect_attributes
    from ubik_maya_tools.features.general import set_controller_color
    passed=[]
    def new(): cmds.file(new=True,force=True); cmds.undoInfo(state=True)
    def near(a,b): assert max([abs(x-y) for x,y in zip(a,b)]+[0])<2e-4,(a,b)
    def pos(n): return cmds.xform(n,query=True,worldSpace=True,translation=True)
    def ids(): return set(cmds.ls(uuid=True))
    def chain(points=((0,0,0),(3,0,0))):
        cmds.select(clear=True); a=cmds.joint(name='arm_l_0',position=points[0]); b=cmds.joint(name='arm_l_1',position=points[1])
        cmds.joint(a,edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        return cmds.ls([a,b],long=True)
    def rejected(fn):
        before=ids()
        try: fn()
        except ValueError: pass
        else: raise AssertionError('Invalid input accepted')
        assert ids()==before

    new(); a=cmds.createNode('transform',name='thing_l_A'); cmds.setAttr(a+'.translate',2,3,4); cmds.setAttr(a+'.rotateZ',20)
    cmds.select(a); before=ids(); original=cmds.xform(a,q=True,ws=True,matrix=True)
    result=create_ik_controls(radius=2); near(cmds.xform(a,q=True,ws=True,matrix=True),original)
    control=result.controls[0]; near(cmds.getAttr(control+'.rotate')[0],[0,0,0]); cmds.setAttr(control+'.translateX',3)
    near(pos(a),[5,3,4]); cmds.undo(); cmds.undo(); assert ids()==before and cmds.ls(sl=True)==[a]
    passed.append('ik-control-constraint-world-aligned-offset-preserved-rest-pose-movement-selection-and-one-undo')

    new(); p=cmds.createNode('transform',name='parent'); cmds.setAttr(p+'.rotateY',35)
    a=cmds.ls(cmds.createNode('transform',name='same',parent=p),long=True)[0]; b='|'+cmds.createNode('transform',name='same')
    cmds.setAttr(a+'.translateX',2); targets=cmds.ls([a,b],long=True); identities=[cmds.ls(t,uuid=True)[0] for t in targets]
    matrices=[cmds.xform(t,q=True,ws=True,matrix=True) for t in targets]; before=ids(); cmds.select(targets)
    result=create_ik_controls(method='parent'); assert len(result.controls)==2
    for uid,matrix,control in zip(identities,matrices,result.controls):
        node=cmds.ls(uid,long=True)[0]; near(cmds.xform(node,q=True,ws=True,matrix=True),matrix)
        assert cmds.listRelatives(node,parent=True,fullPath=True)==[control]
    cmds.undo(); assert ids()==before
    passed.append('ik-parent-mode-duplicate-leaf-names-transformed-parent-world-matrices-and-undo')

    new(); root,end=chain(); cmds.select(root); before=ids(); result=create_single_ik(); control=result.controls[1]
    near(pos(end),[3,0,0]); assert cmds.getAttr(root+'.scaleX')==1
    cmds.setAttr(control+'.translate',3,2,0); ratio=math.sqrt(40)/3
    near([cmds.getAttr(root+'.scaleX')],[ratio]); near(pos(end),pos(control))
    cmds.setAttr(control+'.strech',1.5); near([cmds.getAttr(root+'.scaleX')],[1.5])
    cmds.setAttr(control+'.strechLimit',2); near([cmds.getAttr(root+'.scaleX')],[2])
    for _ in range(4): cmds.undo()
    assert ids()==before,[(cmds.ls(uid,long=True),cmds.nodeType(cmds.ls(uid)[0])) for uid in ids()-before]; near(pos(end),[3,0,0]); assert cmds.ls(sl=True,long=True)==[root]
    passed.append('single-rp-ik-two-controls-endpoint-pose-stretch-ratio-upper-lower-limits-and-one-build-undo')

    new(); root,end=chain(); master=cmds.createNode('transform',name='global'); cmds.parent(root,master,absolute=True)
    root,end=cmds.ls(['arm_l_0','arm_l_1'],long=True); cmds.setAttr(master+'.scale',2,2,2)
    aux=cmds.createNode('transform',name='global_LocAll'); cmds.setAttr(aux+'.scaleX',3)
    result=create_single_ik(master=master,master_aux=aux,nodes=[root]); near([cmds.getAttr(root+'.scaleX')],[1])
    for group in result.groups[:2]: cmds.parent(group,master,absolute=True)
    cmds.setAttr(master+'.scale',4,4,4); near([cmds.getAttr(root+'.scaleX')],[1]); near(pos(end),pos(result.controls[1].rsplit('|',1)[-1]))
    cmds.setAttr(aux+'.scaleX',6); near([cmds.getAttr(root+'.scaleX')],[.5])
    assert not (cmds.cycleCheck(all=True,list=True) or [])
    passed.append('single-ik-initial-global-scale-normalization-two-scale-inputs-scaled-hierarchy-and-no-cycles')

    for channel,function in [('rotate',distribute_rotation),('scale',distribute_scale)]:
        new(); start=cmds.createNode('transform',name='start'); end=cmds.createNode('transform',name='end')
        targets=[cmds.createNode('transform',name='object'+str(i)) for i in range(3)]
        for i,t in enumerate(targets): cmds.setAttr(t+'.translateX',i*2)
        cmds.select(targets); before=ids(); original=[cmds.xform(t,q=True,ws=True,matrix=True) for t in targets]
        result=function(start,end,axes='XZ'); assert len(result.groups)==3
        for t,matrix in zip(targets,original): near(cmds.xform(t,q=True,ws=True,matrix=True),matrix)
        cmds.setAttr(start+'.'+channel+'X',10 if channel=='rotate' else 2)
        cmds.setAttr(end+'.'+channel+'X',90 if channel=='rotate' else 4)
        for i,group in enumerate(result.groups):
            bias=((i+1)/4)**2*(3-2*(i+1)/4)
            near([cmds.getAttr(group+'.'+channel+'X')],[(10+80*bias) if channel=='rotate' else (2+2*bias)])
            assert not cmds.listConnections(group+'.'+channel+'Y',source=True,destination=False)
        cmds.setAttr(result.attributes[1],1); near([cmds.getAttr(result.groups[1]+'.'+channel+'X')],[90 if channel=='rotate' else 4])
        for _ in range(4): cmds.undo()
        assert ids()==before
        for t,matrix in zip(targets,original): near(cmds.xform(t,q=True,ws=True,matrix=True),matrix)
        passed.append(channel+'-ordered-smoothstep-bias-editable-mix-axis-mask-pivots-rest-and-undo')

    new(); root,end=chain(((1,2,3),(5,4,3))); cmds.select(root); before=ids(); result=create_twist_joints(3)
    for i,joint in enumerate(result.joints): near(pos(joint),[1+4*(i+.5)/3,2+2*(i+.5)/3,3])
    cmds.setAttr(root+'.rotateX',60)
    for joint,value in zip(result.joints,[-40,-20,0]): near([cmds.getAttr(joint+'.rotateX')],[value])
    cmds.undo(); old_ids=ids(); replacement=create_twist_joints(5,nodes=[root]); assert len(replacement.joints)==5
    cmds.undo(); assert ids()==old_ids; cmds.undo(); assert ids()==before
    passed.append('twist-world-midpoint-spacing-rotated-bone-negative-x-distribution-owned-rebuild-and-both-undos')

    new(); a=cmds.createNode('transform',name='a'); b=cmds.createNode('transform',name='b'); cmds.select(a,b)
    result=edit_scalar_attributes('translateX=3 visibility=0 missing=5'); assert len(result.changed)==4 and len(result.skipped)==2
    near([cmds.getAttr(a+'.translateX'),cmds.getAttr(b+'.visibility')],[3,0]); cmds.undo(); near([cmds.getAttr(a+'.translateX'),cmds.getAttr(b+'.visibility')],[0,1])
    edit_vector_attribute('translate','1 2 3'); near(cmds.getAttr(b+'.translate')[0],[1,2,3]); cmds.undo()
    for n in (a,b):
        cmds.addAttr(n,longName='pair',attributeType='double2'); cmds.addAttr(n,longName='pairA',attributeType='double',parent='pair'); cmds.addAttr(n,longName='pairB',attributeType='double',parent='pair')
    edit_vector_attribute('pair','4 5'); near(cmds.getAttr(a+'.pair')[0],[4,5]); cmds.undo(); near(cmds.getAttr(a+'.pair')[0],[0,0])
    cmds.setAttr(b+'.translateY',lock=True); rejected(lambda:edit_vector_attribute('translate','1 2 3')); near(cmds.getAttr(a+'.translate')[0],[0,0,0])
    rejected(lambda:edit_scalar_attributes('visibility=2')); rejected(lambda:edit_scalar_attributes('translateX=nan'))
    passed.append('batch-scalars-multiple-assignments-missing-attributes-double2-double3-undo-and-atomic-locked-target-guards')

    new(); control=cmds.createNode('transform',name='control'); targets=[cmds.createNode('transform',name='target'+str(i)) for i in range(2)]
    old=cmds.createNode('transform',name='old')
    for t in targets:
        cmds.addAttr(t,longName='speed',attributeType='double',keyable=True); cmds.addAttr(t,longName='mode',attributeType='enum',enumName='关闭:开启:自动',keyable=True)
        cmds.connectAttr(old+'.translateX',t+'.speed')
    before=ids(); result=clone_connect_attributes(control,['speed','mode'],nodes=targets,minimum=-2,maximum=4)
    assert cmds.attributeQuery('mode',node=control,listEnum=True)==['关闭:开启:自动']
    cmds.setAttr(control+'.speed',2.5); near([cmds.getAttr(t+'.speed') for t in targets],[2.5,2.5]); cmds.setAttr(control+'.mode',2)
    assert all(cmds.getAttr(t+'.mode')==2 for t in targets)
    cmds.undo(); cmds.undo(); cmds.undo(); assert ids()==before and not cmds.objExists(control+'.speed')
    assert all(cmds.isConnected(old+'.translateX',t+'.speed') for t in targets)
    result=clone_connect_attributes(control,['speed'],connect=False,nodes=targets); assert not cmds.isConnected(control+'.speed',targets[0]+'.speed'); cmds.undo()
    rejected(lambda:clone_connect_attributes(control,['speed'],replace=False,nodes=targets))
    for t in targets:
        cmds.addAttr(t,longName='vector',attributeType='double3')
        for axis in 'XYZ': cmds.addAttr(t,longName='vector'+axis,attributeType='double',parent='vector')
    clone_connect_attributes(control,['vector'],nodes=targets); cmds.setAttr(control+'.vector',1,2,3,type='double3')
    for t in targets: near(cmds.getAttr(t+'.vector')[0],[1,2,3])
    cmds.undo(); cmds.undo(); assert not cmds.objExists(control+'.vector')
    passed.append('clone-numeric-enum-compound-limits-force-replacement-value-propagation-create-only-old-input-restored-and-undo')

    new(); c=cmds.circle(name='curve',constructionHistory=False)[0]; second=cmds.circle(constructionHistory=False)[0]
    shape=cmds.listRelatives(second,shapes=True)[0]; cmds.parent(shape,c,shape=True,relative=True); cmds.delete(second)
    shapes=cmds.listRelatives(c,shapes=True,fullPath=True); set_controller_color(31,nodes=[c])
    assert all(cmds.getAttr(s+'.overrideColor')==31 and cmds.getAttr(s+'.overrideEnabled') for s in shapes); cmds.undo()
    assert all(not cmds.getAttr(s+'.overrideEnabled') for s in shapes)
    passed.append('additional-color-source-merged-native-index-31-all-curve-shapes-and-undo')

    new(); root,end=chain(); cmds.setAttr(root+'.rotateX',lock=True); rejected(lambda:create_single_ik(nodes=[root]))
    cmds.setAttr(root+'.rotateX',lock=False); extra=cmds.joint(name='branch'); cmds.parent(extra,root); rejected(lambda:create_single_ik(nodes=[root]))
    new(); start=cmds.createNode('transform',name='start'); end=cmds.createNode('transform',name='end'); parent=cmds.createNode('transform',name='parent'); cmds.parent(end,parent)
    rejected(lambda:distribute_rotation(start,end,nodes=[parent])); rejected(lambda:create_ik_controls(radius=0,nodes=[start]))
    passed.append('locked-joints-branching-segments-invalid-radius-and-distribution-cycle-preflight')
    return passed


def main():
    import maya.standalone
    maya.standalone.initialize(name='python'); report={'batch':'008-ik-and-rigging-helpers','status':'failed'}
    try:
        from maya import cmds
        report['maya_version']=cmds.about(version=True); assert report['maya_version']=='2025'
        report['passed']=run(cmds); report['status']='passed'
    except Exception: report['error']=traceback.format_exc(); raise
    finally:
        (ROOT/'reports/validation/batch008.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True); maya.standalone.uninitialize()
if __name__=='__main__': main()
