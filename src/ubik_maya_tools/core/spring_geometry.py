"""Finite capsule and plane contacts, independent of Maya and Qt."""
import math
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,s):return tuple(x*s for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def length(a):return math.sqrt(dot(a,a))
def unit(a,fallback=(0.,1.,0.)):
    size=length(a);return mul(a,1./size) if size>1e-10 else fallback
def lerp(a,b,t):return add(mul(a,1.-t),mul(b,t))
def nearest_on_segment(p,a,b):
    d=sub(b,a);size=dot(d,d);t=max(0.,min(1.,dot(sub(p,a),d)/size)) if size>1e-20 else 0.
    return add(a,mul(d,t))
def capsule_distance(point,a,b,radius):return length(sub(point,nearest_on_segment(point,a,b)))-radius
def capsule_boundary(point,a,b,radius,fallback=(0.,1.,0.)):
    axis=nearest_on_segment(point,a,b);direction=sub(point,axis)
    if length(direction)<1e-10:
        along=unit(sub(b,a),(1.,0.,0.));direction=sub(fallback,mul(along,dot(fallback,along)))
        if length(direction)<1e-10:direction=sub((0.,0.,1.),mul(along,dot((0.,0.,1.),along)))
    return add(axis,mul(unit(direction),radius))
def fixed_length_capsule(base,point,a,b,radius):
    """Nearest angular correction on a fixed-length bone, with exact sphere caps."""
    bone_length=length(sub(point,base));candidate=point
    for _ in range(64):
        if capsule_distance(candidate,a,b,radius)>=-1e-7:return candidate
        center=nearest_on_segment(candidate,a,b);away=sub(base,center);distance=length(away)
        if bone_length<=1e-10 or bone_length+distance<radius-1e-7:raise ValueError('碰撞胶囊包住了骨骼可达范围。用户需要缩小胶囊或调整骨骼位置。')
        direction=unit(sub(candidate,base));axis=unit(away)
        if distance<=1e-10:
            along=unit(sub(b,a),(1.,0.,0.));direction=unit(sub((0.,1.,0.),mul(along,dot((0.,1.,0.),along))),(0.,0.,1.))
        else:
            cosine=max(-1.,min(1.,(radius*radius-distance*distance-bone_length*bone_length)/(2.*bone_length*distance)))
            tangent=sub(direction,mul(axis,dot(direction,axis)))
            if length(tangent)<1e-10:tangent=sub((0.,1.,0.),mul(axis,dot((0.,1.,0.),axis)))
            if length(tangent)<1e-10:tangent=sub((0.,0.,1.),mul(axis,dot((0.,0.,1.),axis)))
            direction=add(mul(axis,cosine),mul(unit(tangent),math.sqrt(max(0.,1.-cosine*cosine))))
        candidate=add(base,mul(direction,bone_length))
    if capsule_distance(candidate,a,b,radius)<-1e-5:raise ValueError('骨骼长度与胶囊碰撞限制无法同时满足。用户需要调整碰撞对象。')
    return candidate
def segment_capsule_contact(start,end,a,b,radius):
    """Earliest boundary crossed by a finite sweep, including inside starts."""
    motion=sub(end,start);size=dot(motion,motion)
    if size<1e-20:return capsule_boundary(end,a,b,radius) if capsule_distance(end,a,b,radius)<0 else None
    candidates=[]
    for center in (a,b):
        m=sub(start,center);qb=dot(m,motion);qc=dot(m,m)-radius*radius;disc=qb*qb-size*qc
        if disc>=0:
            for t in ((-qb-math.sqrt(disc))/size,(-qb+math.sqrt(disc))/size):
                if 0<=t<=1:
                    point=add(start,mul(motion,t))
                    if abs(capsule_distance(point,a,b,radius))<1e-7*max(1.,radius):candidates.append((t,point))
    axis=sub(b,a);axis_size=dot(axis,axis)
    if axis_size>1e-20:
        m=sub(start,a);n=sub(motion,mul(axis,dot(motion,axis)/axis_size));v=sub(m,mul(axis,dot(m,axis)/axis_size));qa=dot(n,n);qb=dot(v,n);qc=dot(v,v)-radius*radius;disc=qb*qb-qa*qc
        if qa>1e-20 and disc>=0:
            for t in ((-qb-math.sqrt(disc))/qa,(-qb+math.sqrt(disc))/qa):
                if 0<=t<=1:
                    point=add(start,mul(motion,t));u=dot(sub(point,a),axis)/axis_size
                    if 0<=u<=1:candidates.append((t,point))
    if candidates:return min(candidates,key=lambda e:e[0])[1]
    return capsule_boundary(end,a,b,radius,sub(end,start)) if capsule_distance(end,a,b,radius)<0 else None
def plane_contact(base,point,matrix,width,depth):
    """One-sided finite rectangle. Matrix inversion is supplied by the host."""
    # Host passes both points in plane-local coordinates.
    if base[1]>=-1e-8 and point[1]<0 and abs(point[0])<=width*.5+1e-8 and abs(point[2])<=depth*.5+1e-8:return (point[0],0.,point[2])
    return None
