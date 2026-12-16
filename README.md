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
