"""Turn procedural line networks into one degree-one controller stroke."""
import heapq
import math


def single_trace(paths, closed=False):
    """Split junctions, bridge components and retrace only necessary edges.

    This defines a stable new point order; it does not reproduce legacy CV order.
    """
    if len(paths)==1:return list(paths[0])
    points=[];segments=[]
    span=max(abs(v) for path in paths for p in path for v in p)
    tolerance=max(1.,span)*1e-6
    def vertex(p):
        for i,q in enumerate(points):
            if math.dist(p,q)<=tolerance:return i
        points.append(tuple(p));return len(points)-1
    for path in paths:
        vertices=[vertex(p) for p in path]
        segments.extend((a,b) for a,b in zip(vertices,vertices[1:]) if a!=b)
    graph={i:set() for i in range(len(points))}
    def link(a,b):graph[a].add(b);graph[b].add(a)
    for a,b in segments:
        start=points[a];delta=[y-x for x,y in zip(start,points[b])];length2=sum(v*v for v in delta);splits=[(0.,a),(1.,b)]
        for i,p in enumerate(points):
            if i in (a,b):continue
            t=sum((v-x)*d for v,x,d in zip(p,start,delta))/length2
            if 0.<t<1. and math.dist(p,[x+t*d for x,d in zip(start,delta)])<=tolerance:splits.append((t,i))
        splits.sort()
        for (_,u),(_,v) in zip(splits,splits[1:]):link(u,v)
    def components():
        unseen=set(graph);out=[]
        while unseen:
            queue=[min(unseen)];group=set()
            while queue:
                n=queue.pop()
                if n in group:continue
                group.add(n);queue.extend(graph[n]-group)
            unseen-=group;out.append(group)
        return out
    groups=components()
    while len(groups)>1:
        _,a,b=min((math.dist(points[a],points[b]),a,b) for a in groups[0] for group in groups[1:] for b in group)
        link(a,b);groups=components()
    edges=[]
    for a in graph:
        for b in sorted(graph[a]):
            if a<b:edges.append((a,b))
    odd=sorted(n for n in graph if len(graph[n])%2)
    start=0
    if odd and not closed:
        start=min(odd,key=lambda n:(math.dist(points[n],points[0]),n))
        end=max((n for n in odd if n!=start),key=lambda n:(math.dist(points[n],points[start]),-n))
        odd.remove(start);odd.remove(end)
    def shortest(a):
        distances={a:0.};parents={};queue=[(0.,a)]
        while queue:
            distance,n=heapq.heappop(queue)
            if distance!=distances[n]:continue
            for q in sorted(graph[n]):
                d=distance+math.dist(points[n],points[q])
                if d<distances.get(q,float('inf')):
                    distances[q]=d;parents[q]=n;heapq.heappush(queue,(d,q))
        return distances,parents
    if not closed and not odd and all(len(graph[n])%2==0 for n in graph):
        distances,parents=shortest(start)
        b=max(graph,key=lambda n:(distances[n],-n))
        while b!=start:
            parent=parents[b];edges.append((parent,b));b=parent
    while odd:
        a=odd.pop(0);distances,parents=shortest(a)
        b=min(odd,key=lambda n:(distances[n],n));odd.remove(b)
        while b!=a:
            parent=parents[b];edges.append((parent,b));b=parent
    adjacent={n:[] for n in graph}
    for i,(a,b) in enumerate(edges):adjacent[a].append((b,i));adjacent[b].append((a,i))
    used=set();stack=[start];walk=[]
    while stack:
        n=stack[-1]
        while adjacent[n] and adjacent[n][-1][1] in used:adjacent[n].pop()
        if not adjacent[n]:walk.append(stack.pop());continue
        q,edge=adjacent[n].pop();used.add(edge);stack.append(q)
    if len(used)!=len(edges):raise ValueError('控制器路径存在未连接的边线。')
    return [points[n] for n in reversed(walk)]
