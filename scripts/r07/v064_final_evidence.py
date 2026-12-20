"""Render the A5 decision tables from reconciled, complete D0–D4 evidence."""

import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import shutil

from v064_campaign import ANGLE, FROZEN_TEAM, PARENT, V063_SEARCH, V063_TEAM
from v064_results import close

LABELS = ("d0-gate", "d0-qualified", "d1-conditioned", "d2-components",
          "d3-integrated", "d4-controlled", "d4-deadline")


def number(value, digits=3):
    return "—" if value is None else f"{float(value):.{digits}f}".replace(".", ",")


def wa(arm):
    return Fraction(arm["wa_interval_mm2"][1]) / 1_000_000


def table(group, *, diagnostics=False):
    text = ["| Arm | Hợp lệ / tổng | Số bộ | WA m² | Wall median / P95 (s) |",
            "|---|---:|---:|---:|---:|"]
    for name, arm in group["arms"].items():
        valid = arm["statuses"].get("valid", 0)
        wall = arm["wall_seconds"]
        text.append(f"| {name} | {valid}/{arm['runs']} | {arm['kits']} | {number(wa(arm), 6)} "
                    f"| {number(wall['median'])} / {number(wall['p95'])} |")
    if diagnostics:
        text.extend(("", "| Arm | First / best gain median (s) | Stagnation median (s) | "
                     "CPU median (s) | RSS cây Job P95 (MiB) |",
                     "|---|---:|---:|---:|---:|"))
        for name, arm in group["arms"].items():
            rss = arm["working_set_bytes"]["p95"]
            text.append(f"| {name} | {number(arm['gain_seconds']['median'])} / {number(arm['best_gain_seconds']['median'])} "
                        f"| {number(arm['terminal_no_gain']['median'])} | {number(arm['cpu_seconds']['median'])} "
                        f"| {number(None if rss is None else rss / 2**20)} |")
    return "\n".join(text)


def ranked_candidates(d3, *replays):
    arms = d3["match"]["all"]["arms"]
    reviews = [part["match"]["all"]["arms"] for part in replays]
    qualified = [name for name, arm in arms.items()
                 if not arm["penalties"] and not arm["valid_empty"]
                 and all(name not in panel or not panel[name]["penalties"] for panel in reviews)]
    # Historical controls break exact WA/evidence ties. A development candidate
    # remains provisional until the environment and the held-out gate are verified.
    qualified.sort(key=lambda n: (wa(arms[n]), n not in (PARENT, ANGLE), n))
    return qualified


def _clean_text(path, content):
    path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")


