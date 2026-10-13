import json
import sys
from pathlib import Path
from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.features import space_switch as tool

report={'status':'running','passed':[],'host':'Maya2025-standalone','legacy_executed':False}
def check(condition,label):
    assert condition,label
    report['passed'].append(label)
def pos(node,time):
    return cmds.getAttr(node+'.worldMatrix[0]',time=time)[12:15]
def distance(a,b):
    return max(abs(x-y) for x,y in zip(a,b))

cmds.file(new=True,force=True)
cmds.undoInfo(state=True,infinity=True)
cmds.playbackOptions(minTime=1,maxTime=20,animationStartTime=1,animationEndTime=20)
control=cmds.createNode('transform',name='hand')
first=cmds.createNode('transform',name='movingA')
second=cmds.createNode('transform',name='movingB')
for time,x in [(1,5),(20,15)]:cmds.setKeyframe(first+'.tx',time=time,value=x)
for time,x in [(1,-20),(20,-20)]:cmds.setKeyframe(second+'.tx',time=time,value=x)
cmds.currentTime(5)
tool.switch_parent_space(target=first,nodes=[control])
control=cmds.ls('hand',long=True)[0]
cmds.currentTime(10)
tool.switch_parent_space(target=second,nodes=[control])
cmds.currentTime(15)
tool.detach_parent_space(nodes=[control])
record=tool.inspect_parent_space(nodes=[control]).details[0]
constraint,snap=record['constraint'],record['snap']
check(len(record['targets'])==2 and tool._switch_times(constraint)==[1.,5.,10.,15.],
      'native-weight-curves-expose-all-switch-events')

cmds.currentTime(7)
tool.navigate_space_key(direction='next',nodes=[control])
check(cmds.currentTime(query=True)==10,'navigate-next-uses-next-actual-weight-key')
tool.navigate_space_key(direction='previous',nodes=[control])
check(cmds.currentTime(query=True)==5,'navigate-previous-uses-previous-actual-weight-key')

cmds.select(control)
old_selection=cmds.ls(selection=True,long=True)
tool.select_space_keys(nodes=[control])
selected=cmds.ls(selection=True,long=True)
check(len(selected)==2 and snap in selected and constraint in selected,
      'select-both-snap-and-constraint-for-native-retiming')
cmds.undo()
check(cmds.ls(selection=True,long=True)==old_selection,'selection-undo-restores-controller')

intervals=tool.inspect_space_intervals(nodes=[control],start=1,end=20).details[0]['intervals']
check([(part['start'],part['end_exclusive']) for part in intervals]==[(1.,5.),(5.,10.),(10.,15.),(15.,21.)],
      'half-open-parent-interval-boundaries')
check([part['targets'][0] if part['targets'] else '' for part in intervals]==['','movingA','movingB',''],
      'parent-interval-targets-and-free-spaces')

cmds.currentTime(10)
before=pos(control,10)
for _,alias in tool._target_data(constraint):
    cmds.keyframe(constraint+'.'+alias,edit=True,time=(10,10),timeChange=12)
for attr in tool.CHANNELS:
    cmds.keyframe(snap+'.'+attr,edit=True,time=(10,10),timeChange=12)
check(tool._switch_times(constraint)==[1.,5.,12.,15.],
      'native-retime-moves-both-weight-and-snap-keys')
pre=pos(control,11.999)
post=pos(control,12)
check(distance(pre,post)>.5,'retimed-parent-animation-produces-visible-pop-before-repair')
cmds.currentTime(12)
fixed=tool.repair_space_snap(range_mode='current',nodes=[control])
after=pos(control,12)
check(len(fixed.details)==1 and fixed.details[0]['time']==12 and distance(pre,after)<.01,
      'repair-current-event-removes-parent-switch-pop')
check(cmds.currentTime(query=True)==12,'repair-preserves-current-time')
cmds.undo()
check(distance(pos(control,12),post)<1e-5,'repair-undo-restores-original-pop')
cmds.redo()
check(distance(pos(control,12),after)<1e-5,'repair-redo-restores-compensation')

cmds.currentTime(17)
try:tool.repair_space_snap(range_mode='current',nodes=[control])
except ValueError:pass
else:raise AssertionError('non-event repair should reject')
report['passed'].append('non-event-current-frame-rejected-without-writes')

cmds.currentTime(5)
tool.repair_space_snap(range_mode='playback',nodes=[control])
check(cmds.currentTime(query=True)==5 and tool._switch_times(constraint)==[1.,5.,12.,15.],
      'playback-range-repair-keeps-current-frame-and-event-times')

report['status']='passed'
(ROOT/'reports/validation/batch017-space-events.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
standalone.uninitialize()
