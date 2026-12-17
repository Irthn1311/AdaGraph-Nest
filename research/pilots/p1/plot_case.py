from pathlib import Path
import json
from collections import Counter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from augment import window_candidates

def draw():
    name='set_000017';d=json.loads((Path('data')/(name+'.json')).read_text())
    root=Path('strong_results')/name;ar=Path('aug_results')/name
    m=json.loads((ar/'meta.json').read_text());win=next(a for a in m['attempts'] if a['valid_improvement'])
    raw=json.loads((root/win['raw']).read_text());w=min(window_candidates(d,raw,m['base_sets']),key=lambda a:abs(a['origin']-win['origin']))
    orig=json.loads((root/'incumbent.json').read_text())['placements']
    new=json.loads((ar/'graph.json').read_text())['placements']
    color={p['id']:plt.get_cmap('tab20')(j%20) for j,p in enumerate(d['pieces'])}
    fig,axs=plt.subplots(3,1,figsize=(14,8.7),layout='constrained')
    titles=['B1 | Sparrow + P0 fallback: 12 complete sets','Window extraction | 5 pieces missing for 13 sets','Joint graph repair | 13 complete sets, locally validated']
    for ax,parts,title in zip(axs,[orig,w['parts'],new],titles):
        shapes=[p['vertices'] for p in parts];cols=[color[p['piece_id']] for p in parts]
        ax.add_collection(PolyCollection(shapes,facecolors=cols,edgecolors='#182330',linewidths=.3,alpha=.86))
        ax.set_xlim(0,6000);ax.set_ylim(0,1500);ax.set_aspect('equal');ax.set_yticks([0,750,1500]);ax.set_xticks(range(0,6001,1000));ax.set_title(title,loc='left',fontsize=13,fontweight='bold')
        ax.set_facecolor('#f5f6f4');ax.set_ylabel('mm')
    axs[-1].set_xlabel('Fabric length (mm)')
    fig.suptitle('AdaGraph-Nest P1 | set_000017',fontsize=19,fontweight='bold')
    fig.savefig('P1_graph_repair_case.png',dpi=165,bbox_inches='tight')
if __name__=='__main__':draw()
