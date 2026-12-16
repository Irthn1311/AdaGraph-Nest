"""Polygon-only reference baseline; internal layout format, not contest export."""
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from shapely.geometry import Polygon, box
from shapely.affinity import rotate, translate

@dataclass(frozen=True)
class Piece:
    id: str
    quantity: int
    shape: Polygon

def parse(data):
    L, W = float(data["L"]), float(data["W"])
    if not all(isfinite(v) and v > 0 for v in (L,W)):
        raise ValueError("Invalid sheet")
    pieces = []
    for p in data["pieces"]:
        q = p["quantity"]
        g = Polygon(p["vertices"])
        if type(q) is not int or q < 1 or not g.is_valid or g.area <= 0:
            raise ValueError("Invalid piece")
        pieces.append(Piece(p["id"], q, g))
    if not pieces or len({p.id for p in pieces}) != len(pieces):
        raise ValueError("Missing or duplicate piece types")
    return L,W,pieces

def pose(piece, x, y, angle):
    return translate(rotate(piece.shape, angle, origin=(0,0)), x, y)

def validate(L,W,pieces,layout,gap=1.0):
    by_id = {p.id:p for p in pieces}
    counts = dict.fromkeys(by_id,0)
    shapes = []
    sheet = box(0,0,L,W)
    for item in layout:
        p = by_id[item["id"]]
        if not all(isfinite(item[k]) for k in ("x","y","angle")):
            raise ValueError("Nonfinite pose")
        g = pose(p,item["x"],item["y"],item["angle"])
        if not sheet.covers(g) or any(g.distance(h)<gap for h in shapes):
            raise ValueError("Invalid placement")
        shapes.append(g)
        counts[p.id]+=1
    n = min(counts[p.id]//p.quantity for p in pieces)
    if any(counts[p.id]!=n*p.quantity for p in pieces):
        raise ValueError("Incomplete sets")
    return n

def solve(data, seconds=10, angles=(0,90,180,270), order="area"):
    L,W,pieces = parse(data)
    deadline = monotonic()+max(0,seconds)
    seq = [p for p in pieces for _ in range(p.quantity)]
    seq.sort(key=lambda p: p.shape.area if order=="area" else max(p.shape.bounds[2]-p.shape.bounds[0],p.shape.bounds[3]-p.shape.bounds[1]),reverse=True)
    gap=1.00001
    layout=[]
    shapes=[]
    sheet=box(0,0,L,W)
    while monotonic()<deadline:
        start=len(layout)
        for p in seq:
            best=None
            xs={0.0}; ys={0.0}
            for h in shapes:
                xs.add(h.bounds[2]+gap); ys.add(h.bounds[3]+gap)
            for a in angles:
                r=rotate(p.shape,a,origin=(0,0))
                l,b,rr,t=r.bounds
                for x in sorted(xs):
                    if monotonic()>=deadline: break
                    if x+rr-l>L: continue
                    for y in sorted(ys):
                        if monotonic()>=deadline: break
                        if y+t-b>W: continue
                        score=(x+rr-l,y+t-b,x,y)
                        if best is not None and score>=best[0]: continue
                        g=translate(r,x-l,y-b)
                        if sheet.covers(g) and all(g.distance(h)>=gap for h in shapes):
                            best=(score,g,{"id":p.id,"x":x-l,"y":y-b,"angle":a})
            if best is None or monotonic()>=deadline:
                return layout[:start]
            shapes.append(best[1]); layout.append(best[2])
    return layout
