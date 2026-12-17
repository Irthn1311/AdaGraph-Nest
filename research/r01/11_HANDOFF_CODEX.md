# 11 — Handoff khi chuyển môi trường

## Project provenance
Repo: https://github.com/Irthn1311/AdaGraph-Nest
Base source commit đọc lại: 06ccfd0210709a90b5216961386f28aeb996e412. README nói reference prototype experimental, internal JSON và fixed heuristic arms, chưa adaptive learning. Commit P2 screening có nominal 15s và subprocess overhead, không end-to-end. Không xác nhận kết quả workflow screening trong vòng nghiên cứu này. Research docs không biến local P1 code thành remote code.

Historical handoffs (trong saved files của người dùng):
- AdaGraph-Nest_P0_Handoff_2026-12-17.zip
- AdaGraph-Nest_P1_Handoff_2026-12-17.zip
- AdaGraph-Nest_P1_Report_2026-12-17.md
P1 archive chứa historical metrics, raw proposals, geometry/test logs, manifests; source audit P0 chứa Sparrow/Jagua blob references. Đừng upload dữ liệu BTC hoặc third-party artifacts khi giấy phép chưa xác nhận. Cần kiểm ZIP, source và hashes sau khi tải trên máy.

## Instructions for next coding agent
1. Read all docs/research in order; show current facts and assumptions. Do not implement code until user approves the next engineering stage on their PC.
2. Obtain hardware/OS/toolchain and contest rule/checker. Inspect repo status, select working branch, do not overwrite existing experiments or main.
3. Inventory P0/P1 source vs current remote; write migration map and choose canonical interfaces. Preserve evidence and baseline exact configurations.
4. Establish official input/output contract, distance/no-flip/circle tests, checkpoint watchdog. No performance claims until E4; no submissions without user authorization.
5. Profile/train full dataset, family split and holdout freeze. Use 12 pilot only as historical regression. Use paired same budget and worker count.
6. Implement strong baseline, then independent feature flags for motif, target warm start, direct/single, joint neighborhoods, adaptive scheduling. No GNN/RL until justified. If library disallowed, replace external solver path with compliant engine and evaluate; rules take priority.
7. For each experiment log actual clock, validated n, WA, failures and test provenance. Stop tuning in heldout; try fresh split after revision. Maintain readable research notes and a stable runnable version.
8. Discuss with user before architectural changes that affect deadline, licensing, hardware or scientific claims. Stage work at meaningful milestones, not endless micro-commits.

## Explicit non-authorizations
This foundation does not authorize publishing final contest entry, copying third-party code/data, using remote model at evaluation, training on heldout, modifying machine settings, or declaring state-of-the-art. No new solver code changed by this research pass.

## First review agenda with user
- Do we keep C architecture as candidate while comparing A/B? 
- Confirm organizer rules and actual deadline.
- Choose target machine and deployment envelope.
- Prioritize critical full-text papers and define first baseline run.
- Choose evidence required for hackathon demo vs later academic study.
