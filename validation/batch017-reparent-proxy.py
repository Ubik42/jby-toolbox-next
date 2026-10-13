import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from ubik_maya_tools.features import reparent_proxy as tool

passed = []

def check(name, condition):
    assert condition, name
    passed.append(name)

def world(node, time):
    cmds.currentTime(time)
    return cmds.xform(node, query=True, worldSpace=True, matrix=True)

def close(a, b, tolerance=1e-4):
    return max(abs(x-y) for x, y in zip(a, b)) < tolerance

def fresh():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(animationStartTime=1, animationEndTime=20)

fresh()
root = cmds.createNode('transform', name='root')
cmds.setAttr(root+'.scale', -1, 1.2, .8)
cmds.setKeyframe(root+'.rotateY', time=1, value=0)
cmds.setKeyframe(root+'.rotateY', time=20, value=35)
control = cmds.createNode('joint', name='control', parent=root)
cmds.setAttr(control+'.jointOrient', 10, 25, 3)
cmds.setAttr(control+'.offsetParentMatrix', 1,0,0,0, 0,1,0,0, 0,0,1,0, 1,0,0,1, type='matrix')
rest = cmds.getAttr(control+'.offsetParentMatrix')
cmds.setKeyframe(control+'.translateX', time=1, value=2)
cmds.setKeyframe(control+'.translateX', time=20, value=5)
cmds.setKeyframe(control+'.rotateZ', time=1, value=0)
cmds.setKeyframe(control+'.rotateZ', time=20, value=35)
cmds.setKeyframe(control+'.scaleX', time=1, value=1)
cmds.setKeyframe(control+'.scaleX', time=20, value=1.3)
baseline = {time:world(control,time) for time in range(1,21)}
cmds.currentTime(10)
result = tool.create_reparent_proxy(start=1, end=20, nodes=[control])
control = cmds.ls('control', long=True)[0]
proxy = result.details[0]['proxy']
check('reparent-proxy-has-owned-identity', tool._existing_proxy(control)[0] == proxy)
check('reparent-proxy-moves-animation-from-control', not cmds.keyframe(control+'.translateX', query=True, keyframeCount=True))
check('reparent-proxy-has-sampled-keys', tool.inspect_reparent_proxy(nodes=[control]).details[0]['key_times'] == list(range(1,21)))
check('reparent-proxy-restores-current-time', cmds.currentTime(query=True) == 10)
check('reparent-proxy-preserves-complex-joint-world-motion', all(close(world(control,t),m) for t,m in baseline.items()))
cmds.currentTime(10)
cmds.setKeyframe(proxy+'.translateY', time=10, value=cmds.getAttr(proxy+'.translateY')+3)
edited = {time:world(control,time) for time in range(1,21)}
check('reparent-proxy-edit-drives-control', not close(edited[10], baseline[10]))
cmds.currentTime(10)
baked = tool.bake_delete_reparent_proxy(start=1, end=20, nodes=[control])
check('reparent-bake-deletes-only-owned-proxy', tool._existing_proxy(control) is None and not cmds.objExists(proxy) and baked.details[0]['sample_count'] == 20)
check('reparent-bake-restores-original-offset-matrix', close(cmds.getAttr(control+'.offsetParentMatrix'), rest))
check('reparent-bake-restores-current-time', cmds.currentTime(query=True) == 10)
cmds.undo()
control = cmds.ls('control', long=True)[0]
check('reparent-bake-undo-restores-proxy-network', tool._existing_proxy(control) is not None)
cmds.redo()
control = cmds.ls('control', long=True)[0]
check('reparent-bake-redo-removes-proxy-network', tool._existing_proxy(control) is None)
check('reparent-bake-preserves-edited-world-motion', all(close(world(control,t),m) for t,m in edited.items()))
scene = ROOT / 'local/reparent-proxy-baked.ma'
cmds.file(rename=str(scene))
cmds.file(save=True, type='mayaAscii', force=True)
fresh()
cmds.file(str(scene), open=True, force=True)
control = cmds.ls('control', long=True)[0]
check('reparent-bake-survives-save-reopen', all(close(world(control,t),m) for t,m in edited.items()))

fresh()
root = cmds.createNode('transform', name='movingRoot')
cmds.setKeyframe(root+'.translateX', time=1, value=0)
cmds.setKeyframe(root+'.translateX', time=20, value=9)
control = cmds.createNode('transform', name='pinned', parent=root)
cmds.setKeyframe(control+'.translateY', time=1, value=1)
cmds.setKeyframe(control+'.translateY', time=20, value=4)
cmds.currentTime(10)
pin = world(control,10)
result = tool.create_reparent_proxy(mode='pin', nodes=[control])
check('reparent-pin-has-static-proxy', not cmds.keyframe(result.details[0]['proxy'], query=True, keyframeCount=True))
cmds.undoInfo(stateWithoutFlush=False)
try:
    check('reparent-pin-holds-world-pose-against-parent-animation', all(close(world(control,t),pin) for t in (1,10,20)))
