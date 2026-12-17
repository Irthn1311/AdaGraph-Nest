"""Restricted translational Shadoks probe with R.07 complete-kit rechecking."""

import argparse
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from shapely.geometry import Point, Polygon

from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import IsolatedVerifier
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, empty_output, parse, serialize
from .runner import run_invocation

SCALE = 100
CHILD = (
    "import pathlib, random, runpy, sys; path=sys.argv.pop(1); "
    "random.seed(int(sys.argv.pop(1))); sys.path.insert(0,str(pathlib.Path(path).parent)); "
    "runpy.run_path(path,run_name='__main__')"
)


def event(kind, **fields):
    print(json.dumps({"event": kind, "at": monotonic(), **fields}, separators=(",", ":")), file=sys.stderr, flush=True)


def native_input(problem, target):
    items=[]
    for piece in problem.pieces:
        if piece.vertices:
            ax,ay=piece.vertices[0]
            footprint=Polygon([(float(x-ax),float(y-ay)) for x,y in piece.vertices])
        else:
            footprint=Point(0,0).buffer(piece.radius+0.08,quad_segs=32)
        points=footprint.buffer(0.55,quad_segs=12).exterior.coords
        integer=list(dict.fromkeys((round(x*SCALE),round(y*SCALE)) for x,y in points))
        items.append({"quantity":target*piece.quantity,"value":max(1,round(1000/piece.quantity)),
                      "x":[x for x,_ in integer],"y":[y for _,y in integer]})
    pad=round(0.55*SCALE)
    return {"type":"cgshop2024_instance","name":"agn-translational",
            "container":{"x":[-pad,problem.L*SCALE+pad,problem.L*SCALE+pad,-pad],
                         "y":[-pad,-pad,problem.W*SCALE+pad,problem.W*SCALE+pad]},
            "items":items}


def project(problem, raw):
    answer=json.loads(raw)
    shipments=defaultdict(list)
    for slot,(index,x,y) in enumerate(zip(answer["item_indices"],answer["x_translations"],
                                         answer["y_translations"],strict=True)):
        if not all(type(v) is int for v in (index,x,y)) or not 0<=index<len(problem.pieces):
            raise ContractError("invalid Shadoks translation")
        shipments[index].append(Pose(f"shadoks-{slot}",index,x/SCALE,y/SCALE,0.0,"Shadoks-python"))
    k=min(len(shipments[i])//p.quantity for i,p in enumerate(problem.pieces))
    return k,tuple(pose for i,piece in enumerate(problem.pieces) for pose in shipments[i][:k*piece.quantity])


def main():
    started=monotonic()
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input",type=Path)
    cli.add_argument("--seconds",required=True,type=float)
    cli.add_argument("--seed",required=True,type=int)
    cli.add_argument("--work-dir",required=True,type=Path)
    cli.add_argument("--factory",required=True,type=Path)
    cli.add_argument("--slate-level",type=int,choices=(1,2),default=1)
    args=cli.parse_args()
    if not math.isfinite(args.seconds) or args.seconds<=4:
        cli.error("native translational probe requires more than 4 seconds")
    work=Path(mkdtemp(prefix="shadoks-",dir=args.work_dir)).resolve()
    event("sandbox",path=str(work))
    input_data=read_bounded_file(args.input,MAX_INPUT_BYTES)
    problem=parse(input_data)
    upper=judge_model_bounds(problem).upper
    deadline=started+args.seconds
    incumbent=empty_output()
    best=0
    if upper:
        temp=work/"instance.json"
        temp.write_text(json.dumps(native_input(problem,upper)),encoding="utf-8")
        original=work/"problem.json"
        original.write_bytes(input_data)
        output=work/"native"
        output.mkdir()
        remaining=deadline-monotonic()
        reserve=min(5.0,max(1.4,remaining*.18))
        native_wall=remaining-reserve
        if native_wall>1.0:
            event("dispatch",action_id=1,engine="Shadoks-python",target_k=upper)
            inv=run_invocation([sys.executable,"-c",CHILD,str(args.factory.resolve(strict=True)),str(args.seed),
                                str(output),str(temp),str(args.slate_level),str(max(1,int(native_wall-0.4)))],
                               cwd=work,stdout_path=work/"native.stdout",stderr_path=work/"native.stderr",
                               wall_seconds=native_wall,job_memory_limit_bytes=512<<20)
            verify=IsolatedVerifier(original,work,512<<20)
            (work/"native-receipt.json").write_text(json.dumps(asdict(inv),indent=2),encoding="utf-8")
            if not inv.cleanup_confirmed:
                return 2
            # The upstream process may be stopped at its wall cap after persisting candidates.
            candidates=[]
            for path in output.glob("*.json"):
                try:
                    k,poses=project(problem,read_bounded_file(path,MAX_OUTPUT_BYTES))
                    candidates.append((k,path.name,poses))
                except (OSError,ValueError,TypeError,KeyError):
                    continue
            for k,_,poses in sorted(candidates,key=lambda x:(-x[0],x[1])):
                if k<=best or deadline-monotonic()<0.4:
                    continue
                try:
                    raw=serialize(problem,poses)
                    token=verify(problem,raw,MAX_OUTPUT_BYTES,deadline-0.25)
                    if token.verdict=="VALID" and token.n==k and token.byte_sha256==sha256(raw).hexdigest():
                        event("verification",action_id=1,outcome="committed",b_before=best,b_after=k,
                              elapsed_seconds=monotonic()-started,header={"byte_sha256":token.byte_sha256})
                        incumbent,best=raw,k
                        break
                except (TimeoutError,ContractError,OSError):
                    continue
            event("external_native",action_id=1,native_wall_seconds=inv.elapsed_seconds,
                  native_status=inv.status,domain="rounded_translation_only",verified_n=best)
    sys.stdout.buffer.write(incumbent)
    sys.stdout.buffer.flush()
    event("final",n=best,byte_sha256=sha256(incumbent).hexdigest(),engine_outcome="committed" if best else "no_proposal")
    return 2 if monotonic()>=deadline else 0


if __name__=="__main__":
    raise SystemExit(main())