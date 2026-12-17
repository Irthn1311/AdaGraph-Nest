"""P0 constructive baseline. This is NOT Sparrow or the full AdaGraph-Nest.
Safely packs generous AABBs; original shapes exported by rigid transformation.
"""
import argparse,json,math,time,random,itertools
from collections import Counter,defaultdict
from pathlib import Path
from geometry import area,validate

GAP=1.001 # > official 1 mm, with f64 margin

def oriented(t,theta):
    if 'radius' in t:
        r=t['radius'];return (2*r,2*r,{'center':(r,r)},0)
    c,s=math.cos(theta),math.sin(theta)
    v=[(c*x-s*y,s*x+c*y) for x,y in t['vertices']]
    x,y=zip(*v);lo=min(x),min(y)
    v=[(a-lo[0],b-lo[1]) for a,b in v]
    return max(x)-lo[0],max(y)-lo[1],{'vertices':v},theta

def variants(t,rich):
    angles=[0,math.pi/2]
    if rich and 'vertices' in t:
        v=t['vertices']
        edges=[(math.hypot(b[0]-a[0],b[1]-a[1]),math.atan2(b[1]-a[1],b[0]-a[0])) for a,b in zip(v,v[1:]+v[:1])]
        for _,a in sorted(edges,reverse=True)[:8]:
            z=(-a)%(math.pi/2);angles.extend((z,z+math.pi/2))
    vs=[]
    for a in angles:
        v=oriented(t,a)
        if not any(abs(v[0]-u[0])<1e-8 and abs(v[1]-u[1])<1e-8 for u in vs):vs.append(v)
    # Bounding-area filter limits cost; keep all orthogonal choices plus top alternatives.
    return vs[:2]+sorted(vs[2:],key=lambda v:(v[0]+GAP)*(v[1]+GAP))[:6]

class FreeRects:
    def __init__(self,L,W): self.free=[(0.,0.,L+GAP,W+GAP)]
    def place(self,vs,mode):
        best=None
        for j,(x,y,w,h) in enumerate(self.free):
            for v in vs:
                a,b=v[0]+GAP,v[1]+GAP
                if a>w+1e-9 or b>h+1e-9: continue
                dx,dy=w-a,h-b
                score=(min(dx,dy),max(dx,dy),x,y) if mode=='short' else ((w*h-a*b,min(dx,dy),x,y) if mode=='area' else (x+a,y+b,min(dx,dy),max(dx,dy)))
                if best is None or score<best[0]:best=(score,x,y,a,b,v)
        if best is None:return None
        _,x,y,a,b,v=best
        nx=[]
        for rx,ry,rw,rh in self.free:
            if x>=rx+rw-1e-10 or x+a<=rx+1e-10 or y>=ry+rh-1e-10 or y+b<=ry+1e-10:
                nx.append((rx,ry,rw,rh));continue
            if x>rx+1e-9:nx.append((rx,ry,x-rx,rh))
            if x+a<rx+rw-1e-9:nx.append((x+a,ry,rx+rw-x-a,rh))
            if y>ry+1e-9:nx.append((rx,ry,rw,y-ry))
            if y+b<ry+rh-1e-9:nx.append((rx,y+b,rw,ry+rh-y-b))
        # Remove duplicates and contained free rectangles.
        nx=sorted(set(nx),key=lambda r:r[2]*r[3],reverse=True)
        out=[]
        for rx,ry,rw,rh in nx:
            if not any(kx<=rx+1e-10 and ky<=ry+1e-10 and kx+kw>=rx+rw-1e-10 and ky+kh>=ry+rh-1e-10 for kx,ky,kw,kh in out):
                out.append((rx,ry,rw,rh))
        self.free=out
        coords=v[2]
        if 'center' in coords:
            a,b=coords['center'];return {'center':[a+x,b+y]}
        return {'vertices':[[a+x,b+y] for a,b in coords['vertices']]}

def pack(instance,order,vs,mode,deadline):
    fr=FreeRects(instance['L'],instance['W'])
    counts=Counter(); placed=defaultdict(list)
    for i in order:
        if time.monotonic()>=deadline:break
        q=fr.place(vs[i],mode)
        if q is None:break
        placed[i].append(q);counts[i]+=1
    n=min(counts[i]//t['quantity'] for i,t in enumerate(instance['pieces']))
    result=[]
    for i,t in enumerate(instance['pieces']):
        for k,p in enumerate(placed[i][:n*t['quantity']]):
            result.append({'set_id':1+k//t['quantity'],'piece_id':t['id'],**p})
    return n,result

def solve(instance,seconds=3.0,mode='portfolio',seed=555):
    start=time.monotonic()
    deadline=start+max(0,seconds)
    search_deadline=deadline-min(.25,seconds*.1)
    types=instance['pieces'];A=sum(area(p)*p['quantity'] for p in types)
    ub=math.floor(instance['L']*instance['W']/A+1e-12)
    basic= [variants(p,False) for p in types]
    order=sorted(range(len(types)),key=lambda i: area(types[i]),reverse=True)
    one=[i for i in order for _ in range(types[i]['quantity'])]
    # baseline's one set at a time ordering; no instance identifier used
    n,best=pack(instance,itertools.chain.from_iterable(itertools.repeat(one,ub)),basic,'short',search_deadline)
    history=[(time.monotonic()-start,n,'set-greedy')]
    if mode=='portfolio' and n<ub:
        rich=[variants(p,True) for p in types]
        # This bound applies only to the conservative AABB search, not the full problem.
        bboxA=sum(min((v[0]+GAP)*(v[1]+GAP) for v in rich[i])*p['quantity'] for i,p in enumerate(types))
        bmax=min(ub,math.floor((instance['L']+GAP)*(instance['W']+GAP)/bboxA+1e-12))
        rng=random.Random(seed)
        sortkeys=[lambda i:area(types[i]),lambda i:min(v[0]*v[1] for v in rich[i]),lambda i:max(max(v[0],v[1]) for v in rich[i]),lambda i:max(min(v[0],v[1]) for v in rich[i])]
        for k in range(bmax,n,-1):
            if time.monotonic()>=search_deadline:break
            for j in range(9):
                if time.monotonic()>=search_deadline or k<=n:break
                ids=list(range(len(types)))
                if j<4:ids.sort(key=sortkeys[j],reverse=True)
                else:rng.shuffle(ids)
                targets=(i for i in ids for _ in range(k*types[i]['quantity']))
                m,c=pack(instance,targets,rich,['short','area','left'][j%3],search_deadline)
                if m>n:n,best=m,c;history.append((time.monotonic()-start,n,f'target-{k}-try-{j}'))
    result={'placements':best}
    return result,{'sets':n,'area_bound':ub,'history':history,'search_seconds':time.monotonic()-start}

def main():
    p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('output');p.add_argument('--seconds',type=float,default=3);p.add_argument('--mode',choices=['greedy','portfolio'],default='portfolio');p.add_argument('--seed',type=int,default=555)
    a=p.parse_args();inst=json.loads(Path(a.input).read_text());s,meta=solve(inst,a.seconds,a.mode,a.seed)
    v=validate(inst,s)
    if not v['valid']:raise RuntimeError(v)
    Path(a.output).write_text(json.dumps(s,allow_nan=False));print(json.dumps({**meta,**v}))
if __name__=='__main__':main()
