import sys,json,traceback,pickle,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.weight_files import read_weight_file,import_weights,convert_weight_file,inspect_weight_file
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.core.legacy_vertex_file import decode_vertex_pickle
report=dict(status='running',passed=[],legacy_executed=False,fixture_origin='source-schema-plus-PyMEL-1.0.9rc1-reduction')
folder=ROOT/'local/legacy-vertex';folder.mkdir(exist_ok=True)
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def fixture():
 cmds.file(new=True,f=True);cmds.namespace(add='rig');j=[]
 for n in ('a','b'):cmds.select(clear=True);j.append(cmds.joint(n='rig:'+n))
 m=cmds.polyPlane(n='target',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(list(reversed(j)),m,tsb=True,nw=0,sm=2)[0];write_weights(k,s,[.8,.2]*9,blend_weights=[.37]*9);cmds.select(m+'.vtx[0]');cmds.flushUndo();return m,s,k,j
def read(k,s):
 fn,p,c,j,w=skin_data(k,s);return j,w,list(fn.getBlendWeights(p,c))
def fails(call):
 try:call()
 except (ValueError,OSError):return
 raise AssertionError('Expected rejection')
def pynode2(name):
 raw=name.encode('utf-8');return b'cpymel.core.general\nPyNode\nX'+struct.pack('<I',len(raw))+raw+b'\x85R'
def legacy2(records):
 raw=b'\x80\x02}('
 for vertex,pairs in records.items():
  raw+=pynode2(vertex)+b']('
  for joint,w in pairs:raw+=pynode2(joint)+b'G'+struct.pack('>d',w)+b'\x86'
  raw+=b'e'
 return raw+b'u.'
try:
 data={'oldMesh.vtx[0]':[('rig:a',.23),('rig:b',.77)],'oldMesh.vtx[3]':[('rig:a',.65),('rig:b',.35)]}
 for protocol in range(6):
  p=folder/('plain'+str(protocol)+'.VertexWeight');p.write_bytes(pickle.dumps(data,protocol=protocol));d=read_weight_file(p);assert len(d['meshes'][0]['rows'])==2;assert d['meshes'][0]['influences'][0]['path']=='rig:a'
 report['passed'].append('primitive-schema-protocols-zero-through-five')
 p=folder/'PyMEL.VertexWeight';p.write_bytes(legacy2(data));assert read_weight_file(p)['meshes'][0]['rows'][0]['weights']==[.23,.77]
 # Python 2 default protocol 0, including memo reuse of the PyNode reducer.
 raw=b'(dp0\ncpymel.core.general\nPyNode\np1\n(VoldMesh.vtx[0]\np2\ntp3\nRp4\n(lp5\n(g1\n(Vrig:a\np6\ntp7\nRp8\nF0.23\ntp9\na(g1\n(Vrig:b\np10\ntp11\nRp12\nF0.77\ntp13\nas.'
 p0=folder/'protocol0.VertexWeight';p0.write_bytes(raw);assert read_weight_file(p0)['meshes'][0]['rows'][0]['weights']==[.23,.77]
 report['passed'].append('PyMEL-symbolic-reduce-protocol-zero-memo-and-two')
 m,s,k,j=fixture();old=read(k,s);before=ids();result=import_weights(p,nodes=[m]);assert len(result.changed)==2 and len(result.skipped)==7;new=read(k,s)
 for v,a in ((0,.23),(3,.65)):
  equal(new[1][v*2:v*2+2],[dict(zip(['|rig:a','|rig:b'],[a,1-a]))[x] for x in new[0]])
 equal(new[2],old[2]);equal(new[1][2:6],old[1][2:6]);cmds.undo();equal(read(k,s)[1],old[1]);assert ids()==before;cmds.redo();equal(read(k,s)[1],new[1]);equal(read(k,s)[2],old[2])
 report['passed'].append('renamed-target-number-match-reversed-influences-selected-only-dq-and-uuid-undo-redo')
 out=folder/'converted.json';convert_weight_file(p,out,True);assert read_weight_file(out)==read_weight_file(p);renamed=folder/'json.VertexWeight';renamed.write_bytes(out.read_bytes());assert read_weight_file(renamed)==read_weight_file(out);assert len(inspect_weight_file(out).weights)==2;fails(lambda:convert_weight_file(p,out));fails(lambda:convert_weight_file(p,p,True));assert p.read_bytes()==legacy2(data)
 m,s,k,j=fixture();import_weights(out,nodes=[m+'.vtx[0]']);equal(read(k,s)[1][:2],[.77,.23]);cmds.undo();equal(read(k,s)[1][:2],[.8,.2])
 report['passed'].append('scene-independent-json-conversion-overwrite-source-protection-and-import')
 multi=folder/'multi.VertexWeight';multi.write_bytes(legacy2({'a.vtx[0]':[('rig:a',.12)],'b.vtx[1]':[('rig:b',.88)],'a.vtx[2]':[]}));d=read_weight_file(multi);assert len(d['meshes'])==2 and d['meshes'][0]['rows'][1]['weights']==[0.];m,s,k,j=fixture();import_weights(multi,mesh_index=1,nodes=[m]);equal(read(k,s)[1][2:4],[.88,0.]);cmds.undo();equal(read(k,s)[1][2:4],[.8,.2])
 zero=folder/'zero.VertexWeight';zero.write_bytes(pickle.dumps({'m.vtx[0]':[]},2));import_weights(zero,nodes=[m+'.vtx[0]']);equal(read(k,s)[1][:2],[0.,0.]);cmds.undo();equal(read(k,s)[1][:2],[.8,.2]);convert_weight_file(zero,folder/'zero.json',True);assert read_weight_file(folder/'zero.json')['meshes'][0]['influences']==[]
 report['passed'].append('multiple-mesh-records-zero-remaining-influences-and-empty-zero-row')
 bad=folder/'bad.VertexWeight'
 for value in ({'m.vtx[0]':[('rig:a',float('nan'))]},{'m.vtx[0]':[('rig:a',-.2)]},{'m.vtx[0]':[('rig:a',.2),('rig:a',.3)]},{'m.vtx[-1]':[('rig:a',1)]},{'m.vtx[0]':[('rig:a',True)]}):bad.write_bytes(pickle.dumps(value,2));fails(lambda:read_weight_file(bad))
 for raw in (b'cos\nsystem\n(Vecho bad\ntR.',b'\x80\x02\x82\x01.',b'\x80\x02}b.',b'}',legacy2(data)+b'extra',b'(dVa.vtx[0]\n(l(Vrig:a\nF1.0\ntasVa.vtx[0]\n(l(Vrig:a\nF1.0\ntas.'):
  bad.write_bytes(raw);fails(lambda:read_weight_file(bad))
 report['passed'].append('invalid-values-duplicate-records-truncation-tail-globals-extension-and-build-rejected')
 m,s,k,j=fixture();old=read(k,s);cmds.setAttr(j[0]+'.liw',True);fails(lambda:import_weights(p,nodes=[m]));equal(read(k,s)[1],old[1]);cmds.setAttr(j[0]+'.liw',False)
 other=cmds.createNode('transform',n='other');cmds.parent(j[0],other);cmds.select(clear=True);cmds.joint(n='rig:a');fails(lambda:import_weights(p,nodes=[m]));equal(read(k,s)[1],old[1])
 missing=folder/'missing.VertexWeight';missing.write_bytes(legacy2({'m.vtx[0]':[('missing',1.)]}));fails(lambda:import_weights(missing,nodes=[m]));equal(read(k,s)[1],old[1])
 report['passed'].append('locked-ambiguous-and-missing-influence-preflight-retains-all-weight')
 m,s,k,j=fixture();fraction=folder/'rounded.VertexWeight';fraction.write_bytes(legacy2({'m.vtx[0]':[('rig:a',.33),('rig:b',.66)]}));import_weights(fraction,nodes=[m+'.vtx[0]']);equal(read(k,s)[1][:2],[.66,.33]);cmds.undo();import_weights(fraction,normalized=True,nodes=[m+'.vtx[0]']);equal(read(k,s)[1][:2],[2/3,1/3])
 report['passed'].append('rounded-source-sum-retention-and-explicit-normalization')
 m,s,k,j=fixture();target=cmds.polyPlane(n='second',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,s=True,f=True)[0];tk=cmds.skinCluster(j,target,tsb=True,nw=0)[0];old=read(k,s);told=read(tk,ts);before=ids()
 import ubik_maya_tools.features.skin_editing as editing
 original=editing.write_weights;calls=[0]
 def injected(*args,**kwargs):
  calls[0]+=1
  if calls[0]==2:raise RuntimeError('Injected write failure')
  return original(*args,**kwargs)
 editing.write_weights=injected
 try:
  try:import_weights(p,nodes=[m+'.vtx[0]',target+'.vtx[0]'])
  except RuntimeError:pass
  else:raise AssertionError('Expected failure')
  equal(read(k,s)[1],old[1]);equal(read(tk,ts)[1],told[1]);equal(read(k,s)[2],old[2]);assert ids()==before
 finally:editing.write_weights=original
 report['passed'].append('second-target-write-failure-restores-weight-dq-and-full-node-identity')
 # The original importer clears absent influences. Compare one non-normalized native write.
 cmds.skinPercent(k,m+'.vtx[0]',transformValue=[('rig:a',.23),('rig:b',.77)],normalize=False,zeroRemainingInfluences=True);expected=read(k,s)[1];cmds.undo();import_weights(p,nodes=[m+'.vtx[0]']);equal(read(k,s)[1],expected)
 report['passed'].append('source-native-skinPercent-zero-remaining-influence-parity')
 import ubik_maya_tools.core.legacy_vertex_file as decoder
 normal_bytes,normal_items=decoder.MAX_BYTES,decoder.MAX_ITEMS
 try:
  decoder.MAX_BYTES=4;fails(lambda:decoder.decode_vertex_pickle(legacy2(data)));decoder.MAX_BYTES=normal_bytes
  decoder.MAX_ITEMS=3;fails(lambda:decoder.decode_vertex_pickle(legacy2(data)))
 finally:decoder.MAX_BYTES,decoder.MAX_ITEMS=normal_bytes,normal_items
 for raw in (b'(lp0\ng0\na.',b'h\xff.',b'X\xff\xff\xff\xff.',b'cpymel.core.general\nPyNode\n(Vrig:*\ntR.'):
  bad.write_bytes(raw);fails(lambda:read_weight_file(bad))
 bad.write_bytes(legacy2({'m.vtx[0]':[('rig:*',1.)]}));fails(lambda:read_weight_file(bad))
 report['passed'].append('bounded-file-operations-cycles-memo-unicode-length-and-wildcard-name-rejection')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-legacy-file.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
