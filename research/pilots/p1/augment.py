"""P1: Complete-set window extraction and bounded deficit/pose/blocker graph.
Sparrow raw layouts are proposals only. Independent validator gates all outputs.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import argparse,json,math,time,random
from pathlib import Path
import numpy as np
import shapely as sh
from shapely import STRtree
from geometry import area,bounds,validate
from strong import reassign,save_json

CLEAR=1.003
WALL=.002

def bbox(p,types):
    return bounds({**p,**({'radius':types[p['piece_id']]['radius']} if 'radius' in types[p['piece_id']] else {})})

def shifted(p,dx):
    q={k:v for k,v in p.items() if k!='set_id'}
    if 'center' in q:q['center']=[q['center'][0]+dx,q['center'][1]]
    else:q['vertices']=[[x+dx,y] for x,y in q['vertices']]
    return q

def window_candidates(d,raw,incumbent,limit=4):
    """Sweep feasible x-origin intervals; each piece contributes iff fully inside."""
    types={p['id']:p for p in d['pieces']};qty={i:t['quantity'] for i,t in types.items()}
    a={i:area(t) for i,t in types.items()};L,W=d['L'],d['W']
    pp=raw['placements'];ev=defaultdict(lambda:[[],[]])
    for j,p in enumerate(pp):
        l,b,r,t=bbox(p,types)
        if b<-1e-6 or t>W+1e-6 or r-l>L-2*WALL:continue
        ev[r-L+WALL][0].append(j);ev[l-WALL][1].append(j)
    active=set();c=Counter();ranked=[]
    for x,(starts,ends) in sorted(ev.items()):
        for j in starts:active.add(j);c[pp[j]['piece_id']]+=1
        n=min(c[i]//q for i,q in qty.items())
        if n>=incumbent-1:
            target=max(incumbent+1,n+1)
            deficit={i:max(0,target*q-c[i]) for i,q in qty.items()}
            score=(-n,sum(a[i]*v for i,v in deficit.items()),sum(deficit.values()),-len(active))
            ranked.append((score,x,tuple(active),deficit))
        for j in ends:active.remove(j);c[pp[j]['piece_id']]-=1
    ranked.sort(key=lambda v:v[0]);out=[];seen=set()
    for score,x,ix,deficit in ranked:
        key=frozenset(ix)
        if key in seen:continue
        if out and any(abs(x-w['origin'])<15 for w in out):continue
        seen.add(key)
        out.append({'origin':x,'sets':-score[0],'missing_area':score[1],'missing_count':score[2],'deficit':deficit,'parts':[shifted(pp[j],-x) for j in sorted(ix)]})
        if len(out)>=limit:break
    return out

@dataclass
class Pose:
    piece:dict
    geom:object
    blockers:tuple
    score:float

class PoseSearch:
    def __init__(self,d,deadline,seed):
        self.d=d;self.deadline=deadline;self.types={t['id']:t for t in d['pieces']}
        self.rng=np.random.default_rng(seed);self.cache={}
        self.stats=Counter()
    def expired(self):return time.monotonic()>=self.deadline
    def orientations(self,i):
        if i in self.cache:return self.cache[i]
        v=np.asarray(self.types[i]['vertices'],float)
        dv=np.roll(v,-1,axis=0)-v
        edges=np.argsort(-np.linalg.norm(dv,axis=1))[:2]
        aa=[0,90,180,270]
        for j in edges:
            a=-math.degrees(math.atan2(dv[j,1],dv[j,0]))
            aa.extend([a,a+90,a+180,a+270])
        out=[];seen=set()
        for a in aa:
            a=a%360;key=round(a,3)
            if key in seen:continue
            seen.add(key);r=math.radians(a);c,s=math.cos(r),math.sin(r)
            z=v@np.array([[c,s],[-s,c]])
            z-=z.min(axis=0);out.append(z)
        self.cache[i]=out;return out
    def candidates(self,i,parts,max_blockers=0,top=6):
        if self.expired():return []
        self.stats['candidate_calls']+=1
        gs=sh.polygons([p['vertices'] for p in parts]) if parts and len({len(p['vertices']) for p in parts})==1 else np.array([sh.Polygon(p['vertices']) for p in parts],dtype=object)
        bb=sh.bounds(gs) if len(gs) else np.empty((0,4))
        tree=STRtree(gs);L,W=self.d['L'],self.d['W']
        pool=[];oris=self.orientations(i);angle_order=self.rng.permutation(len(oris))
        for j in angle_order:
            if self.expired():break
            v=oris[j];w,h=v.max(axis=0)
            if w>L-2*WALL or h>W-2*WALL:continue
            X=L-w-WALL;Y=W-h-WALL
            # contact and near-contact anchors, plus random and coarse lattice
            if len(bb):
                x0,y0,x1,y1=bb.T
                anchors=np.concatenate([np.column_stack((x1+CLEAR+.003,y)) for y in (y0,y1-h,(y0+y1-h)/2)]+[np.column_stack((x0-w-CLEAR-.003,y)) for y in (y0,y1-h)]+[np.column_stack((x,y1+CLEAR+.003)) for x in (x0,x1-w,(x0+x1-w)/2)]+[np.column_stack((x,y0-h-CLEAR-.003)) for x in (x0,x1-w)],axis=0)
                # Sample subset to keep individual tree query bounded
                if len(anchors)>440:anchors=anchors[self.rng.choice(len(anchors),440,replace=False)]
            else:anchors=np.empty((0,2))
            grid=np.array(np.meshgrid(np.linspace(WALL,X,20),np.linspace(WALL,Y,8))).reshape(2,-1).T
            rand=self.rng.uniform([WALL,WALL],[X,Y],size=(180,2))
            xy=np.concatenate((anchors,grid,rand))
            xy=xy[(xy[:,0]>=WALL)&(xy[:,0]<=X)&(xy[:,1]>=WALL)&(xy[:,1]<=Y)]
            if not len(xy):continue
            verts=v[None,:,:]+xy[:,None,:];cand=sh.polygons(verts)
            pairs=tree.query(cand,predicate='dwithin',distance=CLEAR)
            blockers=defaultdict(list)
            for a,b in zip(*pairs):blockers[int(a)].append(int(b))
            self.stats['poses_evaluated']+=len(cand)
            rank=[]
            for m in range(len(cand)):
                b=blockers.get(m,())
                if len(b)>max_blockers:continue
                # approximate neighborhood cost; favor small union and compactness
                score=len(b)*1e7+sum(gs[k].area for k in b)+.0002*xy[m,0]+.0003*xy[m,1]
                rank.append((score,m,tuple(sorted(b))))
            for score,m,b in sorted(rank)[:top]:
                pool.append(Pose({'piece_id':i,'vertices':verts[m].tolist()},cand[m],b,score))
            # A direct feasible placement is sufficient for insertion. More variety for graph.
            if max_blockers==0 and pool:break
        pool.sort(key=lambda p:p.score)
        return pool[:top]
    def fill(self,parts,target,max_blockers=2,joint=True):
        qty={i:target*t['quantity'] for i,t in self.types.items()}
        cnt=Counter();cur=[]
        for p in parts:
            i=p['piece_id']
            if cnt[i]<qty[i]:cur.append(p);cnt[i]+=1
        missing=[i for i,q in qty.items() for _ in range(q-cnt[i])]
        missing.sort(key=lambda i:-area(self.types[i]))
        self.stats['initial_deficit']=len(missing)
        while missing and not self.expired():
            i=missing[0];ps=self.candidates(i,cur)
            if ps:
                cur.append(ps[0].piece);missing.pop(0);self.stats['direct_inserts']+=1;continue
            if not max_blockers:break
            # Graph: candidate poses -> blockers, plus conflict edges between poses
            a=self.candidates(i,cur,max_blockers,top=10)
            groups=[([p],set(p.blockers)) for p in a]
            if joint and len(missing)>1 and not self.expired():
                b=self.candidates(missing[1],cur,max_blockers,top=10)
                for p in a:
                    for q in b:
                        union=set(p.blockers)|set(q.blockers)
                        if len(union)>max_blockers:continue
                        self.stats['pair_edges_tested']+=1
                        if sh.distance(p.geom,q.geom)>CLEAR:
                            groups.append(([p,q],union));self.stats['compatible_pairs']+=1
            groups.sort(key=lambda g:(len(g[1])/len(g[0]),-len(g[0]),sum(p.score for p in g[0])))
            accepted=False
            for poses,blockers in groups[:8]:
                if self.expired():break
                self.stats['repair_trials']+=1
                trial=[p for k,p in enumerate(cur) if k not in blockers]+[p.piece for p in poses]
                displaced=sorted([cur[k]['piece_id'] for k in blockers],key=lambda i:-area(self.types[i]))
                for k in displaced:
                    picks=self.candidates(k,trial)
                    if not picks:break
                    trial.append(picks[0].piece)
                else:
                    cur=trial;missing=missing[len(poses):];accepted=True
                    self.stats['repair_accepts']+=1
                    self.stats['joint_repairs']+=int(len(poses)>1)
                    break
            if not accepted:break
        self.stats['remaining_deficit']=len(missing)
        return cur if not missing else None

def pilot(inp,basedir,out,seconds=4):
    d=json.loads(inp.read_text());out.mkdir(parents=True,exist_ok=True)
    start=time.monotonic();base=json.loads((basedir/'incumbent.json').read_text());bv=validate(d,base)
    assert bv['valid']
    best=base;bestv=bv;windows=[];records=[]
    for f in sorted(basedir.glob('raw_*.json')):
        raw=json.loads(f.read_text())
        for w in window_candidates(d,raw,bv['sets']):
            cand=reassign(d,w['parts']);v=validate(d,cand)
            if not v['valid']:continue
            w['raw']=f.name;windows.append(w)
            if v['sets']>bestv['sets']:best,bestv=cand,v
    harvest=bestv['sets'];harvest_time=time.monotonic()-start
    save_json(out/'harvest.json',best)
    target=harvest+1
    # Recompute missing metric for current target; choose minimal deficit area.
    qty={t['id']:t['quantity'] for t in d['pieces']};aa={t['id']:area(t) for t in d['pieces']}
    def rank(w):
        cnt=Counter(p['piece_id'] for p in w['parts'])
        df={i:max(0,target*q-cnt[i]) for i,q in qty.items()}
        return (sum(df[i]*aa[i] for i in df),sum(df.values()))
    windows.sort(key=rank)
    deadline=time.monotonic()+seconds
    if not any('radius' in t for t in d['pieces']):
        for j,w in enumerate(windows[:3]):
            if time.monotonic()>=deadline:break
            local_deadline=min(deadline,time.monotonic()+seconds/2)
            gs=PoseSearch(d,local_deadline,555+j);t0=time.monotonic()
            result=gs.fill(w['parts'],target)
            record={'raw':w['raw'],'window_sets':w['sets'],'origin':w['origin'],'missing_area':rank(w)[0],'missing_count':rank(w)[1],**gs.stats,'elapsed_s':time.monotonic()-t0,'valid_improvement':False}
            if result is not None:
                cand=reassign(d,result);v=validate(d,cand)
                if v['valid'] and v['sets']>bestv['sets']:
                    best,bestv=cand,v;record['valid_improvement']=True
                    save_json(out/'graph.json',best);records.append(record);break
                record['errors']=v['errors']
            records.append(record)
    save_json(out/'graph.json',best)
    m={'instance':inp.stem,'base_sets':bv['sets'],'harvest_sets':harvest,'graph_sets':bestv['sets'],'WA':bestv['WA'],'valid':bestv['valid'],'harvest_elapsed_s':harvest_time,'extra_elapsed_s':time.monotonic()-start,'graph_budget_s':seconds,'windows':len(windows),'best_missing_count':rank(windows[0])[1] if windows else None,'attempts':records}
    save_json(out/'meta.json',m);return m

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=4);p.add_argument('--data',default='data');p.add_argument('--base',default='strong_results');p.add_argument('--out',default='aug_results');a=p.parse_args()
    for f in sorted(Path(a.data).glob('*.json')):
        b=Path(a.base)/f.stem
        if not (b/'meta.json').exists():continue
        m=pilot(f,b,Path(a.out)/f.stem,a.seconds)
        print(json.dumps(m),flush=True)
