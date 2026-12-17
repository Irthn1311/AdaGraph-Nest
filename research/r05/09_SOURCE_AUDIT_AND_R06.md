# 09 — Audit nguồn, quyết định R0.5 và nhiệm vụ phản biện R0.6

## 1. Source map: kế thừa không đồng nghĩa hoàn toàn mới
R0.5 inherits R0.1–R0.4 and Astra feedback. R0.3 register includes 33 sources with documented scope. The preserved copy is SOURCE_CONTEXT/R03_SOURCE_REGISTER.md; scopes M/A/D/T/X not upgraded merely by architecture use. R0.5 new targeted documentation checks only, not a general new survey. Refer to original DOI/URLs for research.
| Mechanism | Prior knowledge and scope | AdaGraph-Nest design adaptation (not claim originality) |
|---|---|---|
| Group quota | S01 group knapsack, task statement | fixed kq_i; variable integer max kits finite pool |
| NFP/contact, construction | S05, S06, earlier literature | type deficit opportunities, canonical candidates |
| Geometry filters | S16–S19 (see actual registry), S22–S24 | scoped exact/unknown, independent final fit, cell bounds |
| Dotted board/clique/forward check | S07–S10, S28 | finite candidate conflict + quota, lazy constraints |
| Flow/matching/Regin | S29,S32,S33 | clique-slot type quotas, deficiency, force-support test |
| Local/ejection | S26, S27 (limited abstract scope), generic LNS | release/admission counts, explicit reinsert branch |
| Strip/global | earlier R0.2/audit, below upstream docs | direct fixed target, solver-specific wall correction, strip crop/import |
| Continuous optimization | R0.3 D, S13/S18/S23 | weighted violation and fixed-angle directional separation option |
| Adaptive portfolio | S20,S21,S30,S31 | observed state, gain-to-time, hazard and censoring |
| HPC | S18,S19,S22,S24 | safe parity, lazy caches, output-sensitive candidates |
No claim that flow relaxation, matching support, NFP, guided local search, pattern packing or portfolios originated here. Contributions for contest may be integration, target-specific adaptations, correctness, quality and product; evidence required, not novelty gate. Review with strongest alternative and reuse if stronger.

## 2. R0.5 targeted checks on 17-12-2026
| R5 source | Direct source | Observed scope |
|---|---|---|
| D01 PackingSolver irregular manual | https://fontanf.github.io/packingsolver/irregular.html | explicitly lists feasibility, concave polygons/circles, continuous angles, separate item/item and item/bin margins; examples show rotation range, spacing field, bin margin field. Docs not actual binary audit. |
| D02 PackingSolver repository | https://github.com/fontanf/packingsolver | objective table and shape capabilities; actual commit/license/availability on PC not pinned. |
| D03 Sparrow | https://github.com/JeroenGar/sparrow | README strip heuristic, exploration/compression, warm start CLI, seed/time/workers, separation input format for described release. No performance claim. |
| D04 Jagua releases | https://github.com/JeroenGar/jagua-rs/releases | notes migration rotation representation and separation applied to item/container import; cannot infer exact effective margin without code/fixtures. |
| D05 Gardeyn et al. | https://arxiv.org/abs/2508.08341 ; https://doi.org/10.1287/ijoc.2024.1025 | abstract and manuscript entry: decouple geometry from optimization, CDE jagua-rs. Methods already in survey S18; not new full paper read. |
| D06 Brunn–Minkowski theorem | https://www.weizmann.ac.il/math/klartag/sites/math.klartag/files/uploads/lecture2_151025.pdf , Theorem 2.2 | classical inequality for nonempty measurable/Borel sets; for our compact polygons/disks in dimension 2, sqrt(area(S⊕D_r))≥sqrt(area(S))+sqrt(πr²). Both solid compact, sum compact. No empirical bound claim. |
The proof in 01 uses geometric packing r=(g−ε)/2 and theorem on nonconvex sets. Need rigor that expanded solid interiors are disjoint (r>0 and distance≥2r; overlap of positive area at equality absent for these compact polygon/disk offsets; to avoid equality technical issues choose r strictly smaller than (g−ε)/2 with exact conservative rounding, then expanded sets disjoint entirely). Upper area container exact formula for rectangle offset and conservative arithmetic. Use strict r if needed to simplify proof. Added candidate BM bound mathematical derivation not "new algorithm", usefulness unmeasured.
Official organizer files from provided R0.3 context: problem statement 02 (coordinates, best-fit, epsilon, no test identity/network, score), competition rules (AI use and third-party, registration and fresh final repo), registration form. Actual judge checker and timing protocol not retrieved/run in this stage. Check BTC ambiguities: invalid set drop vs invalid test WA=LW, runner format, hardware threads, external full solver and final feature/provenance.

