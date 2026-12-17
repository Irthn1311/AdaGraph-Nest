"""Independent measured Sparrow CLI comparison with verified complete-kit projection."""

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from math import isfinite, radians, tau
import os
from pathlib import Path
import sys
from tempfile import mkdtemp
from time import monotonic

from .bounds import judge_model_bounds
from .framing import read_bounded_file
from .isolated_verify import IsolatedVerifier
from .native_engines import _circle_proxy, crop_d3
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, empty_output, parse, serialize
from .runner import run_invocation


def _log(event, **fields):
    print(json.dumps({"event":event,"at":monotonic(),**fields}, separators=(",",":")), file=sys.stderr, flush=True)


def make_instance(problem, target, name="agn-comparison"):
    items=[]
    for i,piece in enumerate(problem.pieces):
        if piece.radius is not None:
            vertices = _circle_proxy(piece.radius)
            rotation = {"mode":"discrete","angles":[0]}
        else:
            x0,y0=piece.vertices[0]
            vertices=[(float(x-x0),float(y-y0)) for x,y in piece.vertices]
            rotation={"mode":"continuous"}
        items.append({"id":i,"demand":target*piece.quantity,
                      "shape":{"type":"simple_polygon","data":vertices},
                      "orientation":{"rotation":rotation}})
    # Jagua's importer offsets both sides of the sheet. Crop checks true extents.
    return {"name":name,"strip_height":problem.W+1.0,"min_item_separation":1.0,"items":items}


def parse_placements(problem, target, answer):
    solution=answer["solution"]
    if type(solution["strip_width"]) not in (int,float) or not isfinite(solution["strip_width"]):
        raise ContractError("native strip width is invalid")
    items=solution["layout"]["placed_items"]
    expected=Counter({i:target*p.quantity for i,p in enumerate(problem.pieces)})
    if not isinstance(items,list) or len(items)!=sum(expected.values()):
        raise ContractError("native strip has unexpected item count")
    poses=[]
    for j, row in enumerate(items):
        i=row["item_id"]
        if type(i) is not int or expected[i]<=0:
            raise ContractError("native strip has unexpected item id")
        move=row["transformation"]
        if move.get("reflected",False) is not False:
            raise ContractError("native strip uses reflection")
        x,y=move["translation"]
        angle=move["rotation"]
        if any(type(v) not in (int,float) or not isfinite(v) for v in (x,y,angle)):
            raise ContractError("native strip pose is malformed")
        poses.append(Pose(f"sparrow-{j}",i,float(x),float(y),0.0 if problem.pieces[i].radius else radians(angle % 360)%tau,
                          "Sparrow-Cli-0.3.0"))
        expected[i]-=1
    return tuple(poses),solution["strip_width"]


def run(args, started):
    deadline=started+args.seconds
    work=Path(mkdtemp(prefix="sparrow-",dir=args.work_dir)).resolve()
    problem_path=work/"problem.json"
    contents=read_bounded_file(args.input,MAX_INPUT_BYTES)
    problem=parse(contents)
    problem_path.write_bytes(contents)
    _log("sandbox",path=str(work))
    backend=args.backend_path.resolve(strict=True)
    bound=judge_model_bounds(problem).upper
    verify=IsolatedVerifier(problem_path,work,512<<20,profile_phases=True)
    incumbent=empty_output()
    best=0
    ended="no_proposal"
    if args.native_profile=="bootstrap" and bound>2:
        targets=(2,bound)
    else:
        targets=(bound,) if bound>0 else ()
    for action,target in enumerate(targets,1):
        now=monotonic()
        remaining=deadline-now
        if remaining<=2.0:
            break
        reserve=min(5.5,max(1.25,remaining*0.15))
        slice_seconds=remaining-reserve
        if action<len(targets):
            slice_seconds=min(slice_seconds,max(2.5,args.seconds*0.23))
        # The native CLI starts its timed phases after constructing the initial
        # strip. Leave room for that construction and final JSON serialization.
        copies = target * sum(piece.quantity for piece in problem.pieces)
        startup_margin = min(5.0, 0.85 + 0.0035 * copies + 0.05 * max(0, len(problem.pieces) - 2))
        native_seconds = int(slice_seconds - startup_margin)
        if native_seconds < 1:
            break
        trial=work/f"action-{action:04d}"
        trial.mkdir()
        instance=trial/"strip.json"
        instance.write_text(json.dumps(make_instance(problem,target)),encoding="utf-8")
        _log("dispatch", action_id=action, engine="Sparrow-CLI", target_k=target,
             native_seconds=native_seconds, seed=args.seed)
        allotted=min(slice_seconds,deadline-monotonic()-reserve)
        if allotted<=0:
            break
        result=run_invocation([str(backend),"-i",str(instance),"-t",str(native_seconds),
                               "-s",str((args.seed+action-1)%(1<<32)),"--workers","1"],
                              cwd=trial, stdout_path=trial/"stdout.log", stderr_path=trial/"stderr.log",
                              wall_seconds=allotted,
                              job_memory_limit_bytes=512<<20)
        receipt={"target_k":target,"native_budget_seconds":native_seconds,"startup_margin_seconds":startup_margin,"native":asdict(result),
                 "strip_width_mm":None,"adapter_seconds":None,"verified_n":None}
        if result.cleanup_confirmed:
            finished=monotonic()
            try:
                answer=json.loads(read_bounded_file(trial/"output/final_agn-comparison.json",MAX_OUTPUT_BYTES))
                native,width=parse_placements(problem,target,answer)
                receipt["strip_width_mm"]=width
                poses=crop_d3(problem,native,deadline=min(deadline-0.8,finished+reserve*0.55),retained_y_only=True)
                receipt["adapter_seconds"]=monotonic()-finished
                if poses:
                    payload=serialize(problem,poses)
                    cut=min(deadline-0.35,monotonic()+max(0.5,reserve*0.75))
                    token=verify(problem,payload,MAX_OUTPUT_BYTES,cut)
                    if token.verdict=="VALID" and token.n is not None:
                        receipt["verified_n"]=token.n
                        if token.n>best and token.byte_sha256==sha256(payload).hexdigest():
                            ending=monotonic()
                            _log("verification",action_id=action,outcome="committed",b_before=best,b_after=token.n,
                                 elapsed_seconds=ending-started,header={"byte_sha256":token.byte_sha256})
                            incumbent,best=payload,token.n
                            ended="committed"
            except Exception as exc:
                receipt["diagnostic"]=str(exc)
        (trial/"receipt.json").write_text(json.dumps(receipt,indent=2,default=str),encoding="utf-8")
        _log("external_native", action_id=action, native_wall_seconds=result.elapsed_seconds,
             adapter_seconds=receipt["adapter_seconds"], native_status=result.status, verified_n=receipt["verified_n"])
        if not result.cleanup_confirmed:
            return 2
        if best>=bound:
            break
    sys.stdout.buffer.write(incumbent)
    sys.stdout.buffer.flush()
    _log("final",n=best,byte_sha256=sha256(incumbent).hexdigest(),engine_outcome=ended)
    return int(monotonic()>=deadline)*2


def main():
    started=monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--seconds",type=float,required=True)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--work-dir",type=Path,required=True)
    parser.add_argument("--backend-path",type=Path,required=True)
    parser.add_argument("--native-profile",choices=("strip","bootstrap"),default="strip")
    args=parser.parse_args()
    if not isfinite(args.seconds) or args.seconds<=0:
        parser.error("seconds must be finite and positive")
    os.environ["RAYON_NUM_THREADS"]="1"
    return run(args,started)


if __name__=="__main__":
    raise SystemExit(main())
