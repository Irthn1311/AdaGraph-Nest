"""Fresh deterministic training subset; paired nominal search budgets."""
import argparse,csv,json,subprocess,sys,time,tempfile
from pathlib import Path
from adagraph_nest.core import parse,validate
def main():
    p=argparse.ArgumentParser()
    p.add_argument("dataset",type=Path)
    p.add_argument("--seconds",type=int,default=15)
    p.add_argument("--limit",type=int,default=20)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.seconds<3 or a.limit<1: p.error("invalid budget or limit")
    old={0,1,2,17,83,154,250,399,512,645,800,999}
    paths=[f for f in sorted(a.dataset.glob("set_*.json")) if int(f.stem.split("_")[-1]) not in old]
    if len(paths)<a.limit: raise ValueError("insufficient dataset")
    paths=[paths[i*len(paths)//a.limit] for i in range(a.limit)]
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.with_suffix(".manifest.json").write_text(json.dumps([f.name for f in paths]))
    with a.output.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["instance","arm","budget","elapsed","sets","waste_mm2","status","error"])
        w.writeheader()
        for path in paths:
            d=json.loads(path.read_text()); L,W,pieces=parse(d)
            area=sum(p.quantity*p.shape.area for p in pieces)
            for arm in ("portfolio","sparrow"):
                start=time.monotonic()
                row=dict(instance=path.stem,arm=arm,budget=a.seconds,status="error")
                with tempfile.TemporaryDirectory() as tmp:
                    out=Path(tmp)/"out.json"
                    try:
                        proc=subprocess.run([sys.executable,"-m","adagraph_nest.bench_worker",str(path),str(out),arm,str(a.seconds)],timeout=a.seconds+5,capture_output=True,text=True)
                        if proc.returncode: raise RuntimeError(proc.stderr[-1000:])
                        n=validate(L,W,pieces,json.loads(out.read_text()))
                        row.update(sets=n,waste_mm2=L*W-n*area,status="ok")
                    except subprocess.TimeoutExpired: row["status"]="timeout"
                    except (ValueError,RuntimeError,OSError,KeyError) as e: row["error"]=str(e)
                row["elapsed"]=round(time.monotonic()-start,6)
                w.writerow(row);f.flush()
                print(row,flush=True)
if __name__=="__main__": main()
