"""Balanced 3D search with stable input-order tie breaking."""
import math


class NearestPoints:
    def __init__(self,points):
        self.points=[tuple(float(v) for v in p) for p in points]
        if not self.points or any(len(p)!=3 or any(not math.isfinite(v) for v in p) for p in self.points):
            raise ValueError('来源点需要包含有限的三维坐标。')
        def build(indices,depth):
            if not indices:return None
            axis=depth%3;indices.sort(key=lambda i:(self.points[i][axis],i));middle=len(indices)//2
            return indices[middle],axis,build(indices[:middle],depth+1),build(indices[middle+1:],depth+1)
        self.tree=build(list(range(len(self.points))),0)

    def nearest(self,point):
        point=tuple(float(v) for v in point)
        if len(point)!=3 or any(not math.isfinite(v) for v in point):raise ValueError('目标点坐标无效。')
        best=[math.inf,len(self.points)]
        def search(node):
            if node is None:return
            i,axis,left,right=node;p=self.points[i];distance=sum((a-b)**2 for a,b in zip(p,point))
            if (distance,i)<tuple(best):best[:]=distance,i
            delta=point[axis]-p[axis];near,far=(left,right) if delta<=0 else (right,left)
            search(near)
            if delta*delta<=best[0]:search(far)
        search(self.tree)
        return best[1],math.sqrt(best[0])