## 3. Historical evidence and how it informs design
P0/P1 12 reused inputs, P0 greedy 184, portfolio193; P1 hybrid 208, graph209, extra Sparrow209; graph/extra WA different, mismatch elapsed, 1 win/10 ties/1 loss, sign reverses absent 017. Both single/joint 13 on 017; single can release multiple blockers. Raw b hindsight fill-time concentration cannot feed policy. No official checker/heldout parity. P1 adapter source inspected: spyrrow 0.10.0 noted bundled Sparrow 0.3.0, gap/wall constants with shift, conservative outer circle polygons; provisional CLI adapter explicitly not executed as actual binary. Design generalizes margins and mandates validation. Do not adopt constants or claim new backend parity. No new solver run, training, benchmark, official score, CI or PC performance result R0.5.

## 4. Revisit initial design + decisions
- R0.1 motive global backbone preserved D2/D3, pattern B, graph C, repair D4/D5, compaction D3/D6, learned policy E0–E4, F HPC. R0.2/3 deficit-conditioned repair, six axes, alternative profiles X1–X5 retained.
- R0.4 ADRs 01–18 unchanged intent. Clarification: max-flow partial value <D isn't certificate unless proved maximal/cut witness; search policy stricter than judge narrows certificate. Geometry verifier fit exact reconstructed solids; don't use raw vertices for gaps.
- R5 decision A: exact target k copies is principal direct formulation; alternative grouped finite model; native knapsack surrogate only.
- R5 decision B: candidate C-space, sampled contacts and adaptive pose cells; no forced grid. Motifs breakable; optional repeated lattice proof.
- R5 decision C: direct backend docs make modern PackingSolver a high-priority candidate; Sparrow/Jagua provide independent strip/geometry route. Not chosen winner, engine eligibility must be checked.
- R5 decision D: maxflow/clique support and finite exact scope, simple controls preserved; no necessity for graph everywhere. 1D crop formalized; continuous optimizer remains competitor and hybrid rather than compulsory.
- R5 decision E: policy hazard model is optional learned path with censor, basic rule and fixed portfolio are controls, runtime independent safety. No default GPU/LLM.
- R5 decision F: no language or configuration locked; no arbitrary scope cuts. PC performance evidence essential; fast parallel AI coding after review.
- User's six principles retained in SOURCE_CONTEXT. Not-run != fail; new strong comparator may become core. Keep registration parallel.

## 5. R0.6 independent reviewer brief
Reviewer must receive R0.5 plus R0.4 and relevant R0.3 sources/evidence, organizer docs (or accessible links). Ask reviewer to independently:
1. Read official semantics, derive objective/rigid+gap/certified upper bound; look for invalid geometry, rounding, exactness, no hidden assumption. Provide counterexample if possible.
2. Inspect each contract and algorithm pseudocode, especially original frame conversions, continuous C-space filters, clique witness and scopes, partial maxflow, ejection quotas, strip correction/crop, pattern lattice proof. Distinguish proof defect vs implementation risk vs heuristic loss.
3. Survey/select stronger alternatives relevant to given problem independently; propose reuse, not reject entire direction on novelty grounds.
4. Evaluate whether D2 direct should be first serious baseline/core and whether alternative engine architecture allows synergy. Challenge over-integration; propose different profiles, precise controls.
5. Audit policy labels/censor/resources/official objective; assess demo value and actual AI reasoning; no claim learning without data.
6. Suggest changes with severity (BLOCKER validity, HIGH architecture risk, MEDIUM evidence, LOW clarify), scope, test or proof needed, alternative design. Mark evidence level and uncertainty; do not invent experiments, deadlines/scope cuts, or claims of superiority.
7. Independently propose next implementation order using workstreams, identify which claims truly require PC/official checker, and recommend corrections. 
Reviewer independence: do not ask to agree with Sol. Allow different architecture; distinguish validated facts from design hypotheses and preserve strong comparators. This is not a review yet, no verdict or code run. Stop after R0.6 design review before production implementation until user direction.
