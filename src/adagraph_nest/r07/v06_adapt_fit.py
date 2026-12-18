"""Fit a grouped, censor-audited first-gain table from serial development runs.

CLI: python -m adagraph_nest.r07.v06_adapt_fit --runs ledger.jsonl
     --groups groups.json --output model.json

The group manifest is {"version":1,"group_by":"family"|"job","groups":{...}}.
Assign groups to "train", "calibration", or "heldout". A development row has
run_id, family, job, split, verified_n (independent final score), and attempts.
An attempt has decision (Decision.as_dict()), started_at, ended_at, censored,
and commits (all strict verified improvements as {"at":...,"n":...}).
Clocks must share an origin. Fit reconciles the recorded commits with the final
score and uses the first commit per action as the reward event. Group and run
identifiers may audit provenance but never enter runtime features.
"""

import argparse
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from math import fsum, isclose
from os import replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import MappingProxyType

from .v06_adaptive import (
    Action, Context, Geometry, action_scope, count, number, outcome_at_horizon, probabilities, validate_menu,
)


_VERSION = "agn.v06.s15.v1"


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value) -> str:
    return sha256(_canonical(value)).hexdigest()


def _name(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"invalid {label}")
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _loads(raw):
    return json.loads(raw, object_pairs_hook=_unique_object)


def _sequence(value, label):
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"invalid {label}")
    return value


def _read_groups(path):
    config = _loads(Path(path).read_bytes())
    if type(config["version"]) is not int or config["version"] != 1 or config["group_by"] not in ("family", "job"):
        raise ValueError("expected a v1 family or job grouping manifest")
    groups = config["groups"]
    if not isinstance(groups, dict) or set(groups.values()) - {"train", "calibration", "heldout"}:
        raise ValueError("invalid group assignments")
    for group in groups:
        _name(group, "group")
    return config["group_by"], groups


@dataclass(frozen=True, slots=True)
class _Sample:
    family: str
    job: str
    scope: tuple
    offered_scopes: tuple[tuple, ...]
    label: int | None
    seconds: float
    censored: bool
    gain_after_horizon: bool
    no_alternative_support: bool
    selected_propensity: float


def _read_decision(data):
    features = dict(data["context"])
    if features.get("geometry") is not None:
        features["geometry"] = Geometry(**features["geometry"])
    context = Context(**features)
    raw_menu = tuple(Action(**item) for item in _sequence(data["menu"], "logged menu"))
    menu = validate_menu(raw_menu, context)
    if menu != raw_menu:
        raise ValueError("logged menu must be deduplicated")
    selected = count(data["selected_index"], "selected index")
    preferred = count(data["preferred_index"], "preferred index")
    rate = number(data["exploration_rate"], "exploration rate")
    mode = data["mode"]
    if (selected >= len(menu) or preferred >= len(menu) or rate > 1
            or mode not in ("static", "bandit", "learned", "learned-online")
            or (mode == "static" and (rate != 0 or preferred != 0))):
        raise ValueError("invalid action selection")
    expected = probabilities(len(menu), preferred, rate)
    logged = tuple(number(p, "action probability") for p in _sequence(data["action_probabilities"], "probabilities"))
    if (len(logged) != len(expected)
            or any(not isclose(a, b, abs_tol=0, rel_tol=1e-12) for a, b in zip(logged, expected))
            or expected[selected] <= 0
            or not isclose(number(data["propensity"], "propensity"), expected[selected], abs_tol=0, rel_tol=1e-12)):
        raise ValueError("invalid or inconsistent logged propensities")
    return menu, menu[selected], context, expected, expected[selected]


