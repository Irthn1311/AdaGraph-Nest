import json,sys
from pathlib import Path
from .core import solve
from .router import route
def main():
    source,out,arm,budget=sys.argv[1:]
    data=json.loads(Path(source).read_text())
    seconds=float(budget)
    if arm=="portfolio": layout=route(data,seconds)["placements"]
    elif arm=="area": layout=solve(data,seconds,(0,90,180,270),"area")
    elif arm=="extent": layout=solve(data,seconds,tuple(range(0,360,45)),"extent")
    elif arm=="sparrow":
        from .sparrow import search
        layout=search(data,seconds)
    else: raise ValueError("unknown arm")
    Path(out).write_text(json.dumps(layout))
if __name__=="__main__": main()
