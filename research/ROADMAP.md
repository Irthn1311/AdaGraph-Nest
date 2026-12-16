# Research roadmap
P0: official JSON adapter, independent geometry validation, checker parity.
P1: reference greedy solver, complete-set rollback, reproducible benchmark.
P2: strong external baseline (Sparrow/Jagua evaluation), equal-budget portfolio and routing.
P3: repeated geometric patterns and set-aware joint blocker repair.
P4: contextual bandit, optional graph learning after measurable signal.
P5: performance optimization and official submission adapter.

Current implementation is a polygon-only reference prototype with discrete angles and a two-arm static portfolio. It is not a strong baseline, trained router, or official submission. No benchmark claims yet. Official dataset README and set_000000.json were inspected; circle schema and output contract remain unverified. The 120-second hard limit requires process-level watchdog and validation reserve before submission. External licenses must be reviewed before vendoring.
