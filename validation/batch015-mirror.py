import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_mirror import mirror_skin_weights
report=dict(status='running',passed=[],legacy_executed=False)
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
    fn,path,component,joints,values=skin_data(k,s);return values,list(fn.getBlendWeights(path,component))
def scene(method=2,raw=False,transform=False,generic=False):
    cmds.file(new=True,force=True);j=[]
    for i,p in enumerate(((-2,0,0),(2,0,0),(0,-2,0),(0,2,0),(0,0,-2),(0,0,2))):
        cmds.select(clear=True)
        if generic and i==0:
            n=cmds.createNode('transform',name='bone0');cmds.xform(n,t=p);cmds.addAttr(n,ln='type',dt='string');cmds.setAttr(n+'.type','custom',type='string');j.append(n)
        else:j.append(cmds.joint(name='bone'+str(i),position=p))
    m=cmds.polySphere(name='body',sx=8,sy=6,r=2,ch=False)[0]
    if transform:cmds.xform(m,t=(.25,-.25,.15),rotation=(10,20,30),scale=(1.2,.9,1.1))
    s=cmds.listRelatives(m,shapes=True,fullPath=True)[0];k=cmds.skinCluster(j[1:]+([] if generic else j[:1]),m,toSelectedBones=True,normalizeWeights=0,skinMethod=method)[0]
    if generic:cmds.skinCluster(k,edit=True,addInfluence=j[0],weight=0,lockWeights=False)
    count=cmds.polyEvaluate(m,v=True);rng=random.Random(87);weights=[]
    for vertex in range(count):
        row=[rng.random() for i in j];total=sum(row);weights.extend(v/total*(1.5 if raw else 1.) for v in row)
    write_weights(k,s,weights,blend_weights=[(v%7)/6 for v in range(count)]);j=skin_data(k,s)[3];cmds.select(m);cmds.flushUndo();return m,s,k,j,count
def expected(k,s,plane='YZ',inverse=False):
    cmds.copySkinWeights(sourceSkin=k,destinationSkin=k,mirrorMode=plane,mirrorInverse=inverse,influenceAssociation='oneToOne',normalize=True)
    result=read(k,s);cmds.undo();return result
def fails(call,k,s):
    before=read(k,s);before_ids=ids()
    try:call()
    except (ValueError,RuntimeError):equal(read(k,s)[0],before[0]);equal(read(k,s)[1],before[1]);assert ids()==before_ids
    else:raise AssertionError('Expected error')