finally:
    cmds.undoInfo(stateWithoutFlush=True)
cmds.undo()
control = cmds.ls('pinned', long=True)[0]
check('reparent-pin-undo-restores-source-curves', tool._existing_proxy(control) is None and bool(cmds.keyframe(control+'.translateY', query=True, keyframeCount=True)))

fresh()
control = cmds.createNode('transform', name='locked')
cmds.setAttr(control+'.translateX', lock=True)
try:
    tool.create_reparent_proxy(nodes=[control])
except ValueError:
    check('reparent-locked-channel-rejected-before-writes', not cmds.ls('ubikReparentProxy*'))
else:
    raise AssertionError('locked channel must fail')

fresh()
cmds.namespace(add='left')
cmds.namespace(add='right')
left = cmds.createNode('transform', name='left:control')
right = cmds.createNode('transform', name='right:control')
for control, amount in ((left,4),(right,-3)):
    cmds.setKeyframe(control+'.translateX', time=1, value=0)
    cmds.setKeyframe(control+'.translateX', time=20, value=amount)
before = {control:{t:world(control,t) for t in (1,10,20)} for control in (left,right)}
result = tool.create_reparent_proxy(nodes=[left,right])
check('reparent-multiple-namespaces-get-distinct-proxies', len(set(item['proxy'] for item in result.details)) == 2)
check('reparent-multiple-namespaces-preserve-world-motion', all(close(world(control,t),matrix) for control, poses in before.items() for t,matrix in poses.items()))
tool.bake_delete_reparent_proxy(nodes=[left,right])
check('reparent-multiple-namespaces-bake-cleanly', all(tool._existing_proxy(control) is None for control in (left,right)))

fresh()
control = cmds.createNode('transform', name='control')
proxy = tool.create_reparent_proxy(mode='pin', nodes=[control]).details[0]['proxy']
child = cmds.createNode('transform', name='userChild', parent=proxy)
try:
    tool.bake_delete_reparent_proxy(nodes=[control])
except ValueError:
    check('reparent-extra-proxy-child-rejected-before-delete', cmds.objExists(child) and cmds.objExists(proxy))
else:
    raise AssertionError('extra child must remain in scene')

fresh()
control = cmds.createNode('transform', name='sourceControl')
cmds.setKeyframe(control+'.translateX', time=1, value=0)
cmds.setKeyframe(control+'.translateX', time=20, value=5)
source = ROOT/'local/reparent-reference-source.ma'
cmds.file(rename=str(source))
cmds.file(save=True, type='mayaAscii', force=True)
fresh()
cmds.file(str(source), reference=True, namespace='rig')
control = cmds.ls('rig:sourceControl', long=True)[0]
try:
    tool.create_reparent_proxy(nodes=[control])
except ValueError:
    check('reparent-reference-rejected-before-writes', not cmds.ls('ubikReparentProxy*') and bool(cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)))
else:
    raise AssertionError('referenced source requires separate animation-layer path')

fresh()
first = cmds.createNode('transform', name='first')
second = cmds.createNode('transform', name='second')
cmds.setKeyframe(first+'.translateX', time=1, value=2)
cmds.setKeyframe(second+'.translateX', time=1, value=3)
from unittest.mock import patch
real_connect = cmds.connectAttr
attempts = [0]
def fail_second_control(*args, **kwargs):
    attempts[0] += 1
    if attempts[0] == 6:
        raise RuntimeError('injected second-control connection failure')
    return real_connect(*args, **kwargs)
try:
    with patch.object(cmds, 'connectAttr', side_effect=fail_second_control):
        tool.create_reparent_proxy(nodes=[first,second])
except RuntimeError as error:
    check('reparent-midbatch-failure-identified', 'injected' in str(error))
else:
    raise AssertionError('injected failure must surface')
check('reparent-midbatch-failure-rolls-back-both-controls', not cmds.ls('ubikReparentProxy*') and not cmds.attributeQuery(tool.PROXY_ATTR,node=first,exists=True) and bool(cmds.keyframe(first+'.translateX',query=True,keyframeCount=True)))

report = {'status':'passed', 'passed':passed, 'host':'Maya2025-standalone', 'legacy_executed':False}
(ROOT/'reports/validation/batch017-reparent-proxy.json').write_text(
    json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
