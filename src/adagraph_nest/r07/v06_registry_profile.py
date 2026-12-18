"""Offline profiling observations for the score registry."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil, isfinite
from statistics import median

from .framing import read_bounded_file
from .problem import _unique_object


RECEIPTS = {"receipt.json", "native-receipt.json"}
JSON_LIMIT = 8 << 20
LEDGER_LIMIT = 128 << 20


def decode(raw):
    def reject_constant(value):
        raise ValueError(f"invalid JSON number {value}")

    return json.loads(raw, object_pairs_hook=_unique_object, parse_constant=reject_constant)


def object_document(raw):
    value = decode(raw)
    if type(value) is not dict:
        raise ValueError("expected a JSON object")
    return value


def records(raw):
    return [object_document(line) for line in raw.splitlines() if line.strip()]


def seconds(value):
    return value if type(value) in (int, float) and isfinite(value) and value >= 0 else None


def distribution(values):
    values = sorted(values)
    if not values:
        return {"samples": 0, "median": None, "p95": None, "max": None}
    return {
        "samples": len(values), "median": median(values),
        "p95": values[ceil(0.95 * len(values)) - 1], "max": values[-1],
    }


def observe(run_dir, row):
    """Read profiling and fallback evidence from the final attempt only."""
    metrics, counts, outcomes, fallbacks = defaultdict(list), Counter(), Counter(), Counter()
    hashes, errors = {}, {}
    phase_files, native_files = 0, 0
    work = run_dir / "work"
    paths = sorted(path for path in work.rglob("*.json") if
                   path.name.endswith("-phases.json") or path.name in RECEIPTS)
    # External verification in the harness is in a sibling directory of work.
    paths.extend(sorted((run_dir / "verify-0001").glob("*-phases.json")))
    for path in paths:
        name = path.relative_to(run_dir).as_posix()
        try:
            if not path.resolve().is_relative_to(run_dir):
                raise ValueError("profiling path leaves run directory")
            raw = read_bounded_file(path, JSON_LIMIT)
            hashes[name] = sha256(raw).hexdigest()
            doc = object_document(raw)
            if path.name in RECEIPTS:
                declared = doc.get("problem_digest")
                if declared is not None and declared != row["problem_digest"]:
                    raise ValueError("receipt problem digest mismatch")
                _native(doc, metrics, outcomes, fallbacks)
                native_files += 1
            else:
                doc_metrics, doc_counts = _phases(doc, path.stem)
                for key, value in doc_metrics:
                    metrics[key].append(value)
                counts.update(doc_counts)
                phase_files += 1
        except (OSError, ValueError, TypeError, ArithmeticError) as exc:
            errors[name] = str(exc)

    timeline = run_dir / "timeline.jsonl"
    trace_expected = row.get("timeline_sha256")
    trace_status = "unavailable"
    trace_has_events = False
    if trace_expected is not None or timeline.is_file():
        try:
            if not timeline.resolve().is_relative_to(run_dir):
                raise ValueError("timeline path leaves run directory")
            raw = read_bounded_file(timeline, LEDGER_LIMIT)
            hashes[timeline.name] = sha256(raw).hexdigest()
            if hashes[timeline.name] != trace_expected:
                raise ValueError("timeline SHA-256 mismatch or missing pin")
            events = [envelope["reported"] for envelope in records(raw)]
            if any(type(event) is not dict or type(event.get("event")) is not str for event in events):
                raise ValueError("timeline contains a malformed event")
            trace_status = "truncated" if row.get("trace_truncated") else "checked"
            trace_has_events = bool(events)
            for event in events:
                _event(event, metrics, outcomes, fallbacks)
        except (OSError, KeyError, ValueError, TypeError) as exc:
            errors[timeline.name] = str(exc)
            trace_status = "unusable"
    for field in ("fallback_reason", "fallback_status", "fallback"):
        _fallback(fallbacks, "ledger", row.get(field))
    if fallbacks:
        fallback_status = "reported"
    elif errors or trace_status == "truncated":
        fallback_status = "partial_evidence"
    elif trace_has_events or native_files:
        fallback_status = "no_reported_signal"
    else:
        fallback_status = "unavailable"
    return {
        "phase_receipts": phase_files, "native_receipts": native_files, "trace_status": trace_status,
        "metrics": dict(metrics), "counters": dict(counts), "outcomes": dict(outcomes),
        "fallback_status": fallback_status, "fallback_signals": dict(fallbacks),
        "evidence_sha256": hashes, "errors": errors,
    }


def _phases(doc, stem):
    phases = doc.get("phases", doc)
    counts = doc.get("counts", {})
    if type(phases) is not dict or type(counts) is not dict:
        raise ValueError("malformed phase receipt")
    if any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("invalid profile counter")
    metrics = []
    for phase, record in phases.items():
        if type(record) is not dict or "wall_ns" not in record:
            continue
        for field in ("wall_ns", "process_cpu_ns", "cpu_ns", "calls"):
            value = record.get(field)
            if value is None:
                continue
            if type(value) is not int or value < 0:
                raise ValueError("invalid profile measurement")
            unit = field.replace("_ns", "_s")
            metrics.append((f"{stem}/{phase}/{unit}", value / 1e9 if field.endswith("_ns") else value))
    return metrics, counts


def _sample(metrics, key, value):
    value = seconds(value)
    if value is not None:
        metrics[key].append(value)


def _fallback(counts, scope, value):
    if value is True:
        value = "reported"
    if type(value) is str and value and value not in ("none", "not_used", "not_applicable", "unavailable"):
        counts[f"{scope}/{value}"] += 1


def _native(doc, metrics, outcomes, fallbacks):
    native = doc.get("native", {})
    projection = doc.get("projection", {})
    if type(native) is not dict or type(projection) is not dict:
        raise ValueError("malformed native or projection receipt")
    invocation = native.get("invocation", doc.get("native_invocation", doc.get("invocation", native or doc)))
    if type(invocation) is not dict:
        raise ValueError("malformed invocation receipt")
    certificate_checks = doc.get("certificate_checks", [])
    if type(certificate_checks) is not list or any(type(check) is not dict for check in certificate_checks):
        raise ValueError("malformed certificate checks")
    for scope, value in (("native", invocation.get("status")), ("receipt", doc.get("outcome")),
                         ("projection", projection.get("outcome", projection.get("status")))):
        if type(value) is str:
            outcomes[f"{scope}/{value}"] += 1
    start, end = map(seconds, (invocation.get("started_at"), invocation.get("finished_at")))
    if start is not None and end is not None:
        _sample(metrics, "native/process_wall_s", end - start)
    _sample(metrics, "native/process_cpu_s", invocation.get("cpu_seconds"))
    adapter = seconds(doc.get("adapter_seconds"))
    if adapter is None:
        adapter = seconds(doc.get("adapter_prepare_seconds"))
        projection_seconds = seconds(projection.get("seconds"))
        if adapter is not None and projection_seconds is not None:
            adapter += projection_seconds
    _sample(metrics, "native/adapter_reported_s", adapter)
    _sample(metrics, "native/internal_verify_s", projection.get("verification_seconds"))
    _sample(metrics, "native/proposed_kits", projection.get("proposed_kits"))
    if native.get("recovered_pre_timeout_snapshot") is True:
        _fallback(fallbacks, "native", "recovered_pre_timeout_snapshot")
    for check in certificate_checks:
        outcome = check.get("outcome")
        if type(outcome) is str:
            outcomes[f"certificate/{outcome}"] += 1
        if check.get("source") == "snapshot":
            _fallback(fallbacks, "native", "snapshot_verified" if outcome == "verified" else "snapshot_checked")
    for source in (doc, projection):
        for field in ("fallback_reason", "fallback_status", "fallback", "outcome"):
            value = source.get(field)
            if field != "outcome" or (type(value) is str and "fallback" in value.lower()):
                _fallback(fallbacks, "receipt", value)


def _event(event, metrics, outcomes, fallbacks):
    kind = event["event"]
    if kind == "dispatch":
        reason = event.get("policy_reason") or event.get("decision_reason")
        engine = event.get("engine")
        variant = event.get("executed_variant") or event.get("variant")
        if type(engine) is str:
            outcomes[f"dispatch/{engine}"] += 1
        if type(variant) is str:
            outcomes[f"variant/{variant}"] += 1
        if type(reason) is str:
            outcomes[f"policy/{reason}"] += 1
        if event.get("policy_profile") in ("E3", "E4") and event.get("model_estimate") is None:
            _fallback(fallbacks, "policy", reason or "learned_score_unavailable")
        _sample(metrics, "trace/policy_s", event.get("policy_seconds"))
    if kind == "action_outcome":
        outcome = event.get("outcome")
        if type(outcome) is str:
            outcomes[f"action/{outcome}"] += 1
        _sample(metrics, "trace/action_s", event.get("seconds"))
        _sample(metrics, "trace/verify_drain_s", event.get("verification_drain_seconds"))
    for field in ("fallback_reason", "fallback_status", "fallback"):
        _fallback(fallbacks, f"trace/{kind}", event.get(field))


def summarize(observations):
    metrics = defaultdict(list)
    run_totals = defaultdict(list)
    counters, outcomes, fallbacks, traces = Counter(), Counter(), Counter(), Counter()
    for observation in observations:
        for name, values in observation["metrics"].items():
            metrics[name].extend(values)
            if not name.startswith("trace/") and name != "native/proposed_kits":
                run_totals[name].append(sum(values))
        counters.update(observation["counters"])
        outcomes.update(observation["outcomes"])
        fallbacks.update(observation["fallback_signals"])
        traces[observation["trace_status"]] += 1
    return {
        "runs_with_phase_receipts": sum(obs["phase_receipts"] > 0 for obs in observations),
        "runs_with_native_receipts": sum(obs["native_receipts"] > 0 for obs in observations),
        "runs_with_profile_errors": sum(bool(obs["errors"]) for obs in observations),
        "runs_with_reported_fallback": sum(bool(obs["fallback_signals"]) for obs in observations),
        "trace_status": traces, "counters": counters, "outcomes": outcomes, "fallback_signals": fallbacks,
        "per_observation": {name: distribution(values) for name, values in metrics.items()},
        "per_run_sums_for_additive_fields": {name: distribution(values) for name, values in run_totals.items()},
    }
