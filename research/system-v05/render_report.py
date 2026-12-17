"""Render the Vietnamese campaign report from completed, byte-audited evidence."""

import argparse
from fractions import Fraction
from pathlib import Path
import re

from summarize_v05 import digest, read


def fmt(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def table(phase, *, pair=False):
    lines = ["| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, arm in phase["arms"].items():
        pairs = arm.get("within_pair_menu_control") if pair else arm["matched_control"]
        if pair and pairs is None:
            continue
        outcome = "/".join(map(str, pairs["wins_ties_losses"])) if pairs and pairs["matched_valid_pairs"] else "—"
        peak = arm["peak_tree_working_set_bytes"]
        lines.append(f"| {name} | {arm['admissible']}/{arm['runs']} | {arm['kits']} | {fmt(arm['wa_m2'],6)} | {outcome} | "
                     f"{fmt(arm['first_gain_median_s'])} | {fmt(arm['last_gain_median_s'])} | {fmt(arm['wall_median_s'])} | "
                     f"{fmt(arm['cpu_median_s'])} | {fmt(peak / 2**20 if peak else None,1)} |")
    return "\n".join(lines)


def native_table(phase):
    lines = ["| Cấu hình | Lượt có receipt | Process native (s) | Adapter ghi nhận (s) | Verify nội bộ (s) | Số lượt proposal nhiều bộ hơn đầu ra | Snapshot phục hồi |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for arm, result in phase["arms"].items():
        row = result.get("native")
        if row is not None:
            missed = row["proposed_kits"].get("runs_with_proposal_above_committed")
            lines.append(f"| {arm} | {row['runs_with_native_receipts']} | {fmt(row['native_median_wall_s'])} | "
                         f"{fmt(row['adapter_median_wall_s_reported'])} | {fmt(row['internal_verify_median_wall_s_reported'])} | "
                         f"{missed if missed is not None else '—'} | {row['recovered_pre_timeout_snapshots']} |")
    return "\n".join(lines)


def profile_table(phase):
    lines = ["| Cấu hình | Lượt có profile | Search worker (s) | Dựng layout (s) | Opportunity lookahead (s) | Verification drain (s) |",
             "|---|---:|---:|---:|---:|---:|"]
    keys = ("worker-phases/engine_search", "d6-search-phases/layout_build",
            "d6-search-phases/opportunity_lookahead", "parent-action-phases/verification_drain")
    for arm, result in phase["arms"].items():
        profile = result["profile"]
        times = profile["median_wall_s_per_receipt"]
        summary = " | ".join(fmt(times.get(key)) for key in keys)
        lines.append(f"| {arm} | {profile['profiled_runs']} | {summary} |")
    return "\n".join(lines)


def gap_table(rows):
    lines = ["| Cấu hình | Lượt hợp lệ | Lượt chạm cận có chứng nhận | Tổng thiếu bộ so với cận | Tổng thiếu bộ so với BKS-120s |",
             "|---|---:|---:|---:|---:|"]
    for arm, values in rows.items():
        bks = values["gap_to_BKS_120s"]["sum_gap_kits"]
        lines.append(f"| {arm} | {values['valid_runs']} | {values['runs_at_certified_upper']} | "
                     f"{values['sum_gap_to_certified_upper']} | {bks if bks is not None else '—'} |")
    return "\n".join(lines)


def decision(phase):
    rows = [(name, row) for name, row in phase["arms"].items()
            if not name.startswith("external-") and row["admissible"] == row["runs"]]

    def key(pair):
        name, row = pair
        quality = row["quality_over_time"]
        checkpoints = quality["total_verified_kits"]
        earlier = tuple(-checkpoints[t] for t in sorted(checkpoints, key=float, reverse=True))
        return Fraction(row["exact_wa_upper_mm2"]), -quality["reconciled_runs"], earlier, row["wall_median_s"], name

    return min(rows, key=key) if rows else (None, None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", type=Path)
    args = cli.parse_args()
    stage = args.stage.resolve()
    summary = read(stage / "campaign-aggregate.json")
    phases, model, bks = tuple(summary[key] for key in ("phases", "model", "bks"))
    freeze = read(stage / "holdout-freeze.json")
    log = (stage / "serial-v05.stdout").read_text(encoding="utf-8", errors="replace")
    tests = re.search(r"\b(\d+ passed(?:, \d+ skipped)?)\b", log)
    if not tests:
        raise ValueError("test suite summary missing")
    total = sum(p["runs"] for p in phases.values())
    valid = sum(p["admissible"] for p in phases.values())
    diagnostic = {"orp-bound-replay", "supported-policy-replay"}
    exploration = [phase for name, phase in phases.items() if not name.startswith("holdout-") and name not in diagnostic]
    validation = [phase for name, phase in phases.items() if name.startswith("holdout-")]
    chosen, held_result = decision(phases["holdout-120"])
    held_runtime = None if held_result is None else held_result["wall_median_s"]
    tail = {} if held_result is None else held_result.get("runtime_tail", {})
    ladder = phases["packing-quota-ladder-120"]["arms"]["external-packing-ladder"]
    paired = ladder["matched_control"]
    ladder_result = (f"PackingSolver theo quota đạt {ladder['kits']} bộ, WA {fmt(ladder['wa_m2'],6)} m² và "
                     f"thắng/hòa/thua {'/'.join(map(str, paired['wins_ties_losses']))} trước v0.4 warm. "
                     "Đây là đối chứng cho bài toán complete-kit trên tấm cố định với lịch quota và chi phí xác minh nằm trong ngân sách. "
                     "Track này cần một đợt khóa và kiểm chứng độc lập riêng trước khi dùng để thay cấu hình đã kiểm chứng.")
    orp = phases["orp-bound-replay"]["arms"]
    ordinary_orp = orp["d6-ils-current"]["wall_median_s"]
    certified_orp = orp["d6-ils-certified"]["wall_median_s"]
    chosen_argv = ""
    if chosen is not None:
        selected = next(arm for arm in freeze["arms"] if arm["id"] == chosen)
        if chosen == "v04-ils-warm":
            chosen_argv = "--engine D6 --anytime --policy E0 --d6-variant ils --sharing own --action-seconds 7.5"
        else:
            argv = selected["argv"]
            start = argv.index("--anytime")
            chosen_argv = " ".join(argv[start:])
            for flag, replacement in (("--d2-path", "<PackingSolver>"), ("--d3-path", "<Spyrrow Python>"),
                                      ("--policy-model", "<mô hình nội bộ đã khóa>")):
                if flag in argv:
                    position = argv.index(flag)
                    chosen_argv = chosen_argv.replace(argv[position + 1], replacement)

    parts = ["# AdaGraph-Nest v0.5 — Result-First Competitive Optimization\n",
             "Sàng lọc và kiểm chứng dùng ngân sách ngoài thống nhất, cùng input và seed trong từng cặp. "
             "Điểm WA và số bộ lấy từ lần recheck độc lập trên đúng byte đầu ra. Tất cả giới hạn hình học và chứng minh được diễn giải trong mô hình tham chiếu R0.7.",
             f"Checkpoint v0.4 công khai `f089c4f`, implementation `177379f` và holdout `39fde17` được giữ lại. "
             f"Commit tích hợp dùng cho holdout v0.5 là `{freeze['code_commit']}`. Kiểm thử ghi nhận `{tests.group(1)}`. "
             f"Có {valid}/{total} lượt đạt đồng thời yêu cầu verifier, deadline và cleanup trong các phase v0.5. "
             "Nghiệm rỗng hợp lệ được tính trong tỷ lệ này và mang điểm 0 bộ. Tổng WA trong bảng gồm các lượt hợp lệ. "
             "Thắng/hòa/thua chỉ tính các cặp có hai đầu ra hợp lệ. Thời điểm gain đầu và cuối lấy trung vị trên các lượt có gain đã xác minh.",
             f"Exploratory performance gồm {sum(p['runs'] for p in exploration)} lượt sàng lọc và đối chứng development, "
             "cùng các replay chẩn đoán có mục đích riêng. "
             f"Validated performance trong chiến dịch gồm {sum(p['runs'] for p in validation)} lượt khóa cấu hình và đo trên holdout mới. "
             "Đơn vị diễn giải khả năng tổng quát hóa là job hoặc family.",
             "## Checkpoint triển khai\n",
             "| Hướng | Nhánh triển khai local | Checkpoint |\n"
             "|---|---|---|\n"
             "| S7 đối chứng | impl/v05-s7-external | d509213 |\n"
             "| S7 cận và BKS | impl/v05-s7-bounds-bks | b2645cd |\n"
             "| S7 dữ liệu | impl/v05-s7-data | 9458a64 |\n"
             "| S8 chẩn đoán | impl/v05-s8-bottleneck | b5405d9 |\n"
             "| S9 continuous | impl/v05-s9-opportunity | af4df71 |\n"
             "| S10 policy | impl/v05-s10-action-policy | 511413f |\n"
             f"| S11 đo và khóa cấu hình | impl/v05-integration | {freeze['code_commit']} |",
             "## S7 · Đối chứng quốc tế và dữ liệu\n",
             "Đường chạy PackingSolver trực tiếp có một track kiểm tra quota chính xác và một track knapsack ưu tiên giá trị diện tích. "
             "Sparrow nguyên bản và Spyrrow giải strip packing. Bố cục được cắt theo tấm và lọc theo quota trước khi chấm complete-kit. "
             "Sparrow bootstrap thực hiện các đích nhỏ ban đầu rồi cấp thời gian cho strip còn lại. "
             "Shadoks thử nhánh Python chỉ tịnh tiến của upstream và được báo cáo riêng theo miền dịch chuyển. [PackingSolver](https://fontanf.github.io/packingsolver/irregular.html) · [Sparrow](https://github.com/JeroenGar/sparrow/tree/v0.3.0) · [Shadoks](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SoCG.2024.84)",
             "Khảo sát NFP, ILS và guided local search xác định các hướng sinh contact pose và đổi vị trí khi xung đột kéo dài. "
             "Libnest2D là thư viện NFP có giấy phép LGPL-3.0. ILS phi tuyến và guided local search đã được đánh giá cho strip packing. "
             "GeoNest dùng hốc trống và blocker để chọn neighborhood, trên knapsack trong vật chứa tròn. Những kết quả đã công bố này nằm ngoài các bảng complete-kit ghép cặp. "
             "[Libnest2D](https://github.com/tamasmeszaros/libnest2d) · [ILS phi tuyến](https://doi.org/10.1016/j.disopt.2009.04.002) · "
             "[Guided local search](https://doi.org/10.1111/j.1475-3995.2009.00707.x) · [GeoNest](https://arxiv.org/abs/2609.38863)",
             "Đã phân tích đủ 1.000 input huấn luyện chính thức và tính cận diện tích bằng số học có hướng. "
             "Census theo diện tích, số loại, số mảnh, circle/polygon, độ phức tạp và độ lõm là dữ liệu development. "
             f"Thử nghiệm hiệu năng v0.5 đã đo {summary['unique_cases_measured'].get('official_training',0)} input chính thức riêng biệt trong các mẫu phân tầng, "
             f"{summary['unique_cases_measured'].get('external_development',0)} input development ngoài và {summary['unique_cases_measured'].get('new_holdout',0)} input holdout mới. "
             "Các job từ cùng nguồn được nhóm lại trong đánh giá. Tập Tetrinest, Skylark và ORP đã quan sát được dùng làm dữ liệu đối chứng hoặc chẩn đoán lịch sử.",
             "Repository của bộ training mô tả quota, góc xoay và khoảng cách hình học. Gói công bố chỉ dùng metadata và kết quả tổng hợp của bộ này. "
             "Bảng tương thích checker chính thức và quyền dùng backend trong môi trường chấm cần xác nhận từ ban tổ chức. [Tài liệu bộ training](https://github.com/miqua2308/ITHackathon)",
             "### So sánh ghép cặp 120 giây trên development\n", table(phases["competitive-120"]),
             native_table(phases["competitive-120"]),
             "Đối chứng bổ sung PackingSolver tăng quota trên tấm cố định, dùng cùng ba input và seed. "
             "Mỗi lần gọi native giải trực tiếp một đích complete-kit. Quy trình này được khóa trước holdout và không tham gia chọn arm.",
             table(phases["packing-quota-ladder-120"]), native_table(phases["packing-quota-ladder-120"]),
             ladder_result,
             "### Chạy lại đối chứng native ở 14 giây\n", table(phases["native-replay"]),
             "Lượt nguyên thủy ở 14 giây vẫn có ledger riêng. Khi PackingSolver bị dừng trong lúc ghi đè, chứng thư có thể bị cắt. "
             "Lượt native-replay giữ snapshot JSON hoàn chỉnh gần nhất và điều chỉnh thời gian cho khởi tạo Spyrrow. "
             "Mỗi snapshot phục hồi vẫn phải qua recheck. Bảng thời gian ghi trung vị tại các điểm đo có receipt. "
             "Cột proposal cho biết số lượt có dự kiến nhiều bộ hơn output cuối đã được xác minh.", native_table(phases["native-replay"]),
             "Màn đầu ghi một lỗi thoát ở worker D3 trong lát cuối. Outer Job Object đã xác nhận thu hồi process. "
             "Bản tích hợp bỏ qua dispatch native khi ngân sách không đủ cho một giây tìm kiếm cùng khởi tạo và thu hồi. "
             "Suite kiểm tra riêng trường hợp skip và trường hợp một child đã chạy rồi bị thu hồi đúng hạn.",
             "### Quota cố định và track chỉ tịnh tiến\n", table(phases["fixed-feasibility"]), table(phases["restricted-translational"]),
             "Feasibility đích 2 dùng cùng quota để làm rõ chi phí adapter và kiểm tra biên. "
             "Spyrrow trực tiếp và D3 tích hợp có lịch tìm và cách cắt strip khác nhau. Kết quả giúp định vị vấn đề trên đường chạy end-to-end. "
             "Kết quả Shadoks có phạm vi nhánh Python dịch chuyển. Nhánh ILP CPLEX được đề cập trong bài báo nằm ngoài track này.",
             "### BKS và cận\n",
             f"Chỉ mục BKS tham chiếu {bks['capsules']} capsule đã kiểm tra lại trên {bks['problems']} input đã đo, trong đó {bks['proven_optimal']} input có chứng minh tối ưu trong mô hình cục bộ. "
             "BKS-120s, BKS-long và chứng nhận tối ưu lưu theo các tier riêng. Nghiệm và bằng chứng theo từng input chỉ dùng cho nghiên cứu. "
             "Mục tiêu tối ưu toàn cục cần nghiệm đã xác minh chạm cận có chứng nhận. Cận từ candidate pool có phạm vi hữu hạn theo revision và miền ứng viên.",
             "### Lượt BKS-long ngoài ngân sách thi\n", table(phases["bks-long"]),
             "## S8 · Chẩn đoán nút thắt\n",
             "ORP có 4 bộ đã xác minh. Cận diện tích 5 được siết xuống 4 bằng chiếu tâm các đĩa cùng bán kính trong tấm. "
             "Đích 5 vì vậy bị loại trong mô hình R0.7. Skylark cần thêm chứng cứ về khả năng đạt đích 5. "
             "Cơ chế S8 phân tích sức chứa quota, các cắt min-cut, thành phần liên thông mạnh của mạng dư và khả năng giải phóng blocker theo source đã xác minh. "
             "Script replay ghi riêng sinh ứng viên, dựng graph, chẩn đoán, tìm kiếm D4/D5 và verifier. Các lần dựng hết hạn được chạy lại với mẫu phân tầng tối đa 80 ứng viên "
             "trên cùng nguồn và đích. Phạm vi bằng chứng của pool nhỏ được giữ riêng. Handoff chỉ dùng chẩn đoán liên kết với đúng byte nguồn và đích."]
    parts.extend(["### ORP đã quan sát · Ablation cận 120 giây\n",
                  "Hai arm giữ nguyên code, seed, lát tìm kiếm, sharing và ngân sách ngoài. Arm certified bật cận chiếu đĩa. "
                  f"Wall trung vị đo được là {fmt(ordinary_orp)} giây với cận cũ và {fmt(certified_orp)} giây với cận chiếu. "
                  "Lượt replay này diễn ra ngoài quá trình chọn cấu hình và ngoài holdout mới.", table(phases["orp-bound-replay"])])

    studies = []
    for path in sorted((stage / "diagnosis").glob("study-*.json")):
        if not path.name.endswith(".candidate.json"):
            studies.append(read(path))
    if studies:
        parts.append("| Replay | Trạng thái | Đích | Cận | Pool | Dựng (s) | Chẩn đoán (s) | Kết luận hữu hạn | D4/D5 |\n"
                     "|---:|---|---:|---:|---:|---:|---:|---|---|\n" + "\n".join(
                         f"| {i} | {row['status']} | {row.get('target','—')} | {row.get('upper','—')} | {row.get('pool_size','—')} | "
                         f"{fmt(row.get('build_seconds'))} | {fmt(row.get('diagnosis_seconds'))} | "
                         f"{row.get('diagnosis',{}).get('reason','—')} | "
                         f"{' / '.join(x['status'] for x in row.get('outcomes', {}).values()) or '—'} |"
                         for i, row in enumerate(studies, 1)))

    parts += ["## S9 · Ablation cơ chế D6\n", table(phases["mechanisms"]),
              "Bốn biến thể lần lượt thử bảo toàn cơ hội đặt mảnh, ưu tiên blocker từ xung đột proxy, restart theo trạng thái và tổ hợp. "
              "Các probe cơ hội là hộp ứng viên lấy mẫu, được dùng để xếp thứ tự thao tác. Probe xét tối đa bốn mảnh thiếu và chỉ chạy khi layout có tối đa 128 pose. "
              "Các lượt lớn vượt ngưỡng này không tạo bằng chứng trực tiếp về lookahead. Tính hợp lệ vẫn dựa vào hình học đầy đủ ở bước kiểm tra. "
              "Màn thứ hai dùng các input mới xếp theo cận diện tích và độ lõm, có bật profiler cho tất cả arm.",
              table(phases["official-geometry-profile"]),
              "Các thời lượng sau là trung vị theo receipt. Search worker bao gồm các phần con của D6.",
              profile_table(phases["official-geometry-profile"]),
              "## S10 · Điều phối thích nghi\n",
              "E2 ghi xác suất chọn trên menu hợp lệ, variant, source, thời gian thực tế, gain và censoring. "
              "Mô hình offline học hazard trên các nhóm development tách cohort hiệu chuẩn. "
              "E4 cập nhật tham số có chặn trong invocation và reset khi bắt đầu input khác. "
              "Menu hai variant dùng cùng target, source và slice giữa các lựa chọn. Menu rộng giữ đối chứng cố định và rule-based cùng ngân sách.",
              "D6 chiếm phần lớn lượt chọn trong trace của menu rộng. Đợt thu thập bổ sung khóa engine D1, D2 hoặc D3 để tăng exposure trên development. "
              "Các trace bổ sung nằm ngoài artifact E3/E4 đã khóa.", table(phases["sparse-action-collection"]),
              table(phases["policies"]), "### So cặp riêng trong menu chỉ đổi variant\n", table(phases["policies"], pair=True),
              "Lượt bổ sung khóa trước holdout dùng lát 1,75 giây, nơi cả ILS và guided có support huấn luyện cho đích tăng một bộ ở chế độ cold và warm cùng engine. "
              "Lượt này khảo sát development và đứng ngoài quá trình chọn arm để kiểm chứng.", table(phases["supported-policy-replay"])]
    if model["state"] == "frozen":
        parts.append(f"Artifact offline `{model['format']}` có SHA-256 `{model['artifact_sha256']}`. "
                     "Các kết quả hiệu chuẩn, số action có support và fallback được ghi trong aggregate công khai. "
                     "Một policy được gắn E3 hoặc E4 có thể dùng E1 trong các dispatch thiếu support của menu.")
        before = model["metrics"]["calibration_metrics"]["before"]["mean_survival_negative_log_likelihood"]
        after = model["metrics"]["calibration_metrics"]["after"]["mean_survival_negative_log_likelihood"]
        parts.append(f"Trên cohort dùng để hiệu chuẩn, NLL survival trước và sau hiệu chỉnh lần lượt là {fmt(before,4)} và {fmt(after,4)}. "
                     "Bảng mốc thời gian chỉ dùng nhãn còn quan sát được ở những action có support. Đây là chẩn đoán trên cohort hiệu chuẩn.")
        parts.append("| Mốc (s) | Quan sát có support | Gain | Xác suất dự báo trung bình | Brier trên nhãn quan sát |\n"
                     "|---:|---:|---:|---:|---:|\n" + "\n".join(
                         f"| {horizon} | {row['observed_and_supported']} | {row['observed_gains']} | "
                         f"{fmt(row['mean_predicted_probability'],4)} | {fmt(row['brier_observable_only'],4)} |"
                         for horizon, row in model["common_horizon_observations"].items()))
    else:
        parts.append("Lượt fit hiện tại chưa tạo artifact drive được E3/E4. Các arm E0–E2 cung cấp điểm và trace cho vòng thu thập kế tiếp.")
    learned_arms = phases["policies"]["arms"] | phases["supported-policy-replay"]["arms"]
    for arm, info in learned_arms.items():
        if arm.startswith(("E3-", "E4-")):
            actions = info.get("actions", {})
            outcomes = actions.get("outcome", {})
            scored, fallback = outcomes.get("learned_score_used", 0), outcomes.get("learned_fallback", 0)
            fraction = 100 * fallback / (scored + fallback) if scored + fallback else None
            parts.append(f"- {arm} dùng điểm học cho {scored} dispatch, fallback {fallback} dispatch ({fmt(fraction,1)}%). "
                         f"Trung vị thời gian tính quyết định {fmt(actions.get('inference_median_s'),6)} giây.")
    parts += ["## S11 · Frozen validation\n",
              f"Khóa trước khi chạy với SHA-256 `{digest(stage / 'holdout-freeze.json')}`. "
              "Hai nguồn độc lập là giá đỡ cột sắc ký và ghế CNC Regaliz. "
              "Hồ sơ tập ghi mức độc lập theo job và family. Thắng/hòa/thua ghép theo ca và seed. Aggregate báo cáo chênh lệch WA "
              "theo nhóm và độ nhạy khi bỏ từng nhóm. Với hai nhóm, các khoảng độ nhạy này chỉ có giá trị mô tả.",
              "### 30 giây\n", table(phases["holdout-30"]), "### 120 giây\n", table(phases["holdout-120"]),
              "Ở đối chứng native, số bộ và WA là điểm của cả đường chạy, gồm backend, projection, deadline và xác minh. "
              "Receipt tách timeout native khỏi lỗi projection để định vị từng fallback.", native_table(phases["holdout-120"]),
              "Cận và BKS dưới đây có phạm vi R0.7. BKS có thể bao gồm nghiệm từ arm hoặc seed khác trong cùng cohort.",
              gap_table(summary["scoped_gaps"]["holdout-120"]),
              f"Cấu hình dự thi sơ bộ trong nhóm AdaGraph là `{chosen or 'chưa xác định'}`. Tiêu chí chọn yêu cầu mọi lượt 120 giây hợp lệ, "
              "ưu tiên tổng WA thấp. Khi WA bằng nhau, xét chuỗi gain ghép cặp theo các mốc 120, 90, 60, 30, 20, 10, 5 và 2 giây, "
              "rồi xét wall time trung vị. "
              f"Wall trung vị của cấu hình này là {fmt(held_runtime)} giây. Đây là lựa chọn trên hai nhóm holdout mới với hai seed. "
              "Phạm vi chứng cứ phù hợp với so sánh có kiểm soát trên cohort này. Cần thêm job độc lập để ước lượng khả năng tổng quát hóa rộng.",
              f"Holdout 120 giây của cấu hình đề xuất còn tối thiểu {fmt(tail.get('min_outer_finish_slack_seconds'))} giây trước deadline ngoài. "
              f"Có {tail.get('verification_drain_samples',0)} mẫu drain, p95 {fmt(tail.get('verification_drain_p95_seconds'))} giây "
              f"và cực đại {fmt(tail.get('verification_drain_max_seconds'))} giây. Các mẫu này mô tả tail quan sát được trên cohort đã chạy.",
              f"```text\n{chosen_argv}\n```" if chosen_argv else "",
              "## Việc mở cho v0.6\n",
              "Kiểm chứng PackingSolver theo quota trên job chưa quan sát, đối chiếu giới hạn deadline khi đưa vào đường chạy dự thi và thử kết hợp với D6. "
              "Mở rộng số job gần miền thi với 120 giây, thử thêm đường native có thể xuất incumbent giữa chừng, và phân tích chênh lệch theo loại hình học. "
              "Trên các ca còn gap như Skylark, tách giá trị của thêm ứng viên, nhả blocker và đổi nguồn bằng replay. "
              "Một thử nghiệm tiếp theo có thể lưu các bố cục đồng điểm bằng admission riêng để đo cơ hội hình học của chúng. "
              "Tăng support của những quyết định có thể tạo thêm kit, rồi kiểm tra giá trị bổ sung của E4 trên cùng menu. "
              "Đối chiếu backend dùng cho nộp thi và phép chấm với môi trường chính thức khi có quyền truy cập.",
              "[Hướng dẫn tái lập](PUBLIC_REPRODUCE.md)"]
    (stage / "REPORT_VI.md").write_text("\n\n".join(part.rstrip() for part in parts if part.strip()) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
