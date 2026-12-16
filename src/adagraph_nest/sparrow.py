"""Adapted Sparrow fixed-target search for polygon inputs.
Uses the P1 clearance/coordinate convention. Failed targets are not infeasibility proofs.
"""
import math,time
from .core import parse,validate

def fixed(data,k,seconds,seed):
    import spyrrow
    L,W,pieces=parse(data)
    sep=1.04
    wall=.02
    shift=wall-sep/2
    items=[spyrrow.Item(p.id,list(p.shape.exterior.coords)[:-1],k*p.quantity,None) for p in pieces]
    inst=spyrrow.StripPackingInstance("target",W+sep-2*wall,items)
    cfg=spyrrow.StripPackingConfig(total_computation_time=seconds,num_workers=1,seed=seed,min_items_separation=sep,early_termination=False)
    sol=inst.solve(cfg)
    layout=[]
    for p in sol.placed_items:
        if p.reflected: raise ValueError("reflection")
        x,y=p.translation
        layout.append(dict(id=p.id,x=x+shift,y=y+shift,angle=p.rotation))
    return layout

def search(data,seconds,seed=555):
    L,W,pieces=parse(data)
    ub=math.floor(L*W/sum(p.quantity*p.shape.area for p in pieces))
    deadline=time.monotonic()+seconds
    best=[]; n=0; k=max(1,int(.8*ub)); j=0
    while n<ub and k<=ub:
        remaining=deadline-time.monotonic()
        if remaining<2: break
        candidate=fixed(data,k,min(3,int(remaining-1)),seed+j)
        j+=1
        try:
            count=validate(L,W,pieces,candidate)
        except ValueError:
            count=-1
        if count==k and count>n:
            best,n=candidate,count
            k=n+1
        else:
            k=max(n+1,(k+n)//2)
    return best
