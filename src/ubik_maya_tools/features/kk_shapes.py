"""Independent procedural geometry for the 28 KK controller concepts.

Names and geometric intent follow Karim Kashefy's kk_controllers 1.8.
These formulas and paths are newly constructed, not embedded legacy CV tables.
"""
import math

LABELS = (
    '立方体', '单向平面箭头', '圆弧空间旋转箭头', '四分之一圆弧双箭头',
    '双向空间箭头', '球体与六轴尖刺', '楔形箭头', '弯曲帽形轮廓',
    '双向平面箭头', '手掌', '六轴空间箭头', '小球体', '四向平面箭头',
    '大半球', '脚掌笼', '眼睛与瞳孔', '弯曲四向箭头', '分区圆环与轴向箭头',
    '钥匙', '圆环与长箭头', '圆环与长柄', '星形环与长柄', '宽十字',
    '方锥', '三轴箭头与方框', '倾斜八向箭头', '带宽旋转箭头', '圆柱笼',
)


def _xy(points):return [(x, y, 0.) for x, y in points]
def _xz(points):return [(x, 0., z) for x, z in points]
def _arc(radius, start=0., end=360., samples=32, plane='XZ', center=(0.,0.,0.)):
    points=[]
    for i in range(samples+1):
        t=math.radians(start+(end-start)*i/samples);a=radius*math.cos(t);b=radius*math.sin(t)
        point=(a,0.,b) if plane=='XZ' else (a,b,0.) if plane=='XY' else (0.,a,b)
        points.append(tuple(x+y for x,y in zip(point,center)))
    return points


def _arrow(length=3., base=2., half=.4, axis=0, sign=1., start=(0.,0.,0.), sides=4):
    """A shaft, a polygonal arrow-head base and all apex edges."""
    tip=list(start);tip[axis]+=sign*length
    ring=[];cross=[a for a in range(3) if a!=axis]
    for i in range(sides):
        p=list(start);p[axis]+=sign*base;t=2*math.pi*i/sides
        p[cross[0]]+=half*math.cos(t);p[cross[1]]+=half*math.sin(t);ring.append(tuple(p))
    p=list(start);p[axis]+=sign*base
    return [[start,tuple(p),tuple(tip)],ring+[ring[0]]]+[[v,tuple(tip)] for v in ring]


def _flat_cross(extent=5.,shaft=1.,head=2.,arrow=True,neck=None):
    base=extent-head if neck is None else neck
    quadrant=[(shaft,shaft),(base,shaft),(base,head),(extent,0.),(base,-head),(base,-shaft),(shaft,-shaft)] if arrow else [(shaft,shaft),(extent,shaft),(extent,-shaft),(shaft,-shaft)]
    points=[]
    for k in range(4):
        for x,y in quadrant:
            for _ in range(k):x,y=y,-x
            if not points or (x,y)!=points[-1]:points.append((x,y))
    return points+[points[0]]


def _box(half=1.,height=None):
    h=half if height is None else height
    return [[(-half,-h,-half),(half,-h,-half),(half,-h,half),(-half,-h,half),(-half,-h,-half)],
            [(-half,h,-half),(half,h,-half),(half,h,half),(-half,h,half),(-half,h,-half)]]+[
                [(x,-h,z),(x,h,z)] for x in (-half,half) for z in (-half,half)]


def _hand():
    # Outline starts at the wrist, traverses thumb, then index-to-little fingers.
    outline=[(-1.4,-2.6),(-2.1,-.6),(-3.4,.5),(-4.,1.3),(-3.8,1.65),(-3.1,1.55),(-2.,.6),(-1.7,.9)]
    for center,height,radius,web in [(-1.4,4.7,.37,1.7),(-.4,5.2,.4,1.6),(.65,4.8,.38,1.1),(1.7,3.7,.36,.3)]:
        outline.append((center-radius,web))
        outline.extend((center+radius*math.cos(t),height-radius+radius*math.sin(t)) for t in [math.pi-math.pi*i/8 for i in range(9)])
        outline.append((center+radius,web))
    outline.extend([(2.9,-.1),(2.5,-1.7),(1.6,-2.6),outline[0]])
    return [_xy(outline)]


