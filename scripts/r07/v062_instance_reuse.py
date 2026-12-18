"""Measure byte-identical static-geometry encoding for the pinned native CLI."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v06_packing import _instance
from adagraph_nest.r07.v06_registry_profile import distribution
from adagraph_nest.r07.v062_packing import _InstanceEncoding


def replay(register):
    raw = register.read_bytes()
    records = json.loads(raw)["cases"]
    if len(records) != 44 or any(row["split"] != "development" for row in records):
        raise ValueError("expected the locked 44-case development register")
    current, cached, setup, sizes = [], [], [], []
    targets = (1, 3, 2, 9, 4, 7, 17, 2)
    for row in records:
        data = Path(row["input"]).read_bytes()
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("case input digest mismatch")
        problem = parse(data)
        for rep in range(3):
            start = perf_counter_ns()
            cache = _InstanceEncoding(problem)
            setup.append(perf_counter_ns() - start)
            for index, k in enumerate(targets):
                calls = (lambda: _instance(problem, k, "orthogonal"), lambda: cache.encode(k))
                outputs = [None, None]
                for arm in (range(2) if (index + rep) % 2 == 0 else reversed(range(2))):
                    start = perf_counter_ns()
                    outputs[arm] = calls[arm]()
                    (current, cached)[arm].append(perf_counter_ns() - start)
                if outputs[0] != outputs[1]:
                    raise ValueError("native input equality failed")
                sizes.append(len(outputs[0]))
    return {
        "scope": "Python encoding only; private development inputs; native process not launched",
        "register_sha256": sha256(raw).hexdigest(), "cases": len(records), "calls_per_arm": len(cached),
        "bytes_equal": len(cached), "bytes": distribution(sizes),
        "baseline_ns": distribution(current), "cached_ns": distribution(cached),
        "prepare_ns": distribution(setup), "measured_ratio": sum(current) / sum(cached),
        "measured_ratio_including_preparation": sum(current) / (sum(cached) + sum(setup)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="ascii") as stream:
        json.dump(replay(args.register), stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