try:
    for plane in ('YZ','XZ','XY'):
        for inverse in (False,True):
            m,s,k,j,count=scene();before=read(k,s);native=expected(k,s,plane,inverse);nodes=ids();selection=cmds.ls(sl=True,long=True);mirror_skin_weights(plane,'negative_to_positive' if inverse else 'positive_to_negative');equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);assert ids()==nodes and cmds.ls(sl=True,long=True)==selection;cmds.undo();equal(read(k,s)[0],before[0]);equal(read(k,s)[1],before[1]);assert ids()==nodes;cmds.redo();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);assert ids()==nodes
    report['passed'].append('six-native-mirror-plane-direction-weight-and-dual-quaternion-blend-parities-undo-redo-no-owned-nodes')
    m,s,k,j,count=scene();before=read(k,s);native=expected(k,s);vertices=[0,3,7,count-1];cmds.select([m+f'.vtx[{v}]' for v in vertices]);selected=cmds.ls(sl=True,long=True,flatten=True);nodes=ids();mirror_skin_weights(selected_only=True);after=read(k,s)
    for v in range(count):equal(after[0][v*6:(v+1)*6],native[0][v*6:(v+1)*6] if v in vertices else before[0][v*6:(v+1)*6]);equal([after[1][v]],[native[1][v] if v in vertices else before[1][v]])
    assert ids()==nodes and cmds.ls(sl=True,long=True,flatten=True)==selected;cmds.undo();equal(read(k,s)[0],before[0]);equal(read(k,s)[1],before[1]);cmds.redo();equal(read(k,s)[0],after[0]);equal(read(k,s)[1],after[1])
    report['passed'].append('partial-sparse-vertices-full-precision-native-parity-untouched-weight-and-blend-rows-selection-undo-redo')
    for method in (0,1,2):
        m,s,k,j,count=scene(method);native=expected(k,s);mirror_skin_weights();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1])
    report['passed'].append('linear-dual-quaternion-and-weight-blended-skinning-native-parity')
    m,s,k,j,count=scene(raw=True);before=read(k,s);native=expected(k,s);mirror_skin_weights();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);cmds.undo();equal(read(k,s)[0],before[0])
    report['passed'].append('raw-nonnormalized-source-native-mirror-parity-and-undo')
    m,s,k,j,count=scene(transform=True);native=expected(k,s);mirror_skin_weights();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1])
    report['passed'].append('translated-rotated-nonuniform-mesh-bind-matrix-native-parity')
    m,s,k,j,count=scene();native=expected(k,s);before=read(k,s);controller=cmds.group(empty=True,name='master');cmds.parent([p for p in j],controller);j=skin_data(k,s)[3];cmds.setKeyframe(controller,attribute='rotateY',time=1,value=0);cmds.setKeyframe(controller,attribute='rotateY',time=10,value=60);cmds.currentTime(7);cmds.setAttr(j[0]+'.translateY',1.25);cmds.setAttr(j[1]+'.scaleX',1.4);cmds.select(m+'.vtx[0:9]');selection=cmds.ls(sl=True,long=True,flatten=True);matrices=[cmds.xform(p,q=True,ws=True,m=True) for p in j];deformed=next(v for v in range(10) if any(abs(a-b)>1e-5 for a,b in zip(before[0][v*6:(v+1)*6],native[0][v*6:(v+1)*6])));pose=cmds.xform(m+f'.vtx[{deformed}]',q=True,ws=True,t=True);nodes=ids();mirror_skin_weights(selected_only=True)
    for vertex in range(count):equal(read(k,s)[0][vertex*6:(vertex+1)*6],native[0][vertex*6:(vertex+1)*6] if vertex<10 else before[0][vertex*6:(vertex+1)*6])
    assert cmds.currentTime(q=True)==7 and cmds.ls(sl=True,long=True,flatten=True)==selection and ids()==nodes
    for joint,matrix in zip(j,matrices):equal(cmds.xform(joint,q=True,ws=True,m=True),matrix)
    changed=cmds.xform(m+f'.vtx[{deformed}]',q=True,ws=True,t=True);assert any(abs(a-b)>1e-5 for a,b in zip(pose,changed));cmds.undo();equal(cmds.xform(m+f'.vtx[{deformed}]',q=True,ws=True,t=True),pose,1e-6);cmds.redo();equal(cmds.xform(m+f'.vtx[{deformed}]',q=True,ws=True,t=True),changed,1e-6)
    report['passed'].append('animated-parent-and-posed-scaled-joints-bind-space-partial-parity-current-time-pose-preserved-real-deformation-undo-redo')
    m,s,k,j,count=scene();before=read(k,s);native=expected(k,s);cmds.setAttr(k+'.blendWeights[0]',lock=True);mirror_skin_weights(mirror_blend=False);equal(read(k,s)[0],native[0]);equal(read(k,s)[1],before[1]);cmds.undo();fails(lambda:mirror_skin_weights(mirror_blend=True),k,s)
    report['passed'].append('optional-blend-weight-preservation-and-selected-locked-blend-plug-preflight')
    m,s,k,j,count=scene();cmds.setAttr(k+'.weightList[0].weights[0]',lock=True);fails(lambda:mirror_skin_weights(),k,s);cmds.setAttr(k+'.weightList[0].weights[0]',lock=False);cmds.setAttr(j[0]+'.liw',True);fails(lambda:mirror_skin_weights(),k,s)
    report['passed'].append('selected-weight-plug-and-changed-locked-influence-reject-no-owned-workspace-left')
    m,s,k,j,count=scene();native=expected(k,s);cmds.skinCluster(k,edit=True,removeInfluence=j[2]);native=expected(k,s);mirror_skin_weights();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1])
    report['passed'].append('sparse-logical-influence-indices-native-order-and-bind-pre-matrix-parity')
    m,s,k,j,count=scene();cmds.namespace(add='user');cmds.namespace(setNamespace=':user');namespaces=set((cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []));mirror_skin_weights(nodes=[m]);assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':user' and set((cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []))==namespaces;cmds.namespace(setNamespace=':');cmds.undo();assert set((cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []))==namespaces
    report['passed'].append('current-namespace-restoration-and-owned-namespace-cleanup-after-undo')
    m,s,k,j,count=scene();import ubik_maya_tools.features.skin_mirror as module
    original=cmds.copySkinWeights
    def injected(*args,**kwargs):raise RuntimeError('Injected native mirror failure')
    cmds.copySkinWeights=injected
    try:fails(lambda:mirror_skin_weights(),k,s)
    finally:cmds.copySkinWeights=original
    report['passed'].append('native-compute-failure-restores-scene-and-cleans-all-owned-nodes')
    m,s,k,j,count=scene();import ubik_maya_tools.features.skin_editing as editing
    original=editing.write_weights
    def injected(*args,**kwargs):
        original(*args,**kwargs);raise RuntimeError('Injected after real original write')
    editing.write_weights=injected
    try:fails(lambda:mirror_skin_weights(),k,s)
    finally:editing.write_weights=original
    report['passed'].append('after-original-weight-and-blend-write-failure-atomic-full-rollback')
    m,s,k,j,count=scene();instance=cmds.instance(m)[0];fails(lambda:mirror_skin_weights(nodes=[instance]),k,s);cmds.delete(instance);cmds.lockNode(k,lock=True);fails(lambda:mirror_skin_weights(),k,s);cmds.lockNode(k,lock=False);fails(lambda:mirror_skin_weights(plane='bad'),k,s)
    report['passed'].append('instance-locked-cluster-invalid-plane-preflight-no-mutation')
    m,s,k,j,count=scene();native=expected(k,s);controller=cmds.createNode('transform',name='meshDriver');cmds.parent(m,controller);s=cmds.ls('bodyShape',long=True)[0];m=cmds.listRelatives(s,parent=True,fullPath=True)[0];cmds.setAttr(controller+'.rotateY',65);cmds.setAttr(controller+'.translateX',4);matrix=cmds.xform(m,q=True,ws=True,m=True);mirror_skin_weights(nodes=[m]);equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);equal(cmds.xform(m,q=True,ws=True,m=True),matrix)
    report['passed'].append('currently-moved-rotated-mesh-parent-original-bind-space-parity-transform-retained')
    m,s,k,j,count=scene();target=cmds.duplicate(m,name='morphTarget')[0];cmds.move(.12,.23,-.1,target+'.vtx[0:9]',relative=True,objectSpace=True);blend=cmds.blendShape(target,m,frontOfChain=True,name='preSkinMorph')[0];cmds.setAttr(blend+'.weight[0]',.7);morph_value=cmds.getAttr(blend+'.weight[0]');native=expected(k,s);cmds.setAttr(j[0]+'.translateY',2);mirror_skin_weights(nodes=[m]);equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1]);assert cmds.getAttr(blend+'.weight[0]')==morph_value
    report['passed'].append('active-upstream-blendshape-input-geometry-native-bind-parity-posed-joints-no-morph-change')
    m,s,k,j,count=scene();input_reference=read(k,s);native=expected(k,s)
    m,s,k,j,count=scene(generic=True);equal(read(k,s)[0],input_reference[0]);mirror_skin_weights();equal(read(k,s)[0],native[0]);equal(read(k,s)[1],native[1])
    report['passed'].append('nonjoint-transform-influence-custom-type-equal-input-and-position-joint-counterpart-parity')
    m,s,k,j,count=scene();native=expected(k,s);before=read(k,s);cmds.setAttr(k+f'.weightList[{count-1}].weights[0]',lock=True);cmds.setAttr(k+f'.blendWeights[{count-1}]',lock=True);mirror_skin_weights(selected_only=True,nodes=[m+'.vtx[2]']);equal(read(k,s)[0][12:18],native[0][12:18]);equal(read(k,s)[0][(count-1)*6:],before[0][(count-1)*6:]);cmds.undo()
    report['passed'].append('unselected-locked-weight-and-blend-rows-allowed-partial-write')
    m,s,k,j,count=scene();path=ROOT/'local/mirror-reference.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(path),reference=True,namespace='referenceSkin');mesh=cmds.ls('referenceSkin:body',long=True)[0];shape=cmds.listRelatives(mesh,shapes=True,fullPath=True)[0];cluster=cmds.ls('referenceSkin:*',type='skinCluster')[0];fails(lambda:mirror_skin_weights(nodes=[mesh]),cluster,shape)
    report['passed'].append('referenced-skin-mesh-preflight-no-original-or-owned-node-change')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-mirror.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
