import csv,json,statistics
from pathlib import Path
from geometry import area,validate
def main():
    p0={p['instance']:p for p in csv.DictReader(open('p0_metrics.csv')) if p['mode']=='portfolio'}
    rows=[]
    for f in sorted(Path('strong_results').glob('*/meta.json')):
        name=f.parent.name
        b=json.loads(f.read_text());a=json.loads((Path('aug_results')/name/'meta.json').read_text());c=json.loads((Path('control_results')/name/'meta.json').read_text())
        d=json.loads((Path('data')/(name+'.json')).read_text())
        A=sum(area(t)*t['quantity'] for t in d['pieces'])
        fulls=[x['target'] for x in json.loads((f.parent/'attempts.json').read_text()) if x.get('full_valid')]
        r={'instance':name,'p0_sets':int(p0[name]['sets']),'B1_sets':b['sets'],'sparrow_only_best':max(fulls,default=0),'harvest_sets':a['harvest_sets'],'graph_sets':a['graph_sets'],'extra_sparrow_sets':c['extra_sparrow'],'p0_WA':float(p0[name]['WA']),'B1_WA':b['WA'],'graph_WA':a['WA'],'extra_sparrow_WA':d['L']*d['W']-c['extra_sparrow']*A,'p0_seconds':float(p0[name]['elapsed_s']),'B1_incremental_seconds':b['elapsed_s'],'graph_incremental_seconds':a['extra_elapsed_s'],'harvest_seconds':a['harvest_elapsed_s'],'extra_sparrow_seconds':c['extra_elapsed_s'],'missing_count':a['best_missing_count'],'extra_sparrow_timeout_or_error':bool(c.get('extra_error'))}
        # Full independent recheck of both primary outputs
        for stem,path,n in [('B1',f.parent/'incumbent.json',r['B1_sets']),('graph',Path('aug_results')/name/'graph.json',r['graph_sets'])]:
            v=validate(d,json.loads(path.read_text()));assert v['valid'] and v['sets']==n,(stem,name,v)
        if c['extra_sparrow']>b['sets']:
            v=validate(d,json.loads((Path('control_results')/name/'extra_solution.json').read_text()))
            assert v['valid'] and v['sets']==c['extra_sparrow']
        rows.append(r)
    with open('p1_metrics.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    totals={k:sum(x[k] for x in rows) for k in ['p0_sets','B1_sets','harvest_sets','graph_sets','extra_sparrow_sets','p0_WA','B1_WA','graph_WA','extra_sparrow_WA','extra_sparrow_timeout_or_error']}
    for k in ['p0_seconds','B1_incremental_seconds','graph_incremental_seconds','harvest_seconds','extra_sparrow_seconds']:
        totals[k+'_median']=statistics.median(r[k] for r in rows)
    totals['graph_wins_vs_B1']=sum(r['graph_sets']>r['B1_sets'] for r in rows)
    totals['graph_vs_extra_sparrow']={z:sum((r['graph_sets']-r['extra_sparrow_sets'])*sign>0 if sign else r['graph_sets']==r['extra_sparrow_sets'] for r in rows) for z,sign in [('win',1),('tie',0),('loss',-1)]}
    totals['n']=len(rows)
    Path('p1_summary.json').write_text(json.dumps(totals,indent=2))
    print(json.dumps(totals,indent=2))
if __name__=='__main__':main()
