"""Independent geometric presets; no legacy curve point tables are embedded."""
import math

STYLES=('sphere','cube','pyramid','diamond','cylinder','circle','square','triangle',
        'arrow','double_arrow','two_arrow_circle','four_arrow_circle','cross','arc90','arc270','locator')

def ring(radius=1.,height=0.,segments=32):
    return [(radius*math.cos(2*math.pi*i/segments),height,radius*math.sin(2*math.pi*i/segments)) for i in range(segments+1)]

def preset(style):
    """Return independent open degree-one paths in local coordinates."""
    if style not in STYLES:raise ValueError('控制器形状无效。')
    if style=='circle':return [ring()]
    if style=='sphere':
        r=ring();return [r,[(x,z,y) for x,y,z in r],[(y,x,z) for x,y,z in r]]
    if style in ('cube','pyramid','diamond'):
        if style=='cube':
            p=[(x*.5,y*.5,z*.5) for x,y,z in ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1))]
            edges=[(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]
        elif style=='pyramid':
            p=[(0,1,0),(-1,-.5,-1),(1,-.5,-1),(1,-.5,1),(-1,-.5,1)];edges=[(0,i) for i in range(1,5)]+[(1,2),(2,3),(3,4),(4,1)]
        else:
            p=[(0,1,0),(0,-1,0),(1,0,0),(0,0,1),(-1,0,0),(0,0,-1)];edges=[(a,i) for a in (0,1) for i in range(2,6)]+[(2,3),(3,4),(4,5),(5,2)]
        return [[p[a],p[b]] for a,b in edges]
    if style=='cylinder':return [ring(height=1),ring(height=-1)]+[[(math.cos(a),-1,math.sin(a)),(math.cos(a),1,math.sin(a))] for a in (0,math.pi/2,math.pi,math.pi*1.5)]
    if style=='square':return [[(1,0,1),(1,0,-1),(-1,0,-1),(-1,0,1),(1,0,1)]]
    if style=='triangle':return [[(math.cos(a),0,math.sin(a)) for a in (math.pi/2,math.pi*7/6,math.pi*11/6,math.pi/2)]]
    if style in ('arrow','double_arrow'):
        p=[(0,1.5),(1,.5),(.4,.5),(.4,-1),(-.4,-1),(-.4,.5),(-1,.5),(0,1.5)]
        if style=='double_arrow':p=[(0,2),(1,1),(.4,1),(.4,-1),(1,-1),(0,-2),(-1,-1),(-.4,-1),(-.4,1),(-1,1),(0,2)]
        return [[(x,0,z) for x,z in p]]
    if style in ('two_arrow_circle','four_arrow_circle'):
        p=[];count=2 if style=='two_arrow_circle' else 4
        for i in range(count):
            a=2*math.pi*i/count
            for da,r in ((-.16,2),(-.16,2.25),(-.32,2.25),(0,2.8),(.32,2.25),(.16,2.25),(.16,2)):
                p.append((r*math.cos(a+da),0,r*math.sin(a+da)))
            end=2*math.pi*(i+1)/count-.16
            p.extend((2*math.cos(t),0,2*math.sin(t)) for t in [a+.16+(end-a-.16)*j/12 for j in range(1,13)])
        return [p+[p[0]]]
    if style=='cross':
        p=[(-.5,-1.5),(-.5,-.5),(-1.5,-.5),(-1.5,.5),(-.5,.5),(-.5,1.5),(.5,1.5),(.5,.5),(1.5,.5),(1.5,-.5),(.5,-.5),(.5,-1.5),(-.5,-1.5)]
        return [[(x,0,z) for x,z in p]]
    if style in ('arc90','arc270'):
        angle=math.pi/2 if style=='arc90' else math.pi*1.5;steps=int(angle/(math.pi/24))
        p=[(2.5,0,.8),(3.5,0,0),(3,0,0)]
        p += [(3*math.cos(-angle*i/steps),0,3*math.sin(-angle*i/steps)) for i in range(1,steps+1)]
        p += [(2*math.cos(-angle*i/steps),0,2*math.sin(-angle*i/steps)) for i in range(steps,-1,-1)]
        return [p+[(1.5,0,0),p[0]]]
    return [[(-1,0,0),(1,0,0)],[(0,-1,0),(0,1,0)],[(0,0,-1),(0,0,1)]]

def transformed(paths,size=1.,axis='X',angle=0.):
    if axis not in 'XYZ' or len(axis)!=1 or not math.isfinite(angle) or not math.isfinite(size) or size<=0:raise ValueError('形状大小应为正数，旋转轴和角度应有效。')
    a=math.radians(angle);c=math.cos(a);s=math.sin(a);out=[]
    for path in paths:
        q=[]
        for x,y,z in path:
            if axis=='X':p=(x,y*c-z*s,y*s+z*c)
            elif axis=='Y':p=(x*c+z*s,y,-x*s+z*c)
            else:p=(x*c-y*s,x*s+y*c,z)
            q.append(tuple(v*size for v in p))
        out.append(q)
    return out
