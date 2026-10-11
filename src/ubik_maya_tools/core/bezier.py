"""Bounded cubic easing and weight distributions, without Maya dependencies."""
import math

DEFAULT_CURVE=((0.,0.),(1/3,0.),(2/3,1.),(1.,1.))
def curve_value(x,curve=DEFAULT_CURVE):
    if len(curve)!=4 or any(len(p)!=2 or any(not math.isfinite(v) or not 0<=v<=1 for v in p) for p in curve):
        raise ValueError('曲线控制点应为 0 到 1 之间的有限数值。')
    if curve[0]!=(0.,0.) or curve[3]!=(1.,1.): raise ValueError('曲线端点应为 (0,0) 和 (1,1)。')
    if x<=0: return 0.
    if x>=1: return 1.
    low,high=0.,1.
    def cubic(axis,t):
        s=1-t; return sum(w*p[axis] for w,p in zip((s**3,3*t*s*s,3*t*t*s,t**3),curve))
    for _ in range(48):
        t=(low+high)*.5
        if cubic(0,t)<x: low=t
        else: high=t
    return cubic(1,(low+high)*.5)

def projected(point,origin,axis):
    denominator=sum(v*v for v in axis)
    if denominator<1e-12: raise ValueError('骨骼方向为零，工具无法计算权重。')
    return sum((p-o)*v for p,o,v in zip(point,origin,axis))/denominator

def split_distribution(projections,total,curve,radius):
    remainder=1.; values=[]
    for x in projections:
        next_remainder=min(remainder,curve_value(x/radius+.5,curve))
        values.append((remainder-next_remainder)*total); remainder=next_remainder
    return values+[remainder*total]

def distance_distribution(distances,total,curve,radius,old):
    samples=[1-curve_value(d/radius,curve) for d in distances]; summed=sum(samples)
    # Keep original values beyond all joint radii; this preserves locked mass and normalization.
    return [v/summed*total for v in samples] if summed>1e-12 else list(old)

def chain_order(points):
    if len(points)<2: raise ValueError('该模式需要至少两个可编辑骨骼。')
    a,b=min(((i,j) for i in range(len(points)) for j in range(i+1,len(points))),key=lambda pair:(math.dist(points[pair[0]],points[pair[1]]),pair))
    ordered=[a,b]; remaining=set(range(len(points)))-{a,b}
    while remaining:
        i,end=min(((i,end) for i in remaining for end in (0,-1)),key=lambda pair:(math.dist(points[pair[0]],points[ordered[pair[1]]]),pair))
        ordered.insert(0,i) if end==0 else ordered.append(i); remaining.remove(i)
    return ordered

def topology_partition(adjacency,seeds,active):
    owners={}; regions=[{seed} for seed in seeds]; remaining=set(active)
    for owner,seed in enumerate(seeds):
        if seed in active and seed not in owners: owners[seed]=owner; remaining.discard(seed)
    while remaining:
        progress=False
        for owner,region in enumerate(regions):
            grown={n for i in region for n in adjacency[i]} & remaining
            if grown:
                region.update(grown); remaining-=grown; owners.update((n,owner) for n in grown); progress=True
        if not progress: raise ValueError('有权重的拓扑区域无法到达眼皮骨骼的起始点。请为独立表面添加骨骼，或减少作用范围。')
    return owners