def _samples(row, family, job):
    incumbent = 0
    previous_end = 0.0
    previous_context = None
    for attempt in _sequence(row["attempts"], "attempts"):
        menu, action, context, mass, propensity = _read_decision(attempt["decision"])
        start = number(attempt["started_at"], "attempt start")
        end = number(attempt["ended_at"], "attempt end", minimum=start)
        if start < previous_end or context.n != incumbent:
            raise ValueError("overlap, out-of-order attempt, or stale incumbent")
        if previous_context is not None and (
            context.geometry != previous_context.geometry
            or context.memory_limit_bytes != previous_context.memory_limit_bytes
        ):
            raise ValueError("input geometry or configured memory limit changed within the run")
        previous_end = end
        previous_context = context

        first_time, first_gain = None, 0
        last_commit_at = start
        for commit in _sequence(attempt["commits"], "commits"):
            at = number(commit["at"], "commit time", minimum=last_commit_at)
            n = count(commit["n"], "committed kits", minimum=incumbent + 1)
            if at > end or n > context.upper:
                raise ValueError("commit outside attributed attempt clock or bound")
            if first_time is None:
                first_time, first_gain = at - start, n - incumbent
            incumbent, last_commit_at = n, at

        censored = attempt["censored"]
        label = outcome_at_horizon(action, gain=first_gain, seconds=end - start, censored=censored,
                                   time_to_gain=first_time)
        offered = tuple(action_scope(option, context) for option in menu)
        yield _Sample(family, job, action_scope(action, context), offered, label, end - start, censored,
                      bool(first_gain and label == 0), any(p == 0 for p in mass), propensity)
    if count(row["verified_n"], "independently verified final kits") != incumbent:
        raise ValueError("attempt commits do not reconcile with the independent final score")


