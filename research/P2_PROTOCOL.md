# P2 screening protocol
Run the reference area-first, extent-first and static portfolio on identical instances and nominal solver budgets. Record elapsed wall time including startup and validation, complete sets, waste, and failure status. The subprocess watchdog adds five seconds of overhead allowance; this is not a contest hard deadline. Use 5 seconds for smoke screening, then 15/30/60/115 seconds for stronger baselines. Do not compare results from different machines as equal-resource evidence. Select a fixed held-out group before tuning. No official checker parity or Sparrow integration yet. Do not report superiority until equal-budget comparisons against adapted Sparrow are complete.

Run:
```sh
git clone https://github.com/miqua2308/ITHackathon.git datasets/official
pip install -e '.[test]'
pytest -q
python scripts/benchmark.py datasets/official/train --seconds 5 --limit 20 --output results/screen.csv
```
