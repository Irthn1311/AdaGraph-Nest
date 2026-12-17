"""Independent double-precision validator; NOT the contest's official checker.
GEOS C API via ctypes, no Python package dependencies. Polygon distances from
GEOS; circles are points with analytic radius subtraction.
"""
import ctypes as C
import ctypes.util
import math
from collections import Counter, defaultdict

GAP = 1.0
EPS = 1e-6

def area(p):
    if 'radius' in p: return math.pi*p['radius']**2
    v=p['vertices']
    return abs(math.fsum(a[0]*b[1]-b[0]*a[1] for a,b in zip(v,v[1:]+v[:1])))/2

def bounds(p):
    if 'radius' in p:
        x,y=p['center'];r=p['radius']
        return x-r,y-r,x+r,y+r
    x,y=zip(*p['vertices'])
    return min(x),min(y),max(x),max(y)

def bbox_distance(a,b):
    return math.hypot(max(0,a[0]-b[2],b[0]-a[2]),max(0,a[1]-b[3],b[1]-a[3]))

def rigid_fit(p,q):
    """Best rotation (no reflection) plus translation, then max residual."""
    if len(p)!=len(q) or len(p)<3: raise ValueError('vertex count')
    n=len(p)
    px,py=[math.fsum(z)/n for z in zip(*p)]
    qx,qy=[math.fsum(z)/n for z in zip(*q)]
    a=[(x-px,y-py) for x,y in p]
    b=[(x-qx,y-qy) for x,y in q]
    dot=math.fsum(x*u+y*v for (x,y),(u,v) in zip(a,b))
    cross=math.fsum(x*v-y*u for (x,y),(u,v) in zip(a,b))
    theta=math.atan2(cross,dot)
    c,s=math.cos(theta),math.sin(theta)
    fit=[(qx+c*x-s*y,qy+s*x+c*y) for x,y in a]
    return fit,max(math.hypot(x-u,y-v) for (x,y),(u,v) in zip(fit,q))

class GEOS:
    def __init__(self):
        lib=ctypes.util.find_library('geos_c')
        if not lib: raise RuntimeError('GEOS C runtime required (libgeos_c)')
        self.lib=C.CDLL(lib)
        def sig(n,ret,args):
            f=getattr(self.lib,n); f.restype=ret;f.argtypes=args;return f
        self.init=sig('GEOS_init_r',C.c_void_p,[])
        self.finish=sig('GEOS_finish_r',None,[C.c_void_p])
        self.reader_create=sig('GEOSWKTReader_create_r',C.c_void_p,[C.c_void_p])
        self.reader_destroy=sig('GEOSWKTReader_destroy_r',None,[C.c_void_p,C.c_void_p])
        self.read=sig('GEOSWKTReader_read_r',C.c_void_p,[C.c_void_p,C.c_void_p,C.c_char_p])
        self.destroy=sig('GEOSGeom_destroy_r',None,[C.c_void_p,C.c_void_p])
        self.dist=sig('GEOSDistance_r',C.c_int,[C.c_void_p,C.c_void_p,C.c_void_p,C.POINTER(C.c_double)])
        self.ctx=self.init();self.reader=self.reader_create(self.ctx);self.handles=[]
    def geom(self,p):
        if 'radius' in p:
            x,y=p['center'];wkt=f'POINT ({x:.17g} {y:.17g})'
        else:
            v=p['vertices'];wkt='POLYGON (('+','.join(f'{x:.17g} {y:.17g}' for x,y in [*v,v[0]])+'))'
        h=self.read(self.ctx,self.reader,wkt.encode())
        if not h: raise ValueError('invalid WKT')
        self.handles.append(h);return h
    def distance(self,a,b):
        d=C.c_double()
        if not self.dist(self.ctx,a,b,C.byref(d)): raise RuntimeError('GEOSDistance failed')
        return d.value
    def close(self):
        for h in self.handles: self.destroy(self.ctx,h)
        self.reader_destroy(self.ctx,self.reader);self.finish(self.ctx)

def validate(instance, solution):
    errors=[]; placed=[]; counts=defaultdict(Counter)
    types={p['id']:p for p in instance['pieces']}
    expected=Counter({p['id']:p['quantity'] for p in types.values()})
    L,W=instance['L'],instance['W']
    for idx,q in enumerate(solution['placements']):
        try:
            if type(q['set_id']) is not int: raise ValueError('set_id must be int')
            t=types[q['piece_id']]
            if 'radius' in t:
                v=q['center']
                if len(v)!=2 or not all(math.isfinite(z) for z in v):raise ValueError('bad center')
                p={'radius':t['radius'],'center':v}
            else:
                v=q['vertices']
                if not all(len(z)==2 and all(math.isfinite(x) for x in z) for z in v):raise ValueError('bad vertices')
                fit,err=rigid_fit(t['vertices'],v)
                if err>EPS:raise ValueError(f'rigid residual {err}')
                p={'vertices':fit}
            box=bounds(p)
            if box[0]<-EPS or box[1]<-EPS or box[2]>L+EPS or box[3]>W+EPS:raise ValueError('outside fabric')
            placed.append((p,box,idx));counts[q['set_id']][t['id']]+=1
        except (ValueError,KeyError,TypeError,OverflowError) as e: errors.append(f'placement {idx}: {e}')
    for k,v in counts.items():
        if v!=expected:errors.append(f'incomplete or excessive set {k}')
    g=GEOS()
    try:
        entries=sorted([(b,p,g.geom(p),i) for p,b,i in placed],key=lambda a:a[0][0])
        checks=0
        for i,(a,p,h,j) in enumerate(entries):
            for z in range(i+1,len(entries)):
                b,q,k,m=entries[z]
                if b[0]>=a[2]+GAP+EPS:break
                if bbox_distance(a,b)>=GAP+EPS:continue
                checks+=1
                dist=g.distance(h,k)-p.get('radius',0)-q.get('radius',0)
                if dist<GAP-EPS:errors.append(f'clearance {j},{m}: {dist:.9g}')
    finally:g.close()
    n=len(counts) if not errors else 0
    A=math.fsum(area(t)*t['quantity'] for t in types.values())
    return {'valid':not errors,'sets':n,'WA':L*W-n*A,'utilization':n*A/(L*W),'errors':errors[:20],'error_count':len(errors),'narrow_checks':checks}
