"""Equal-budget reference screening; internal format only."""
import argparse,csv,json,time,subprocess,sys,tempfile,math
from pathlib import Path
from adagraph_nest.core import parse,validate
def main():
    p=argparse.ArgumentParser()
    p.add_argument("dataset",type=Path)
    p.add_argument("--seconds",type=float,default=5)
    p.add_argument("--limit",type=int,default=20)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not math.isfinite(a.seconds) or a.seconds<=0 or a.limit<=0: p.error("positive budget and limit required")
    paths=sorted(a.dataset.glob("set_*.json"))
    if not paths: p.error("no dataset files")
    paths=paths[::max(1,len(paths)//a.limit)][:a.limit]
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["instance","arm","budget","elapsed","sets","waste_mm2","status"])
        w.writeheader()
        for path in paths:
            data=json.loads(path.read_text()); L,W,pieces=parse(data)
            area=sum(p.shape.area*p.quantity for p in pieces)
            for arm in ("area","extent","portfolio"):
                start=time.monotonic()
                row=dict(instance=path.stem,arm=arm,budget=a.seconds,sets="",waste_mm2="",status="error")
                with tempfile.TemporaryDirectory() as d:
                    out=Path(d)/"layout.json"
                    try:
                        subprocess.run([sys.executable,"-m","adagraph_nest.bench_worker",str(path),str(out),arm,str(a.seconds)],check=True,timeout=a.seconds+5)
                        n=validate(L,W,pieces,json.loads(out.read_text()))
                        row.update(sets=n,waste_mm2=L*W-n*area,status="ok")
                    except subprocess.TimeoutExpired: row["status"]="timeout"
                    except (ValueError,KeyError,OSError,subprocess.CalledProcessError): pass
                row["elapsed"]=round(time.monotonic()-start,6)
                w.writerow(row); f.flush()
if __name__=="__main__": main()