def _foot():
    # Elliptic sole with a broader toe and a domed instep.
    sole=[];ridge=[]
    for i in range(41):
        t=2*math.pi*i/40;z=2.15*math.sin(t)+.03
        x=.845*math.cos(t)*(.83+.17*(math.sin(t)+1)/2)
        sole.append((x,0.,z));ridge.append((x*.83,1.2*(1-math.sin(t)**2)**.5,z))
    return [sole,ridge,[(0.,0.,-2.12),(0.,.8,-1.3),(0.,1.2,.55),(0.,.65,1.6),(0.,0.,2.18)]]


def preset(number):
    """Return newly generated degree-one paths, in source-scale local space."""
    if isinstance(number,bool) or not isinstance(number,int) or not 1<=number<=28:
        raise ValueError('KK 形状编号应为 1–28。')
    if number==1:return _box()
    if number==2:return [_xz([(-4.,0.),(-2.,1.),(-2.45,.1),(2.,.1),(2.55,.74),(3.24,.74),(2.57,0.),(3.24,-.74),(2.55,-.74),(2.,-.1),(-2.45,-.1),(-2.,-1.),(-4.,0.)])]
    if number==3:return [_arc(3.,135.,450.,28)]+_arrow(.9,0.,.59,axis=0,sign=-1.,start=(0.,0.,3.))
    if number==4:
        return [_arc(3.69,180.,270.,12)]+_arrow(1.93,0.,.24,axis=2,start=(-3.69,0.,0.))+_arrow(1.93,0.,.24,axis=0,start=(0.,0.,-3.69))
    if number==5:return _arrow(7.,5.38,.5)+_arrow(7.,5.38,.5,sign=-1.)
    if number in (6,12):
        result=[_arc(1.,plane=p,samples=16) for p in ('XY','XZ','YZ')]
        if number==6:result += [[(0.,0.,0.),tuple(2.*sign if i==axis else 0. for i in range(3))] for axis in range(3) for sign in (-1.,1.)]
        return result
    if number==7:
        tip=(-2.,0.,0.)
        return [[tip,(1.,0.,1.),(1.,0.,-1.),tip], [tip,(1.,1.,0.),(1.,0.,0.),(1.,-1.,0.),tip]]
    if number==8:
        ring=[(.935*math.cos(t),1.276-.979*abs(math.sin(t)),1.994*math.sin(t)) for t in [2*math.pi*i/40 for i in range(41)]]
        arch=[(.935*math.cos(t),1.276+.935*math.sin(t),0.) for t in [math.pi*i/16 for i in range(17)]]
        return [ring,arch]
    if number==9:return [_xz([(-5.,0.),(-3.,2.),(-3.,1.),(3.,1.),(3.,2.),(5.,0.),(3.,-2.),(3.,-1.),(-3.,-1.),(-3.,-2.),(-5.,0.)])]
    if number==10:return _hand()
    if number==11:return [path for axis in range(3) for sign in (-1.,1.) for path in _arrow(3.27,1.74,.365,axis,sign)]
    if number==13:return [_xz(_flat_cross())]
    if number==14:return [_arc(6.284,plane='XZ',samples=40),_arc(6.284,0.,180.,20,'XY'),_arc(6.284,-90.,90.,20,'YZ')]
    if number==15:return _foot()
    if number==16:
        upper=[(2.51*(1-2*i/20),1.19*math.sin(math.pi*i/20),0.) for i in range(21)]
        lower=[(2.51*(-1+2*i/20),-1.19*math.sin(math.pi*i/20),0.) for i in range(21)]
        return [upper+lower[1:],_arc(.957,plane='XY',center=(0.,.23,0.),samples=24)]
    if number==17:
        points=_flat_cross(8.71,1.637,4.91,neck=7.04);out=[]
        # Subdivide before projection so the arms follow a dome.
        for a,b in zip(points,points[1:]):
            for i in range(4):
                x=a[0]+(b[0]-a[0])*i/4;y=a[1]+(b[1]-a[1])*i/4
                r=min(8.731,max(abs(x),abs(y)));z=math.sqrt(max(0.,8.731**2-r*r))-8.731;out.append((x,y,z))
        return [out+[out[0]]]
    if number==18:return [_arc(10.,samples=16)]+[[(0.,0.,0.),p] for p in ((10.,0.,0.),(-10.,0.,0.),(0.,0.,10.),(0.,0.,-10.))]+_arrow(28.,20.,4.,axis=1)
    if number==19:
        # Round head with opening, wide neck, shaft and two key teeth.
        rings=[]
        for rx,ry in ((3.35,2.42),(2.4,1.71)):
            rings.append([(rx*math.cos(t),7.32+ry*math.sin(t),0.) for t in [2*math.pi*i/24 for i in range(25)]])
        return rings+[_xy([(-.7,4.9),(-.7,-8.72),(2.26,-8.72),(2.26,-7.2),(.7,-7.2),(.7,-5.8),(2.26,-5.8),(2.26,-4.3),(.7,-4.3),(.7,4.9)])]
    if number==20:return [_arc(4.,plane='XY',samples=24)]+[_xy([(0.,0.),(0.,24.),(-4.,24.),(0.,32.),(4.,24.),(0.,24.)])]
    if number==21:return [_arc(1.445,plane='XY',center=(0.,11.557,0.),samples=24),[(0.,0.,0.),(0.,10.112,0.)]]
    if number==22:
        star=[(r*math.cos(t),11.535+r*math.sin(t),0.) for i in range(24) for r,t in [(1.445 if i%2==0 else .435,2*math.pi*i/24+math.pi/2)]]
        return [star+[star[0]],[(0.,0.,0.),(0.,10.09,0.)]]
    if number==23:return [_xy(_flat_cross(6.4,1.6,arrow=False))]
    if number==24:
        base=[(-2.,0.,-2.),(2.,0.,-2.),(2.,0.,2.),(-2.,0.,2.)]
        return [base+[base[0]]]+[[v,(0.,8.,0.)] for v in base]
    if number==25:return [path for axis in range(3) for path in _arrow(27.75,22.58,1.411,axis,sides=6)]+[
        [(0.,0.,0.),(5.644,0.,0.),(5.644,5.644,0.),(0.,5.644,0.),(0.,5.644,5.644),(0.,0.,5.644),(5.644,0.,5.644),(5.644,0.,0.)]]
    if number==26:
        result=[]
        for i in range(8):
            angle=2*math.pi*i/8;dx=math.cos(angle);dy=math.sin(angle)
            tip=(6.223*dx,6.223*dy,6.223);center=(4.525*dx,4.525*dy,4.525);left=(center[0]-.8*dy,center[1]+.8*dx,center[2]);right=(center[0]+.8*dy,center[1]-.8*dx,center[2])
            result += [[(0.,0.,0.),center,left,tip,right,center]]
        return result+_arrow(16.625,12.091,1.511,axis=2)
    if number==27:
        outer=_arc(8.,-90.,180.,24);inner=_arc(6.,180.,-90.,24)
        return [outer+[(-10.12,0.,0.),(-6.96,0.,-6.32),(-3.8,0.,0.)]+inner+[outer[0]]]
    return [_arc(6.,samples=24),_arc(6.,samples=24,center=(0.,6.,0.))]+[[(x,0.,z),(x,6.,z)] for x,z in ((6.,0.),(-6.,0.),(0.,6.),(0.,-6.))]


def knots(path, distance=False):
    """Preserve uniform versus length-based degree-one parameter convention."""
    if not distance:return list(range(len(path)))
    values=[0.]
    for a,b in zip(path,path[1:]):values.append(values[-1]+max(1e-8,math.dist(a,b)))
    return values
