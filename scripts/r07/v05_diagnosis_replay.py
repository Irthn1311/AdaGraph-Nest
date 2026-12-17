"""Compare scoped keep/repair diagnoses with matched finite repair and prior gain traces."""

import argparse
import json
from pathlib import Path
from time import monotonic, perf_counter
from hashlib import sha256

from adagraph_nest.r07.finite import _Deadline, build_repair_graph, solve_d5_fixed_pool
from adagraph_nest.r07.graph_profiles import GraphMetrics, GraphWorkspace
from adagraph_nest.r07.problem import Pose, parse, serialize
from adagraph_nest.r07.repair import _generated_pool, solve_d4_fixed_pool
from adagraph_nest.r07.search_geometry import SearchGeometry
from adagraph_nest.r07.state import GeometryPolicy
from adagraph_nest.r07.v05_bottleneck import diagnose_fixed_pool
from adagraph_nest.r07.v05_bounds import certified_bounds
from adagraph_nest.r07.verifier import verify_bytes


def read_lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def source(row):
    events=[r["reported"] for r in read_lines(Path(row["timeline_path"]))]
    sandbox=Path(next(e["path"] for e in events if e["event"]=="sandbox"))
    commits=[e for e in events if e["event"]=="commit"]
    if not commits:
        return None
    commit=commits[-1]
    path=sandbox/f"action-{commit['action_id']:04d}"/"proposal-snapshot.json"
    if not path.is_file():
        return None
    return path


def study(row,destination):
    path=source(row)
    if not path:
        return {"case":row["case_id"],"run":row["run"],"status":"source_unavailable"}
    problem=parse(Path(row["input_path"]).read_bytes())
    snapshot=json.loads(path.read_bytes())
    poses=tuple(Pose(**v) for v in snapshot["poses"])
    original=verify_bytes(problem,serialize(problem,poses))
    if original.verdict!="VALID" or original.n!=row["n"] or original.byte_sha256!=row["output_sha256"]:
        return {"case":row["case_id"],"run":row["run"],"status":"source_unreconciled"}
    target=row["n"]+1
    bound=certified_bounds(problem)
    data={"case":row["case_id"],"family":row["family"],"seed":row["seed"],"n":row["n"],"target":target,
          "problem_digest":problem.problem_digest,"source_byte_sha256":original.byte_sha256,
          "area":bound.certificates[0].upper,"upper":bound.upper,
          "methods":[[c.method,c.upper] for c in bound.certificates],
          "idle_after_last_gain":row["wall_seconds"]-(row["time_to_last_gain_outer_seconds_reported"] or 0)}
    if bound.upper<target:
        return data|{"status":"model_excludes_target","optimal_local":bound.upper==original.n}
    sheet=GeometryPolicy("sheet",(0,0,problem.L,problem.W))
    begin=perf_counter()
    try:
        pool=_generated_pool(problem,sheet,SearchGeometry(problem,sheet),poses,target,monotonic()+7,131)
    except _Deadline:
        return data|{"status":"generation_timeout","generation_seconds":perf_counter()-begin}
    data["generation_seconds"]=perf_counter()-begin
    data["pool_size"]=len(pool)
    metrics=GraphMetrics()
    graph=build_repair_graph(problem,sheet,target_k=target,deadline=monotonic()+9,
                             old=poses,candidates=pool,workspace=GraphWorkspace("spatial"),metrics=metrics)
    data["build_seconds"]=metrics.wall_ns/1e9
    if graph is None:
        return data|{"status":"build_timeout"}
    data["status"]="finite_study"
    begin=perf_counter()
    diagnosis=diagnose_fixed_pool(graph,max_removed=2,deadline=monotonic()+4,
                                 generation={"limits_hit":["right_angle_grid","bounded_pool"]})
    data["diagnosis_seconds"]=perf_counter()-begin
    data["diagnosis"]=diagnosis.as_dict()
    outcomes={}
    for name,solve in (("D4",solve_d4_fixed_pool),("D5-quorum",solve_d5_fixed_pool)):
        begin=perf_counter()
        kwargs={"search_strategy":"quorum"} if name=="D5-quorum" else {}
        # Fresh workspace for each solver to avoid pair-cache priming between arms.
        current=build_repair_graph(problem,sheet,target_k=target,deadline=monotonic()+9,
                                   old=poses,candidates=pool,workspace=GraphWorkspace("spatial"))
        if current is None:
            outcomes[name]={"status":"build_timeout"};continue
        if current.digest!=graph.digest:
            raise ValueError("diagnostic and search domains differ")
        rebuild=perf_counter()-begin
        begin=perf_counter()
        result=solve(current,max_removed=2,deadline=monotonic()+3,**kwargs)
        search=perf_counter()-begin
        begin=perf_counter()
        verdict=None
        accepted=None
        if result.status=="SAT":
            candidate=serialize(problem,result.poses)
            verifier=verify_bytes(problem,candidate)
            verdict=verifier.verdict
            if verdict=="VALID":
                accepted=verifier.n
                (destination.with_suffix(f".{name}.candidate.json")).write_bytes(candidate)
        outcomes[name]={"status":result.status,"diagnostic":result.reason,"verified_n":accepted,
                        "verdict":verdict,"rebuild_seconds":rebuild,"search_seconds":search,
                        "verify_seconds":perf_counter()-begin,"scope_digest":result.scope.digest}
    return data|{"outcomes":outcomes}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace",type=Path)
    cli.add_argument("stage",type=Path)
    args=cli.parse_args()
    out=args.stage/"diagnosis"
    out.mkdir()
    legacy=read_lines(args.workspace/"experiments/V04/holdout-120-results/runs.jsonl")
    new=read_lines(args.stage/"competitive-120-results/runs.jsonl")
    selected={}
    for row in legacy+new:
        if row["status"]!="valid" or row["n"]<=0 or row["arm_id"] not in {"D6-ils-warm","v04-ils-warm"}:
            continue
        key=(row["family"],row["case_id"])
        if row["seed"] not in {397,769}:
            continue
        selected[key]=row
    for index,row in enumerate(selected.values(),1):
        target=out/f"study-{index:02d}.json"
        evidence=study(row,target)
        target.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
        print(index,row["case_id"],evidence["status"],flush=True)


if __name__=="__main__":
    main()