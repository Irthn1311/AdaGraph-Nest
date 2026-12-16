"""Time-sliced portfolio reference, not a trained policy."""
from time import monotonic
from .core import parse, solve, validate

def route(data, seconds=10):
    L,W,pieces=parse(data)
    deadline=monotonic()+max(0,seconds)
    arms=[("area",(0,90,180,270)),("extent",tuple(range(0,360,45)))]
    best=[]; best_n=0; trace=[]
    for i,(order,angles) in enumerate(arms):
        budget=max(0,deadline-monotonic())/(len(arms)-i)
        candidate=solve(data,budget,angles,order)
        n=validate(L,W,pieces,candidate)
        trace.append({"order":order,"angles":len(angles),"sets":n})
        if n>best_n: best,best_n=candidate,n
    return {"sets":best_n,"placements":best,"trace":trace}
