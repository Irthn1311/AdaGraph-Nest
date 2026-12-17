"""Provisional adapter for upstream Sparrow main / jagua-rs 2.0 schema.
Only schema/transform unit-tested here. No actual Sparrow binary executed.
"""
import argparse,json,math
from collections import Counter
from pathlib import Path
from geometry import validate
SEP=1.02
WALL=.01
SHIFT=WALL-SEP/2
def to_sparrow(instance,k):
    if k<1:raise ValueError('positive target required')
    items=[]
    for i,p in enumerate(instance['pieces']):
        if 'radius' in p:
            # circumscribed polygon, not inscribed; final circle checked analytically
            N=96; rr=(p['radius']+.01)/math.cos(math.pi/N)
            vertices=[[rr*math.cos(2*math.pi*j/N),rr*math.sin(2*math.pi*j/N)] for j in range(N)]
        else:vertices=p['vertices']
        items.append({'id':i,'demand':k*p['quantity'],'orientation':{'rotation':{'mode':'continuous'}},'shape':{'type':'simple_polygon','data':vertices}})
    return {'name':'target_'+str(k),'strip_height':instance['W']+SEP-2*WALL,'min_item_separation':SEP,'items':items}
def from_sparrow(instance,output,k):
    sol=output['solution']
    if sol['strip_width']>instance['L']+SEP-2*WALL:raise ValueError('strip too long')
    counts=Counter();result=[]
    for x in sol['layout']['placed_items']:
        i=x['item_id'];t=instance['pieces'][i];tr=x['transformation']
        if tr.get('reflected'):raise ValueError('reflection disallowed')
        a=math.radians(tr['rotation']);c,s=math.cos(a),math.sin(a)
        dx,dy=tr['translation'];dx+=SHIFT;dy+=SHIFT
        q={'set_id':1+counts[i]//t['quantity'],'piece_id':t['id']}
        counts[i]+=1
        if 'radius' in t:q['center']=[dx,dy]
        else:q['vertices']=[[c*x-s*y+dx,s*x+c*y+dy] for x,y in t['vertices']]
        result.append(q)
    if any(counts[i]!=k*t['quantity'] for i,t in enumerate(instance['pieces'])):raise ValueError('wrong quantities')
    out={'placements':result};check=validate(instance,out)
    if not check['valid']:raise ValueError(check)
    return out

def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['encode','decode']);a.add_argument('instance');a.add_argument('target',type=int);a.add_argument('output');a.add_argument('--sparrow-result')
    p=a.parse_args();d=json.loads(Path(p.instance).read_text())
    if p.mode=='encode':r=to_sparrow(d,p.target)
    else:r=from_sparrow(d,json.loads(Path(p.sparrow_result).read_text()),p.target)
    Path(p.output).write_text(json.dumps(r,indent=2))
if __name__=='__main__':main()
