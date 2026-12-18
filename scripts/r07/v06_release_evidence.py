"""Build the Vietnamese v0.6 report and public aggregate evidence after closure."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from adagraph_nest.r07.v06_registry_profile import distribution


PHASES = (
    "standalone-resource-profile", "mechanisms-30", "adaptive-collection", "policy-ablation",
    "finalist-development-120", "controlled-finalists-120", "screen-baselines", "screen-v06-full",
    "full120-baselines", "full120-v06-challengers", "hard-cases-repeated-seeds-120",
    "independent-holdout-30", "independent-holdout-120",
)
RESTRICTED = re.compile(
    r"(?:[A-Z]:[\\/]+(?:DuAn|Users)[\\/]|\bset_[0-9]{6}\b|"
    r"(?:gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,})|-----BEGIN .*PRIVATE KEY-----)", re.I,
)
STUDY_SOURCE = {
    "scripts/r07/v06_action_study.py",
    *(f"src/adagraph_nest/r07/v06_{name}.py" for name in (
        "adapt_fit", "adaptive", "dual", "dual_packing", "dual_policy", "packing",
    )),
    *(f"tests/r07/test_v06_{name}.py" for name in ("action_study", "adaptive", "dual", "packing")),
}
LEARNER_SOURCE = {"scripts/r07/v06_fullscreen_learning.py", "tests/r07/test_v06_fullscreen_learning.py"}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def study_patch(stage, study, learner):
    plan = read(stage / "s15-action-study-follow-up/study-plan.json")
    frozen = plan["production_commit"]
    if git(study, "rev-parse", "HEAD").decode().strip() != plan["runner_commit"]:
        raise ValueError("S15 source patch differs from the study measurement commit")
    for repo in (study, learner):
        if git(repo, "status", "--porcelain"):
            raise ValueError("S15 publication source checkout is dirty")
    included = set(git(study, "diff", "--name-only", frozen, "HEAD").decode().splitlines())
    if included != STUDY_SOURCE:
        raise ValueError("S15 study changes differ from the reviewed source allowlist")
    parts = (git(study, "diff", "--no-ext-diff", "--binary", frozen, "HEAD", "--", *sorted(STUDY_SOURCE)),
             git(learner, "diff", "--no-ext-diff", "--binary", frozen, "HEAD", "--", *sorted(LEARNER_SOURCE)))
    if not all(parts):
        raise ValueError("missing supplemental S15 code")
    return b"".join(parts)


def phase(stage, name):
    root = stage / name
    summary, manifest = read(root / "summary.json"), read(root / "manifest.json")
    source = root / "runs.jsonl"
    rows = [json.loads(line) for line in source.read_bytes().splitlines()]
    expected = len(manifest["cases"]) * len(manifest["arms"]) * len(manifest["seeds"])
    if summary["status"] != "complete" or len(rows) != expected or summary["completed_runs"] != expected:
        raise ValueError(f"{name} did not finish its complete schedule")
    ids = {(row["case_id"], row["seed"], row["arm_id"]) for row in rows}
    keys = {(case["id"], seed, arm["id"]) for case in manifest["cases"] for seed in manifest["seeds"]
            for arm in manifest["arms"]}
    if ids != keys or len(ids) != expected:
        raise ValueError(f"{name} does not match its scheduled run keys")
    by_arm = defaultdict(list)
    for row in rows:
        by_arm[row["arm_id"]].append(row)
    arms = {}
    metrics = ("cpu_seconds", "wall_seconds", "external_recheck_seconds", "time_to_first_gain_outer_seconds_reported",
               "time_to_last_gain_outer_seconds_reported", "sampled_peak_tree_working_set_bytes")
    for arm, selected in sorted(by_arm.items()):
        wa = sum(Fraction(row["wa_upper_mm2"]) for row in selected)
        arms[arm] = {"runs": len(selected), "verified": sum(row["status"] == "valid" for row in selected),
                     "kits": sum(row["n"] for row in selected), "wa_mm2": str(wa), "wa_m2": float(wa / 1_000_000),
                     "status": Counter(row["status"] for row in selected),
                     "time_limit_exceeded": sum(row["deadline_met"] is False for row in selected),
                     "cleanup_unconfirmed": sum(row["cleanup_confirmed"] is not True for row in selected),
                     "sampled_peak_tree_bytes": max((row.get("sampled_peak_tree_working_set_bytes") or 0 for row in selected), default=0),
                     "peak_job_memory_bytes": max((row.get("reported_peak_job_memory_bytes") or 0 for row in selected), default=0),
                     "metrics": {field: distribution([row[field] for row in selected if row.get(field) is not None])
                                 for field in metrics}}
        if (name in ("policy-ablation", "adaptive-collection") or name.startswith("s15-action-study-")
                or any(label in arm for label in ("learned", "online", "exploration"))):
            reasons = Counter()
            for row in selected:
                path = Path(row["timeline_path"]) if row.get("timeline_path") else None
                if path is None:
                    continue
                if digest(path) != row["timeline_sha256"]:
                    raise ValueError(f"{name} contains a changed action trace")
                for line in path.read_bytes().splitlines():
                    event = json.loads(line)["reported"]
                    if event["event"] == "policy_attempt":
                        reasons[event["decision"].get("reason", "undeclared")] += 1
            arms[arm]["policy_decision_reasons"] = reasons
    groups = {(row.get("family"), row.get("case_metadata", {}).get("source_job")) for row in rows}
    comparisons = paired_wa(by_arm)
    return {"cases": len(manifest["cases"]), "jobs_or_families": len(groups), "seeds": manifest["seeds"],
            "wall_budget_seconds": manifest["wall_seconds"], "code_commit": manifest["code_commit"],
            "ledger_sha256": digest(source), "arms": arms, "paired_wa": comparisons,
            "status_counts": summary["status_counts"]}


def paired_wa(by_arm):
    values = {arm: {(row["case_id"], row["seed"]): Fraction(row["wa_upper_mm2"]) for row in rows}
              for arm, rows in by_arm.items()}
    comparisons = []
    for index, arm in enumerate(sorted(values)):
        for other in sorted(values)[index + 1:]:
            if values[arm].keys() != values[other].keys():
                raise ValueError("paired WA requires the same case and seed keys")
            differences = [value - values[other][key] for key, value in values[arm].items()]
            comparisons.append({"arm": arm, "reference": other, "wins": sum(delta < 0 for delta in differences),
                                "ties": sum(delta == 0 for delta in differences), "losses": sum(delta > 0 for delta in differences),
                                "wa_delta_mm2": str(sum(differences))})
    return comparisons


def recipe(arm):
    argv = arm["argv"]
    replacements = {"--backend-path": "<PackingSolver>", "--policy-model": "<private-frozen-artifact>",
                    "--d2-path": "<PackingSolver>", "--d3-path": "<Spyrrow Python>"}
    output = []
    for index, part in enumerate(argv):
        if index == 0:
            part = "python"
        elif argv[index - 1] in replacements:
            part = replacements[argv[index - 1]]
        elif ("\\" in part or ":/" in part):
            part = Path(part).name
        output.append(part)
    return output


def table(arms):
    rows = ["| Cấu hình | Hợp lệ / lượt | Bộ | Tổng WA (m²) |", "|---|---:|---:|---:|"]
    for name, arm in sorted(arms.items(), key=lambda item: item[1]["wa"]):
        rows.append(f"| {name} | {arm['valid']}/{arm['runs']} | {arm['kits']} | {float(arm['wa'] / 1_000_000):.6f} |")
    return "\n".join(rows)


def phase_table(data):
    return table({arm: {"wa": Fraction(row["wa_mm2"]), "runs": row["runs"], "kits": row["kits"],
                        "valid": row["verified"]} for arm, row in data["arms"].items()})


def public_report(stage, registry):
    phases = {name: phase(stage, name) for name in PHASES}
    frozen = read(stage / "official-finalists-freeze.json")
    independent = read(stage / "independent-holdout-freeze.json")
    operating = read(stage / "operating-point.json")
    model = read(stage / "decision-model.json")
    screen = read(stage / "screen-landscape/screen-landscape-aggregate.json")
    bounds = read(stage / "s14-bounds-census/bounds-summary-private.json")
    if registry["coverage"]["inventory_cases"] != 1000 or registry["coverage"]["planned_cases"] != 1000:
        raise ValueError("publication requires every official input in the competitive scorecard")
    if phases["independent-holdout-120"]["jobs_or_families"] < 2:
        raise ValueError("independent holdout requires multiple source jobs")
    official = {name: {"wa": Fraction(row["all_runs"]["wa_interval_mm2"][1]),
                       "kits": row["all_runs"]["kits"], "runs": row["all_runs"]["runs"],
                       "valid": row["verified_only"]["runs"]} for name, row in registry["by_arm"].items()}
    best = min(arm["wa"] for arm in official.values())
    tied = sorted(name for name, arm in official.items() if arm["wa"] - best < Fraction(1, 100))
    chosen = ", ".join(tied)
    recommendation = min(official, key=lambda name: (registry["by_arm"][name]["deadline_missed"],
        registry["by_arm"][name]["cleanup_unconfirmed"], -official[name]["valid"], official[name]["wa"], name))
    model_public = {key: model["payload"][key] for key in ("version", "thresholds", "runs", "train", "calibration")}
    model_public["model_digest"] = model["model_digest"]
    model_public["artifact_sha256"] = digest(stage / "decision-model.json")
    full_learning = stage / "fullscreen-learning/fullscreen-learning-aggregate.json"
    if full_learning.is_file():
        model_public["full_screen_diagnostic"] = read(full_learning)
        model_public["full_screen_diagnostic_sha256"] = digest(full_learning)
    bks = registry["new_bks_120s"]
    bks_summary = {key: bks[key] for key in ("scope", "ranking", "penalty_policy", "status_counts", "local_optimality_counts",
                                            "population_score", "failure_penalty", "historical_tier_counts")}
    references = {case["case_id"]: case["new_bks_120s"]["verified_n"] for case in registry["cases"]}
    current_gaps = defaultdict(lambda: {"inputs_with_reference": 0, "kit_shortfall": 0, "inputs_at_bks": 0})
    for row in registry["runs"]:
        reference = references[row["case_id"]]
        if reference is not None:
            arm_gaps = current_gaps[row["arm_id"]]
            arm_gaps["inputs_with_reference"] += 1
            arm_gaps["kit_shortfall"] += reference - row["n"]
            arm_gaps["inputs_at_bks"] += int(row["verified"] and reference == row["n"])
    summary = {"scope": "R0.7 reference, official training cohort and separately frozen independent jobs",
               "coverage": registry["coverage"], "by_arm": registry["by_arm"], "matched_baseline": registry["matched_baseline"],
               "landscape_groups": registry["landscape_groups"], "bks_summary": bks_summary, "phases": phases,
               "operating_point": operating, "official_wa_leaders": tied,
               "recommendation_by_validity_then_wa": recommendation, "fresh_bks_gaps_by_arm": dict(current_gaps),
               "model": model_public, "screen_landscape": screen,
               "official_roles": frozen["record_mapping"], "challenger_recipes": {arm["id"]: recipe(arm) for arm in frozen["arms"]},
               "holdout_protocol": {"seed": independent["seeds"], "budgets": independent["outer_budgets"],
                                    "register_sha256": independent["register_sha256"], "freeze_sha256": digest(stage / "independent-holdout-freeze.json")},
               "checker_scope": "The public demonstration was compared on synthetic fixtures. Official grading parity is unverified."}
    summary["bounds_census_sha256"] = digest(stage / "s14-bounds-census/bounds-summary-private.json")
    summary["s14_summary_numeric"] = {key: value for key, value in bounds.items() if type(value) in (int, float, bool)}
    packing_path = stage / "packing-finalist-profile.json"
    packing_report = []
    if packing_path.is_file():
        packing_profile = read(packing_path)
        if packing_profile["ledger_sha256"] != phases["finalist-development-120"]["ledger_sha256"]:
            raise ValueError("Packing profiling source ledger does not match finalist evidence")
        summary["packing_nested_verification_profile"] = packing_profile
        metrics = packing_profile["seconds"]
        packing_report.append(f"Trong {metrics['native_invocation']['samples']} lượt gọi Packing từ Dual ở vòng finalist, "
                              f"native có trung vị {metrics['native_invocation']['median']:.3f} giây. "
                              f"Tổng hai lớp xác minh ở {metrics['paired_worker_and_parent_recheck']['samples']} hành động có cả hai "
                              f"trung vị {metrics['paired_worker_and_parent_recheck']['median']:.3f} giây. "
                              "Phép đo xác định chi phí cần kiểm tra bằng ablation controlled.")
    controlled = read(stage / "controlled-vs-throughput-private.json")
    summary["controlled_replay"] = {"pairs": len(controlled["pairs"]), "same_n": sum(
        row["controlled_n"] == row["throughput_n"] for row in controlled["pairs"]),
        "deltas_mm2": str(sum(Fraction(row["wa_throughput_minus_controlled_mm2"]) for row in controlled["pairs"])),
        "status_pairs": Counter(row["controlled_status"] + "/" + row["throughput_status"] for row in controlled["pairs"]),
        **{key: controlled[key] for key in ("controlled_ledger_sha256", "throughput_ledger_sha256")}}
    proof_counts = bks_summary["local_optimality_counts"]
    calibration = model_public["calibration"]
    reasons = {name: phases["policy-ablation"]["arms"][name]["policy_decision_reasons"]
               for name in ("dual-switch-learned", "dual-switch-online")}
    decisions = sum(sum(counts.values()) for counts in reasons.values())
    fallbacks = sum(counts["missing_support_static"] for counts in reasons.values())
    study_plan = stage / "s15-action-study-follow-up/study-plan.json"
    study_report = []
    if study_plan.is_file():
        plan = read(study_plan)
        summary["s15_action_study"] = {"scope": plan["scope"], "plan_sha256": digest(study_plan), "budgets": {}}
        for label, budget in plan["budgets"].items():
            selected = phase(stage, f"s15-action-study-{label}")
            if sum(row["runs"] for row in selected["arms"].values()) != budget["matched_runs"]:
                raise ValueError("S15 follow-up results differ from the frozen study")
            summary["s15_action_study"]["budgets"][label] = {"gate": budget["learned_gate"],
                "role_aliases": budget.get("role_aliases", {}), "result": selected}
            study_report.extend((f"Replay S15 mở rộng dùng ngân sách {budget['wall_seconds']} giây trên "
                                 f"{budget['cases']} input thuộc nhóm kiểm tra hình học nội bộ.", phase_table(selected)))
    resources = phases["standalone-resource-profile"]["arms"]
    resources_rows = ["| Engine | Lượt hợp lệ | Peak RSS lấy mẫu (MiB) | CPU p95 (giây) |",
                      "|---|---:|---:|---:|"]
    for name, row in resources.items():
        cpu_p95 = row["metrics"]["cpu_seconds"]["p95"]
        cpu = f"{cpu_p95:.3f}" if cpu_p95 is not None else "—"
        resources_rows.append(f"| {name.removeprefix('resource-').upper()} | {row['verified']}/{row['runs']} | "
                              f"{row['sampled_peak_tree_bytes'] / (1<<20):.1f} | {cpu} |")
    report = ["# AdaGraph-Nest v0.6 · Dual-Core và đối chứng toàn bộ dữ liệu",
              "## Đối chứng chính thức trên đủ 1.000 input training",
              "Mỗi cấu hình được đo với ngân sách ngoài 120 giây và seed đã khóa. Điểm dùng byte đầu ra đã qua kiểm định tham chiếu R0.7. "
              "Lượt lỗi nhận 0 bộ và toàn bộ diện tích tấm trong tổng WA. Các lượt đó vẫn nằm trong mẫu số.",
              table(official),
              f"Cấu hình dẫn đầu theo WA là **{chosen}**. Chênh lệch WA dưới 0,01 mm² được xếp cùng nhóm. "
              "Các arm chạy cùng lớp P-core và ngân sách mỗi invocation. Đối chứng v0.5 và ứng viên v0.6 được thực hiện theo các tranches riêng, "
              "nên phần chênh lệch runtime cần đọc cùng replay controlled và theo dõi điều kiện máy.",
              f"Ứng viên ưu tiên để kiểm tra tiếp cho bản nộp là **{recommendation}** theo deadline, dọn tiến trình, tỷ lệ hợp lệ và WA. "
              "Đề xuất cần đối chiếu với kết quả holdout và quy định backend của ban tổ chức.",
              "## R0 · Hạ tầng và tài nguyên",
              f"Harness dùng {operating['selected']['workers']} worker cho profile throughput. "
              f"Hiệu chuẩn ngân sách ngắn đo được {operating['selected']['throughput_runs_hour']:.0f} lượt/giờ. "
              f"Replay controlled so lại {summary['controlled_replay']['pairs']} cặp, với "
              f"{summary['controlled_replay']['same_n']} cặp đạt cùng số bộ. Báo cáo phân bố CPU, wall time, "
              "verifier, peak memory và coverage riêng theo pha.",
              "\n".join(resources_rows),
              "## S12–S13 · PackingSolver và Dual-Core",
              "So sánh dưới đây là sàng lọc 30 giây trên development và dùng cùng seed trong mỗi block. "
              "Các cấu hình lọt vào đợt 120 giây được khóa theo kết quả phát triển.",
              phase_table(phases["mechanisms-30"]),
              "D6 có thể nhận bố cục đã xác minh từ chính nó. PackingSolver nhận quota đích từ incumbent đã kiểm định. "
              "Khoá cứng vật thể của backend có ngữ nghĩa riêng và không được dùng như warm start có thể di chuyển.",
              *packing_report,
              "## S14 · Cận toán học và BKS",
              "Đợt census hoàn thành đủ 1.000 input. Mười hai phép chiếu đĩa được chứng nhận và tái tính, "
              "với cận trên mạnh nhất của toàn bộ tập official giữ nguyên so với v0.5. "
              "Kết quả phủ định của candidate pool hữu hạn thuộc phạm vi pool đó.",
              f"BKS của đợt 120 giây có {sum(proof_counts.values())} disposition có ghi phạm vi tối ưu. "
              "Xem `bks_summary.local_optimality_counts` để phân biệt đạt cận đã tái tính, cận hở và ca thiếu nghiệm hợp lệ. "
              "BKS là dữ liệu đánh giá, tách khỏi bộ giải dùng để dự thi.",
              "## S15 · Decision Model và ablation",
              "Các chính sách dùng chung menu. Train và calibration được tách theo job. Các hành động bị cắt "
              "được giữ nhãn censoring. Model trở về lựa chọn quy tắc khi menu thiếu support.",
              phase_table(phases["policy-ablation"]),
              f"Dữ liệu calibration ghi {calibration['supported_menus']}/{calibration['attempts']} menu đủ support. "
              f"Trong ablation, các arm có model dùng lựa chọn tĩnh ở {fallbacks}/{decisions} quyết định quan sát được. "
              "Chênh lệch WA từ các quyết định fallback chưa cung cấp bằng chứng về lợi ích của model.",
              *study_report,
              "## Kiểm chứng độc lập 120 giây",
              phase_table(phases["independent-holdout-120"]),
              "Tập holdout có register, cấu hình và seed khóa riêng. Bộ training 1.000 input và các tập lịch sử phục vụ development. "
              "Sàng lọc hình học dùng ba nguồn Fance, FreeSewing Huey và JPL Open Source Rover. Hai nguồn thuộc miền garment. "
              "Các phép so theo seed có cùng nguồn hình học được ghép cặp. Phạm vi khái quát hóa là ba job này. "
              "Các cặp thêm seed trên nhóm WA khác biệt và gap lớn nằm trong pha `hard-cases-repeated-seeds-120`.",
              "## Tính đúng và phạm vi chứng cứ",
              "Đối chiếu demo công khai cho thấy 13/16 ca tổng hợp đồng thuận về chấp nhận bố cục. Ba ca khác biệt ở xử lý số và định dạng hình học. "
              "Phép chấm chính thức, giới hạn runtime và quyền dùng backend trong bản nộp cần xác nhận riêng.",
              "## Tái lập",
              "Đọc `aggregate.json` để đối chiếu độ phủ, WA, resource, ablation, lựa chọn cấu hình, provenance và SHA-256 của các ledger. "
              "Bộ công bố chỉ chứa dữ liệu tổng hợp và cấu hình đã lọc. [Demo IT Hackathon](https://it-hackathon-2026.vercel.app/)"]
    return "\n\n".join(report) + "\n", summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--public-output", required=True, type=Path)
    parser.add_argument("--study-checkout", type=Path)
    parser.add_argument("--learner-checkout", type=Path)
    args = parser.parse_args()
    if bool(args.study_checkout) != bool(args.learner_checkout):
        parser.error("--study-checkout and --learner-checkout must be supplied together")
    stage = args.stage.resolve()
    report, summary = public_report(stage, read(args.registry))
    output = args.public_output
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        bundle = Path(temporary) / "publishable"
        bundle.mkdir()
        if args.study_checkout:
            patch = bundle / "action-study.patch"
            patch.write_bytes(study_patch(stage, args.study_checkout, args.learner_checkout))
            summary["s15_action_study"]["source_patch_sha256"] = digest(patch)
            report += "\n`action-study.patch` chứa mã nguồn cho replay S15 mở rộng. Áp dụng patch lên cây mã nguồn công bố " \
                      "để tái lập cơ chế opt-in trong đối chứng. Dữ liệu đầu vào và model fit lưu riêng.\n"
        (bundle / "REPORT_VI.md").write_text(report, encoding="utf-8", newline="\n")
        write(bundle / "aggregate.json", summary)
        files = sorted(bundle.iterdir())
        if any(RESTRICTED.search(path.read_text(encoding="utf-8")) for path in files):
            raise ValueError("public evidence contains a private identifier, path or credential pattern")
        (bundle / "SHA256SUMS.txt").write_text("".join(f"{digest(path)}  {path.name}\n" for path in files),
                                              encoding="ascii", newline="\n")
        bundle.rename(output)


if __name__ == "__main__":
    main()
