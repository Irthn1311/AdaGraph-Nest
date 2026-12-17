"""R0.7 E3 offline learner over the benchmark harness run ledger.

The family file maps each family to train, calibration or heldout. Harness run
paths are resolved relative to each result directory so an archive can move.
The pinned model estimates a discrete bin's hazard from its actual at-risk
exposure. Within each bin the fitted rate is constant, including partial bins.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

_ENGINES = frozenset(f"D{i}" for i in range(7))
_NUMERIC = (
    "target_k", "slice_seconds", "target_gap", "n", "upper", "gap_to_bound",
    "kit_area_fraction", "piece_types", "kit_pieces", "circle_fraction",
    "vertex_count", "seconds_remaining", "elapsed_fraction", "available_source_n",
)
_REQUIRED = frozenset(("target_k", "slice_seconds", "target_gap", "n"))
_FEATURES = frozenset((*_NUMERIC, "engine", "prefer_source"))
_CLOCK_TOLERANCE = 0.001
_FORMAT = "agn.r07.e3.v1"


def _number(value, name):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite and numeric")
    return float(value)


def _object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key}")
        obj[key] = value
    return obj


def _json(raw):
    return json.loads(raw, object_pairs_hook=_object)


def _records(raw):
    for line in raw.splitlines():
        row = _json(line)
        if not isinstance(row, dict):
            raise ValueError("expected a JSON object per line")
        yield row


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _digest(value):
    return sha256(_canonical(value)).hexdigest()


def _features(values):
    if not isinstance(values, dict) or values.keys() != _FEATURES:
        raise ValueError("E3 requires the shared adaptive feature schema")
    engine, source = values["engine"], values["prefer_source"]
    if not isinstance(engine, str) or engine not in _ENGINES or type(source) is not bool:
        raise ValueError("invalid engine or source preference")
    numeric = tuple(
        None if values[key] is None and key not in _REQUIRED else _number(values[key], key)
        for key in _NUMERIC
    )
    if values["slice_seconds"] <= 0:
        raise ValueError("slice_seconds must be positive")
    return (engine, source), numeric


@dataclass(frozen=True)
class _Action:
    arm: tuple[str, bool]
    features: tuple[float | None, ...]
    seconds: float
    gain: int
    propensity: float
    censored: bool


def _actions(raw):
    dispatches, outcomes, gains = {}, {}, {}
    for row in _records(raw):
        event = row["reported"]
        kind = event["event"]
        if kind not in ("dispatch", "action_outcome", "verification"):
            continue
        if kind == "verification" and event.get("outcome") != "committed":
            continue
        header = event["header"] if kind == "verification" else event
        action_id = header["action_id"]
        if type(action_id) is not int or action_id < 1 or action_id != row["action_id"]:
            raise ValueError("inconsistent timeline action ID")
        if kind == "dispatch":
            if action_id in dispatches:
                raise ValueError("duplicate dispatch")
            dispatches[action_id] = event
            continue
        if action_id not in dispatches or action_id in outcomes:
            raise ValueError("action lifecycle event outside its dispatch and outcome")
        if kind == "action_outcome":
            outcomes[action_id] = event
            continue
        before, after = event["b_before"], event["b_after"]
        if type(before) is not int or type(after) is not int or not 0 <= before < after:
            raise ValueError("invalid committed gain")
        if "policy_features" in dispatches[action_id] and action_id not in gains:
            seconds = _number(row["action_elapsed_seconds"], "verified action elapsed seconds")
            if seconds <= 0:
                raise ValueError("verified gain must have positive elapsed time")
            gains[action_id] = (after - before, seconds, event.get("at"))

    for action_id, dispatch in dispatches.items():
        if "policy_features" not in dispatch:
            continue
        outcome = outcomes.get(action_id)
        if outcome is None:
            # Missing finalization gives no observation duration.
            continue
        arm, features = _features(dispatch["policy_features"])
        if arm[0] != dispatch["engine"]:
            raise ValueError("dispatch engine differs from the policy features")
        for key in ("target_k", "target"):
            if key in dispatch and dispatch[key] != dispatch["policy_features"]["target_k"]:
                raise ValueError("dispatch target differs from the policy features")
        propensity = _number(dispatch["propensity"], "propensity")
        if not 0 < propensity <= 1:
            raise ValueError("chosen propensity must be in (0, 1]")
        gain = outcome["gain"]
        if type(gain) is not int or gain != gains.get(action_id, (0, None))[0]:
            raise ValueError("action gain differs from first committed verification")
        seconds = _number(outcome["seconds"], "outcome seconds")
        if seconds < 0 or type(outcome["censored"]) is not bool:
            raise ValueError("invalid action duration or censor flag")
        if gain:
            _, dispatch_elapsed, verified_at = gains[action_id]
            supplied = outcome.get("time_to_gain")
            selected_at = dispatch.get("selected_at")
            verified_seconds = dispatch_elapsed
            if selected_at is not None:
                verified_seconds = (_number(verified_at, "verification timestamp")
                                    - _number(selected_at, "selection timestamp"))
                if supplied is not None and abs(
                    _number(supplied, "time_to_gain") - verified_seconds
                ) > _CLOCK_TOLERANCE:
                    raise ValueError("reported gain and selection clocks disagree")
            elif supplied is not None:
                # The dispatch log can follow staging. The outcome's selection
                # clock must include at least the dispatch-to-verification time.
                verified_seconds = _number(supplied, "time_to_gain")
            if not dispatch_elapsed - _CLOCK_TOLERANCE <= verified_seconds <= seconds + _CLOCK_TOLERANCE:
                raise ValueError("action outcome and verification clocks disagree")
            seconds = verified_seconds
        elif outcome.get("time_to_gain") is not None:
            raise ValueError("non-gaining action reports time_to_gain")
        if seconds > 0:
            yield _Action(arm, features, seconds, gain, propensity, outcome["censored"])


def _read_development(harness_dirs, family_path):
    manifest = _json(family_path.read_bytes())
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise ValueError("expected a version 1 family manifest")
    families = manifest.get("families")
    if not isinstance(families, dict) or any(
        value not in ("train", "calibration", "heldout") for value in families.values()
    ):
        raise ValueError("families must map to train, calibration or heldout")

    observations = {"train": [], "calibration": []}
    timelines, seen, content_group = [], set(), {}
    excluded = Counter()
    for root in harness_dirs:
        for run in _records((root / "runs.jsonl").read_bytes()):
            family, split = run["family"], run["split"]
            group = families.get(family)
            if (split == "heldout" and group in observations
                    or group == "heldout" and split != "heldout"):
                raise ValueError(f"conflicting heldout assignment for {family}")
            if split != "heldout" and (split != "development" or group not in observations):
                raise ValueError(f"missing or invalid development assignment for {family}")
            # Check the ledger's content identities without opening heldout timelines.
            assignment = ("heldout",) if split == "heldout" else (group, family)
            for key in ("input_sha256", "problem_digest"):
                identity = (key, run.get(key))
                if identity[1] and content_group.setdefault(identity, assignment) != assignment:
                    raise ValueError("one input belongs to multiple families or crosses the heldout split")
            if split == "heldout":
                continue
            if run["mode"] != "anytime":
                excluded["fixed"] += 1
                continue
            if (run["status"] != "valid" or run["trace_gain_chain"] != "consistent"
                    or run["trace_truncated"]):
                excluded["unreconciled"] += 1
                continue
            index = run["run"]
            if type(index) is not int or index < 1:
                raise ValueError("invalid harness run index")
            path = root / "runs" / f"{index:06d}" / "timeline.jsonl"
            raw = path.read_bytes()
            digest = sha256(raw).hexdigest()
            if digest != run["timeline_sha256"]:
                raise ValueError(f"timeline digest mismatch for {path}")
            if digest in seen:
                raise ValueError("duplicate timeline across harness inputs")
            seen.add(digest)
            actions = list(_actions(raw))
            if not actions:
                excluded["no_labelled_exposure"] += 1
                continue
            observations[group].extend(actions)
            timelines.append({
                "family": family, "group": group, "timeline_sha256": digest,
                "input_sha256": run["input_sha256"], "problem_digest": run["problem_digest"],
                "case_id": run["case_id"], "arm_id": run["arm_id"], "seed": run["seed"],
                "labelled_actions": len(actions),
            })

    return observations, {
        "family_manifest_sha256": _digest(manifest),
        "timelines": timelines,
        "excluded_development_runs": dict(excluded),
    }


def _encode(values, scales):
    return tuple(
        item
        for value, scale in zip(values, scales)
        for item in (
            (0.0, 1.0) if value is None else (max(-1.0, min(1.0, value / scale)), 0.0)
        )
    )


def _exposures(seconds, width, bins):
    for index in range(min(bins, math.ceil(seconds / width))):
        duration = min(width, seconds - index * width)
        if duration > 0:
            yield index, duration


@dataclass(frozen=True)
class _Risk:
    arm: int
    features: tuple[float, ...]
    exposure: tuple[tuple[int, float], ...]
    event_bin: int | None


def _risk(action, arms, scales, width, bins, support):
    arm = arms.index(action.arm)
    horizon = min(action.seconds, support[arm], width * bins)
    exposure = tuple(_exposures(horizon, width, bins))
    event_bin = exposure[-1][0] if action.gain and horizon == action.seconds else None
    return _Risk(arm, _encode(action.features, scales), exposure, event_bin)


def _fit_coefficients(rows, arm_count, bins, ridge):
    """Regularized piecewise-exponential likelihood via backtracking descent."""
    n_features = len(rows[0].features)
    offset = n_features + arm_count
    event_count = sum(row.event_bin is not None for row in rows)
    exposure = sum(duration for row in rows for _, duration in row.exposure)
    intercept = math.log(event_count / exposure)
    weights = [0.0] * (offset + bins)

    def objective(coeffs, derivative):
        grad = [ridge * c for c in coeffs]
        loss = 0.5 * ridge * sum(c * c for c in coeffs)
        count = len(rows)
        for row in rows:
            arm_index = n_features + row.arm
            base = intercept + coeffs[arm_index] + sum(
                value * coef for value, coef in zip(row.features, coeffs)
            )
            residual = 0.0
            for index, duration in row.exposure:
                eta = base + coeffs[offset + index]
                if eta > 100:
                    return math.inf, grad
                event = int(index == row.event_bin)
                mean = duration * math.exp(eta)
                loss += (mean - event * eta) / count
                if derivative:
                    delta = (mean - event) / count
                    residual += delta
                    grad[offset + index] += delta
            if derivative:
                grad[arm_index] += residual
                for index, value in enumerate(row.features):
                    grad[index] += residual * value
        return loss, grad

    step = 1.0
    for _ in range(300):
        current, gradient = objective(weights, True)
        norm = sum(g * g for g in gradient)
        if norm < 1e-12:
            break
        while True:
            trial = [w - step * g for w, g in zip(weights, gradient)]
            updated, _ = objective(trial, False)
            if updated <= current - 0.25 * step * norm:
                break
            step *= 0.5
            if step < 1e-12:
                raise ValueError("hazard fit failed to find a descent step")
        weights = trial
        step = min(2.0 * step, 8.0)
    return intercept, tuple(weights)


@dataclass(frozen=True)
class HazardModel:
    """Frozen E3 scorer. Unsupported feature vectors raise ValueError."""

    evidence_digest: str
    model_digest: str
    arms: tuple[tuple[str, bool], ...]
    support: tuple[float, ...]
    gain_means: tuple[float | None, ...]
    scales: tuple[float, ...]
    width: float
    bins: int
    intercept: float
    weights: tuple[float, ...]
    calibration: float

    def _prediction(self, features):
        arm, values = _features(features)
        horizon = features["slice_seconds"]
        if arm not in self.arms:
            raise ValueError("engine and source preference lack training exposure")
        index = self.arms.index(arm)
        if horizon > self.support[index]:
            raise ValueError("slice_seconds exceeds observed training exposure")
        row = _Risk(index, _encode(values, self.scales),
                    tuple(_exposures(horizon, self.width, self.bins)), None)
        return -math.expm1(-self.calibration * self._integral(row)), index

    def _integral(self, row):
        n_features = len(row.features)
        base = self.intercept + self.weights[n_features + row.arm] + sum(
            v * w for v, w in zip(row.features, self.weights)
        )
        return sum(
            duration * math.exp(base + self.weights[n_features + len(self.arms) + index])
            for index, duration in row.exposure
        )

    def __call__(self, features: dict) -> float:
        """Probability of a first verified gain by features['slice_seconds']."""
        return self._prediction(features)[0]

    def expected_gain(self, features: dict) -> float | None:
        """Expected first verified gain in kits, if positive gains were observed."""
        probability, index = self._prediction(features)
        mean = self.gain_means[index]
        return None if mean is None else probability * mean


def _model(payload, evidence_digest, model_digest):
    return HazardModel(
        evidence_digest, model_digest, tuple(tuple(arm) for arm in payload["arms"]),
        tuple(payload["support"]), tuple(payload["gain_means"]), tuple(payload["scales"]),
        payload["width"], payload["bins"], payload["intercept"], tuple(payload["weights"]),
        payload["calibration"],
    )


def load_model(path, *, expected_evidence_digest=None) -> HazardModel:
    """Load a frozen artifact and optionally require the intended evidence pin."""
    envelope = _json(Path(path).read_bytes())
    if not isinstance(envelope, dict) or envelope.get("format") != _FORMAT:
        raise ValueError("unsupported E3 model format")
    evidence = _digest(envelope["evidence"])
    if evidence != envelope["evidence_digest"] or (
        expected_evidence_digest is not None and evidence != expected_evidence_digest
    ):
        raise ValueError("E3 evidence digest mismatch")
    payload = envelope["model"]
    model_digest = _digest([_FORMAT, evidence, payload])
    if model_digest != envelope["model_digest"]:
        raise ValueError("E3 model digest mismatch")
    return _model(payload, evidence, model_digest)


def fit_model(harness_dirs, families, output, *, bin_seconds=0.5, max_seconds=30.0,
              ridge=0.05) -> HazardModel:
    """Fit on train families, rescale on calibration families, freeze once.

    Logged propensities and censor flags are summarized for evidence. This is an
    observational likelihood with conditional independent censoring, without
    propensity reweighting or a causal policy comparison.
    """
    width = _number(bin_seconds, "bin_seconds")
    limit = _number(max_seconds, "max_seconds")
    ridge = _number(ridge, "ridge")
    if not 0 < width <= limit or not 0 < ridge or limit / width > 256:
        raise ValueError("require positive ridge and 1 to 256 time bins")
    bins = math.ceil(limit / width)
    actions, evidence = _read_development(tuple(map(Path, harness_dirs)), Path(families))
    train, calibration = actions["train"], actions["calibration"]
    if not any(0 < action.gain and action.seconds <= limit for action in train):
        raise ValueError("train requires a verified gain within the configured horizon")
    arms = tuple(sorted({action.arm for action in train}))
    by_arm = [[action for action in train if action.arm == arm] for arm in arms]
    support = [min(limit, max(a.seconds for a in samples)) for samples in by_arm]
    gain_means = []
    for samples in by_arm:
        gains = [a.gain for a in samples if a.gain and a.seconds <= limit]
        gain_means.append(sum(gains) / len(gains) if gains else None)
    scales = tuple(max(1.0, max(abs(a.features[i] or 0) for a in train)) for i in range(len(_NUMERIC)))
    train_risk = [_risk(a, arms, scales, width, bins, support) for a in train]
    cal_risk = [_risk(a, arms, scales, width, bins, support) for a in calibration if a.arm in arms]
    if not cal_risk:
        raise ValueError("calibration requires positive exposure in a training action stratum")
    intercept, weights = _fit_coefficients(train_risk, len(arms), bins, ridge)
    payload = {
        "arms": arms, "support": support, "gain_means": gain_means, "scales": scales,
        "width": width, "bins": bins, "intercept": intercept, "weights": weights,
        "calibration": 1.0,
    }
    uncalibrated = _model(payload, "", "")
    expected = sum(uncalibrated._integral(row) for row in cal_risk)
    events = sum(row.event_bin is not None for row in cal_risk)
    # One prior event at unit expected exposure shrinks a small calibration set toward 1.
    payload["calibration"] = (events + 1) / (expected + 1)
    evidence.update({
        "settings": {"bin_seconds": width, "max_seconds": limit, "ridge": ridge},
        "calibration_before_scaling": {"events": events, "integrated_hazard": expected},
        "training_support": [
            {"engine": arm[0], "prefer_source": arm[1], "observed_horizon_seconds": horizon,
             "actions": len(samples), "in_horizon_gains": sum(
                 a.gain > 0 and a.seconds <= limit for a in samples
             )}
            for arm, samples, horizon in zip(arms, by_arm, support)
        ],
        "development": {
            group: {
                "actions": len(observations),
                "verified_gains": sum(a.gain > 0 for a in observations),
                "reported_censor_flags": sum(a.censored for a in observations),
                "min_propensity": min(a.propensity for a in observations),
                "likelihood_exposure_seconds": sum(
                    duration for row in rows for _, duration in row.exposure
                ),
                "likelihood_events": sum(row.event_bin is not None for row in rows),
                "likelihood_actions": len(rows),
            }
            for group, observations, rows in (
                ("train", train, train_risk), ("calibration", calibration, cal_risk)
            )
        },
    })
    evidence_digest = _digest(evidence)
    model_digest = _digest([_FORMAT, evidence_digest, payload])
    envelope = {
        "format": _FORMAT, "evidence": evidence, "evidence_digest": evidence_digest,
        "model": payload, "model_digest": model_digest,
    }
    output = Path(output)
    # Hard-link within the destination directory for an atomic, no-replace freeze.
    staged = None
    try:
        with NamedTemporaryFile(dir=output.parent, delete=False) as stream:
            staged = Path(stream.name)
            stream.write(_canonical(envelope) + b"\n")
        os.link(staged, output)
    finally:
        if staged is not None:
            staged.unlink()
    return _model(payload, evidence_digest, model_digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness-dir", type=Path, required=True, action="append")
    parser.add_argument("--families", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bin-seconds", type=float, default=0.5)
    parser.add_argument("--max-seconds", type=float, default=30.0)
    parser.add_argument("--ridge", type=float, default=0.05)
    args = parser.parse_args()
    try:
        model = fit_model(args.harness_dir, args.families, args.output,
                          bin_seconds=args.bin_seconds, max_seconds=args.max_seconds,
                          ridge=args.ridge)
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps({"evidence_digest": model.evidence_digest, "model_digest": model.model_digest}))


if __name__ == "__main__":
    main()
