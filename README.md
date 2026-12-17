# AdaGraph-Nest v0.5

[Vietnamese campaign report](research/system-v05/REPORT_VI.md) · [Reproduction](research/system-v05/PUBLIC_REPRODUCE.md) · [Phase evidence](research/system-v05/aggregate.json)

# AdaGraph-Nest system v0.4 evidence

[Vietnamese campaign report](research/system-v04/REPORT_VI.md) ? [Run reproduction](research/system-v04/PUBLIC_REPRODUCE.md) ? [Frozen holdout](research/system-v04/holdout-freeze.json)

# AdaGraph-Nest

Set-Aware Adaptive Graph-Guided Search for Irregular 2D Nesting.

Research and engineering project for IT Hackathon 2026.

Objective: maximize complete garment sets on a fixed sheet under geometric clearance and runtime constraints. This repository is experimental; no performance or novelty claims have been validated.

## Development

- Geometry and independent validation
- Set-aware baseline and adaptive solver routing
- Repeated geometric patterns and graph-guided repair
- Equal-budget benchmark and ablation studies

Official dataset: https://github.com/miqua2308/ITHackathon

External solver integration and official checker compatibility remain to be verified.

## Run the reference prototype

```bash
pip install -e '.[test]'
pytest
python -m adagraph_nest input.json --seconds 10 --output layout.json
```

The output is an internal experimental format, not the official submission schema. The portfolio uses two fixed heuristic arms; it is not yet adaptive learning.

## Research archive (R0.7)

Read the [research index](research/INDEX.md) and [R0.7 implementation blueprint](research/r07/00_READ_FIRST.md) first. R0.7 defines the approved architecture, seven independent or cooperative engines, contracts, fixture plan, and PC evaluation. It is design documentation, **not a completed production implementation**. Historical P0/P1 pilots and the previous Astra reviews are preserved separately. The root source and CI are unchanged P2-era experiments; no new benchmark or official checker result is claimed. See the [registration draft](research/r07/08_S1_DRAFT_AND_COMPLIANCE.md) and [PC integration plan](research/r07/07_PC_INTEGRATION_AND_EVIDENCE.md).