def render(summary, recipes, output, controlled_rows):
    phases = summary["phases"]
    d3, controlled, deadline = (phases[key] for key in LABELS[-3:])
    witness = phases.get("d4-team-witness")
    match = d3["match"]
    seeds = ", ".join(map(str, d3["seeds"]))
    parts = [
        "# D3 · Fresh 120 giây", "",
        f"{d3['inputs']} input development, seed {seeds}. "
        f"Giữ đủ {match['all_blocks']} block trong bảng điểm chính, kể cả penalty.",
        "", table(match["all"], diagnostics=True),
        "", f"## Common-valid · {match['common_valid_blocks']} block", "",
        table(match["common_valid"]),
        "", "## Thắng–hòa–thua theo block", "",
        "| Arm | Đối chứng | Thắng | Hòa | Thua | Δ WA m² |", "|---|---|---:|---:|---:|---:|",
    ]
    for pair in match["all"]["paired"]:
        parts.append(f"| {pair['arm']} | {pair['reference']} | {pair['wins']} | {pair['ties']} | {pair['losses']} "
                     f"| {number(Fraction(pair['wa_upper_endpoint_delta_mm2']) / 1_000_000, 6)} |")
    for seed, sub in d3["by_seed"].items():
        parts.extend(("", f"## Seed {seed}", "", table(sub["all"])))
    parts.extend(("", "Phân theo strata và timing đầy đủ có trong bản tổng hợp. "
                  "[Ledger](EXPERIMENT_LEDGER/results.csv) · [Bảng tổng hợp](EXPERIMENT_LEDGER/summary-public.json)"))
    _clean_text(output / "INTEGRATED_120S_RESULTS.md", "\n".join(parts))

    replays = [
        "# D4 · Replay một P-core", "",
        "Một Job tại một thời điểm, cùng outer budget 120 giây. Hai panel giữ riêng vì cách chọn ca và seed khác nhau.", "",
        "## Ca được chọn sau D3", "", table(controlled["match"]["all"], diagnostics=True), "",
        "## Hai ca deadline lịch sử · seed 306333", "", table(deadline["match"]["all"]), "",
    ]
    if witness:
        replays.extend(("## Block Team thắng Parent trong D3 · seed 406433", "",
                        table(witness["match"]["all"]), ""))
    replays.extend(("| Pha | Input | Seed | Arm | Bộ | WA m² | Runtime (s) | Status | Deadline | Cleanup |",
                    "|---|---|---:|---|---:|---:|---:|---|---|---|"))
    for row in sorted(controlled_rows, key=lambda r: (r["phase"], r["input"], r["seed"], r["arm"])):
        replays.append(f"| {row['phase']} | `{row['input']}` | {row['seed']} | {row['arm']} | {row['kits']} "
                       f"| {number(row['wa_upper_m2'], 6)} | {number(row['wall_seconds'])} | {row['status']} "
                       f"| {row['deadline_met']} | {row['cleanup_confirmed']} |")
    replays.extend(("", "[Ledger](EXPERIMENT_LEDGER/results.csv) · [Sự cố C3](DEADLINE_CLEANUP_REGRESSION.md)"))
    _clean_text(output / "CONTROLLED_REPLAY.md", "\n".join(replays))

    evidence = (controlled, deadline, witness) if witness else (controlled, deadline)
    candidates = ranked_candidates(d3, *evidence)
    roles = [("Primary", candidates[0] if candidates else None),
             ("Fallback", candidates[1] if len(candidates) > 1 else None)]
    candidate_text = [
        "# D5 · Danh mục ứng viên A6", "",
        "Xét arm có kết quả dương, hợp lệ ở mọi lượt D3 và không có penalty ở các replay D4 của arm. "
        "Xếp theo tổng WA của toàn panel D3. Khi WA hòa chính xác, giữ ưu tiên đối chứng V063.",
        "", "| Vai trò | Arm | Bộ | WA m² |", "|---|---|---:|---:|",
    ]
    for role, arm in roles:
        if arm:
            observed = match["all"]["arms"][arm]
            candidate_text.append(f"| {role} | {arm} | {observed['kits']} | {number(wa(observed), 6)} |")
        else:
            candidate_text.append(f"| {role} | Chưa có arm đủ điều kiện | — | — |")
    candidate_text.extend(("", "Đề xuất phục vụ qualification A6 trên development. "
                           "Giữ backend, artifact checksum, outer 120 giây, cap bộ nhớ và R0.7 output contract theo recipe. "
                           "[Recipe](EXPERIMENT_LEDGER/benchmark-recipes.json) · [Qualification](A6_QUALIFICATION_PLAN.md)"))
    _clean_text(output / "FINAL_CANDIDATE_REGISTER.md", "\n".join(candidate_text))
    panel_recipe = recipes["phases"]["d3-integrated"]
    selected_recipes = {r["id"]: r for r in panel_recipe["arms"]}
    frozen = {PARENT: V063_SEARCH, ANGLE: V063_SEARCH, FROZEN_TEAM: V063_TEAM}
    register = {
        "version": 1,
        "scope": "development proposal for A6",
        "runtime_profile": {key: panel_recipe[key] for key in (
            "outer_seconds", "solver_seconds", "recheck_seconds", "memory_bytes", "profile", "cpu_class",
            "affinity_masks", "seeds")},
        **{role.lower(): {"arm": arm, "solver_source_commit": frozen.get(arm, panel_recipe["source_commit"]),
                         "measured_recipe": selected_recipes[arm]} if arm else None for role, arm in roles},
    }
    _clean_text(output / "candidate-recipes.json", json.dumps(register, indent=2, ensure_ascii=False))

    landscape = ["# Performance landscape A5", "",
                 "Cận được đối chiếu trên model R0.7. BKS là witness đã kiểm trên cùng input và horizon đã ghi.", "",
                 "| Arm D3 | Certified gap median (bộ) | Prior BKS gap median (bộ) | Lượt chạm cận |",
                 "|---|---:|---:|---:|"]
    for name, stats in match["all"]["arms"].items():
        landscape.append(f"| {name} | {number(stats['gap_certified']['median'], 2)} "
                         f"| {number(stats['gap_to_observed_bks']['median'], 2)} | {stats['certified_bound_matches']} |")
    landscape.extend(("", "| Tier BKS | Input có witness | Input có witness mới hoặc tăng quota |", "|---|---:|---:|"))
    for name, vals in summary["observed_bks_tiers"].items():
        landscape.append(f"| `{name}` | {vals['witnesses']} | {vals['new_or_improved']} |")
    landscape.extend(("", "Per-input gap và trạng thái từng lượt có trong ledger. Overlay witness và byte ứng viên ở private.",
                      "[Ledger](EXPERIMENT_LEDGER/results.csv) · [Registry input](CASE_REGISTRY.json)"))
    _clean_text(output / "PERFORMANCE_LANDSCAPE_UPDATE.md", "\n".join(landscape))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new A5 private evidence directory")
    parser.add_argument("--team-witness", action="store_true", help="also reconcile the exact-seed Team win replay")
    args = parser.parse_args()
    workspace = args.workspace.resolve(strict=True)
    output = args.output.resolve()
    root = workspace / "experiments/V064/A5/private"
    if not output.is_relative_to(root) or output == root:
        parser.error("output must be under the A5 private evidence directory")
    closure = output / "reconciled"
    labels = (*LABELS, "d4-team-witness") if args.team_witness else LABELS
    total = close(workspace, closure, [f"{label}={root / label}" for label in labels])
    ledger = output / "EXPERIMENT_LEDGER"
    ledger.mkdir()
    for name in ("results.csv", "summary-public.json", "benchmark-recipes.json"):
        shutil.copyfile(closure / name, ledger / name)
    summary = json.loads((closure / "summary-public.json").read_bytes())
    recipes = json.loads((closure / "benchmark-recipes.json").read_bytes())
    with (closure / "results.csv").open(encoding="utf-8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["stage"] == "D4"]
    render(summary, recipes, output, rows)
    print(f"Rendered final A5 evidence for {total} terminal runs.")


if __name__ == "__main__":
    main()
