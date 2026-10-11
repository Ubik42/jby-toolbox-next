"""Static source-coordinate comparison; never executes legacy MEL."""
import hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.features.kk_shapes import preset,LABELS
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
config=json.loads((ROOT/'config/project.json').read_text(encoding='utf-8'))
catalog=json.loads((ROOT/'reports/source-audit/tool-catalog.json').read_text(encoding='utf-8'))
entry=next(e for e in catalog if e['id']=='b305c24b58c2')
raw=(Path(config['reference_root'])/entry['path']).read_bytes()
assert hashlib.sha256(raw).hexdigest()==entry['sha256']
source=raw.decode('gb18030')
f=r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)'
original={int(n):[tuple(map(float,p)) for p in re.findall(r'-p\s*'+f+r'\s+'+f+r'\s+'+f,line)] for n,line in re.findall(r'global proc shp(\d+)\s*\(\).*?curve (.*?);',source,re.S)}
rows=[];fig=plt.figure(figsize=(14,19))
for number in range(1,29):
    old=original[number];paths=preset(number);new=[p for path in paths for p in path]
    oldbounds=[[min(p[a] for p in old),max(p[a] for p in old)] for a in range(3)];newbounds=[[min(p[a] for p in new),max(p[a] for p in new)] for a in range(3)]
    rows.append(dict(shape=number,label=LABELS[number-1],source_points=len(old),new_points=len(new),new_paths=len(paths),source_bounds=oldbounds,new_bounds=newbounds,contour_status='independent-rebuild-visual-review-pending'))
    ax=fig.add_subplot(7,4,number,projection='3d')
    for path,color,width in [(old,'#1775b6',1.2)]+[(p,'#e87818',.9) for p in paths]:ax.plot([p[0] for p in path],[p[2] for p in path],[p[1] for p in path],color=color,linewidth=width)
    flatxy=max(abs(p[2]) for p in old)<1e-4;flatxz=max(abs(p[1]) for p in old)<1e-4
    ax.view_init(elev=0 if flatxy else 90 if flatxz else 23,azim=-90 if flatxy else -90 if flatxz else -55)
    maxrange=max(max(p[a] for p in old+new)-min(p[a] for p in old+new) for a in range(3))
    for axis,a in [('x',0),('y',2),('z',1)]:
        center=(min(p[a] for p in old+new)+max(p[a] for p in old+new))/2;getattr(ax,'set_'+axis+'lim')(center-maxrange*.55,center+maxrange*.55)
    ax.set_box_aspect((1,1,1));ax.set_axis_off();ax.set_title(f'{number:02d}',fontsize=12)
fig.suptitle('KK source (blue) / independent rebuild (orange)',fontsize=16);fig.tight_layout();fig.savefig(ROOT/'reports/images/kk-shape-comparison.png',dpi=130);plt.close(fig)
(ROOT/'reports/source-audit/kk-shape-geometry.json').write_text(json.dumps(dict(status='review-pending',source_id=entry['id'],source_sha256=entry['sha256'],source_executed=False,priority_contours=[8,10,15],sampling_topology_review_pending=True,shapes=rows),ensure_ascii=False,indent=2),encoding='utf-8')
print('28 shapes compared statically; visual review pending')