def _read_runs(paths, by, groups):
    cohorts = {"train": [], "calibration": []}
    run_counts = Counter()
    digests = []
    seen = set()
    families_by_job = {}
    for path in paths:
        with Path(path).open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = _loads(line)
                    if row["split"] == "heldout":
                        run_counts["heldout_skipped"] += 1
                        continue
                    if row["split"] not in ("dev", "development"):
                        raise ValueError("only development and heldout splits are recognized")
                    run_id = _name(row["run_id"], "run_id")
                    family, job = _name(row["family"], "family"), _name(row["job"], "job")
                    role = groups[family if by == "family" else job]
                    if role == "heldout":
                        raise ValueError("development row belongs to a reserved group")
                    if run_id in seen or families_by_job.setdefault(job, family) != family:
                        raise ValueError("duplicate run or job assigned to multiple families")
                    seen.add(run_id)
                    samples = list(_samples(row, family, job))
                    cohorts[role].extend(samples)
                    run_counts[role] += 1
                    digests.append(_digest({key: row[key] for key in
                                            ("run_id", "family", "job", "split", "verified_n", "attempts")}))
                except (AttributeError, KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{path}:{line_number}: {exc}") from exc
    evidence = _digest({"group_by": by, "groups": groups, "run_digests": sorted(digests)})
    return cohorts, dict(run_counts), evidence


def _group_mean(samples, value, group_by):
    jobs = defaultdict(list)
    for sample in samples:
        jobs[sample.family, sample.job].append(value(sample))
    if group_by == "job":
        return fsum(fsum(values) / len(values) for values in jobs.values()) / len(jobs)
    families = defaultdict(list)
    for (family, _), values in jobs.items():
        families[family].append(fsum(values) / len(values))
    return fsum(fsum(values) / len(values) for values in families.values()) / len(families)


def _audit(samples):
    counts = {
        "attempts": len(samples),
        "elapsed_seconds": fsum(s.seconds for s in samples),
        "observed_at_horizon": sum(s.label is not None for s in samples),
        "gain_by_horizon": sum(s.label is not None and s.label > 0 for s in samples),
        "censored": sum(s.censored for s in samples),
        "unknown_at_horizon": sum(s.label is None for s in samples),
        "first_gain_after_horizon": sum(s.gain_after_horizon for s in samples),
        "without_full_menu_overlap": sum(s.no_alternative_support for s in samples),
        "jobs": len({s.job for s in samples}),
        "families": len({s.family for s in samples}),
        "min_selected_propensity": min((s.selected_propensity for s in samples), default=None),
    }
    return counts


def _scope_record(samples, by, min_observed, min_jobs, max_unknown_fraction):
    audit = _audit(samples)
    observed_jobs = len({s.job for s in samples if s.label is not None})
    unknown = _group_mean(samples, lambda s: s.label is None, by)
    supported = (audit["observed_at_horizon"] >= min_observed and observed_jobs >= min_jobs
                 and max(unknown, audit["unknown_at_horizon"] / len(samples)) <= max_unknown_fraction)
    # Worst-case interval for incidence with missing outcomes. The gain score
    # is the observed contribution to the lower endpoint, with no failure label
    # imputed to any missing outcome. There is no independent-censor assumption.
    p_lower = _group_mean(samples, lambda s: s.label is not None and s.label > 0, by)
    kits_lower = _group_mean(samples, lambda s: s.label or 0, by)
    return {
        **audit, "observed_jobs": observed_jobs, "supported": supported,
        "group_weighted_unknown_fraction": unknown,
        "gain_probability_interval": [p_lower, min(1.0, p_lower + unknown)],
        "first_kits_per_slice_second_lower": kits_lower / samples[0].scope[4],
    }


@dataclass(frozen=True, slots=True)
class FrozenModel:
    evidence_digest: str
    _rates: Mapping[tuple, float]

    def score(self, action: Action, context: Context) -> float | None:
        rate = self._rates.get(action_scope(action, context))
        return None if rate is None else min(rate, (context.upper - context.n) / action.slice_seconds)


def load_model(path, *, expected_evidence_digest: str | None = None) -> FrozenModel:
    envelope = _loads(Path(path).read_bytes())
    payload = envelope["payload"]
    if payload["version"] != _VERSION or envelope["model_digest"] != _digest(payload):
        raise ValueError("invalid S15 model version or digest")
    evidence = payload["evidence_digest"]
    if expected_evidence_digest is not None and evidence != expected_evidence_digest:
        raise ValueError("S15 model evidence digest differs")
    rates = {}
    for record in payload["scopes"]:
        if record["supported"] is True:
            rates[tuple(record["scope"])] = number(record["first_kits_per_slice_second_lower"], "rate")
    return FrozenModel(evidence, MappingProxyType(rates))


def _calibration(samples, table, by):
    supported = [s for s in samples if table.get(s.scope, {}).get("supported")]
    observable = [s for s in supported if s.label is not None]

    def squared_error(sample):
        interval = table[sample.scope]["gain_probability_interval"]
        # Diagnostic on observable labels only, using the conservative endpoint.
        return (interval[0] - (sample.label > 0)) ** 2

    return {
        **_audit(samples), "supported_attempts": len(supported), "supported_observed": len(observable),
        "supported_menus": sum(all(table.get(scope, {}).get("supported") for scope in s.offered_scopes)
                              for s in samples),
        "observed_brier_at_lower_endpoint": _group_mean(observable, squared_error, by) if observable else None,
    }


def fit_model(runs, groups, output, *, min_observed=3, min_jobs=2, max_unknown_fraction=0.5) -> dict:
    """Fit on train groups and audit calibration coverage without refitting."""
    count(min_observed, "minimum observed", minimum=1)
    count(min_jobs, "minimum jobs", minimum=1)
    if number(max_unknown_fraction, "maximum unknown fraction") > 1:
        raise ValueError("maximum unknown fraction exceeds one")
    paths = tuple(Path(path) for path in runs)
    destination = Path(output)
    if destination.resolve() in {path.resolve() for path in (*paths, Path(groups))}:
        raise ValueError("model output aliases an input")
    by, assignments = _read_groups(groups)
    cohorts, run_counts, evidence = _read_runs(paths, by, assignments)
    if not cohorts["train"] or not cohorts["calibration"]:
        raise ValueError("need attempted development actions in disjoint train and calibration groups")
    strata = defaultdict(list)
    for sample in cohorts["train"]:
        strata[sample.scope].append(sample)
    table = {scope: _scope_record(samples, by, min_observed, min_jobs, max_unknown_fraction)
             for scope, samples in strata.items()}
    payload = {
        "version": _VERSION, "evidence_digest": evidence, "group_by": by,
        "thresholds": {"min_observed": min_observed, "min_jobs": min_jobs,
                       "max_unknown_fraction": max_unknown_fraction},
        "runs": run_counts, "train": _audit(cohorts["train"]),
        "calibration": _calibration(cohorts["calibration"], table, by),
        "scopes": [{"scope": scope, **table[scope]} for scope in sorted(table, key=_canonical)],
    }
    envelope = {"payload": payload, "model_digest": _digest(payload)}
    temporary = None
    try:
        with NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(_canonical(envelope) + b"\n")
        replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return envelope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", action="append", required=True)
    parser.add_argument("--groups", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--min-observed", type=int, default=3)
    parser.add_argument("--min-jobs", type=int, default=2)
    parser.add_argument("--max-unknown-fraction", type=float, default=0.5)
    args = parser.parse_args()
    try:
        artifact = fit_model(args.runs, args.groups, args.output, min_observed=args.min_observed,
                             min_jobs=args.min_jobs, max_unknown_fraction=args.max_unknown_fraction)
    except (OSError, TypeError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(artifact["model_digest"])


if __name__ == "__main__":
    main()
