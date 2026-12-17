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
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from .adaptive import Action

_ENGINES = frozenset(f"D{i}" for i in range(7))
_NUMERIC = (
    "target_k", "slice_seconds", "target_gap", "n", "upper", "gap_to_bound",
    "kit_area_fraction", "piece_types", "kit_pieces", "circle_fraction",
    "vertex_count", "seconds_remaining", "elapsed_fraction", "available_source_n",
)
_REQUIRED = frozenset(("target_k", "slice_seconds", "target_gap", "n"))
_FEATURES = frozenset((*_NUMERIC, "engine", "prefer_source"))
_CLOCK_TOLERANCE = 0.001
_LEGACY_FORMAT = "agn.r07.e3.v1"
_FORMAT = "agn.r07.e3.v2"
_VARIANT_FORMAT = "agn.r07.e3.v3"
_LOG_RATE_MARGIN = 1.96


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


def _features(values, *, action_variants=False):
    optional = {"source_mode", "variant"} if action_variants else {"source_mode"}
    if not isinstance(values, dict) or (values.keys() - optional) != _FEATURES:
        raise ValueError("E3 requires the shared adaptive feature schema for this model format")
    engine, source = values["engine"], values["prefer_source"]
    if not isinstance(engine, str) or engine not in _ENGINES or type(source) is not bool:
        raise ValueError("invalid engine or source preference")
    mode = values.get("source_mode")
    if mode is not None and (not isinstance(mode, str) or not mode.strip()):
        raise ValueError("invalid pre-dispatch source mode")
    numeric = tuple(
        None if values[key] is None and key not in _REQUIRED else _number(values[key], key)
        for key in _NUMERIC
    )
    if values["slice_seconds"] <= 0:
        raise ValueError("slice_seconds must be positive")
    target, n, gap = values["target_k"], values["n"], values["target_gap"]
    if any(type(value) is not int for value in (target, n, gap)) or not (
        target >= 1 and n >= 0 and gap == target - n
    ):
        raise ValueError("inconsistent target and incumbent")
    arm = (engine, source, mode or "")
    if action_variants:
        variant = values.get("variant")
        if variant is not None and (not isinstance(variant, str) or not variant.strip()):
            raise ValueError("invalid action variant")
        if engine == "D6" and variant is None:
            raise ValueError("variant-aware evidence requires an explicit D6 variant")
        arm += (variant or "",)
    return arm, numeric


def _audit_propensity(dispatch, propensity):
    explored = dispatch.get("exploration_selected", False)
    rate = dispatch.get("exploration_rate", 0.0)
    if type(explored) is not bool or not 0 <= _number(rate, "exploration_rate") <= 1:
        raise ValueError("invalid deliberate exploration metadata")
    if (explored and rate == 0) or (not explored and rate == 1):
        raise ValueError("exploration branch disagrees with its rate")
    probabilities = dispatch.get("action_probabilities")
    if probabilities is None:
        return explored
    if not isinstance(probabilities, list) or not probabilities:
        raise ValueError("expected a nonempty action probability vector")
    uniform_floor = rate / len(probabilities)
    if any(not uniform_floor <= _number(p, "action probability") <= 1 for p in probabilities) or not (
        math.isclose(math.fsum(probabilities), 1.0)
    ):
        raise ValueError("invalid action probability distribution")
    offered = dispatch.get("offered_actions")
    if offered is not None:
        menu = tuple(dict.fromkeys(Action(**option) for option in offered))
        chosen = Action(**{key: dispatch["policy_features"][key] for key in (
            "engine", "target_k", "prefer_source", "slice_seconds", "source_mode", "variant",
        ) if key in dispatch["policy_features"]})
        if len(menu) != len(probabilities) or chosen not in menu or not math.isclose(
            probabilities[menu.index(chosen)], propensity
        ):
            raise ValueError("chosen propensity disagrees with the offered action distribution")
    elif not any(math.isclose(p, propensity) for p in probabilities):
        raise ValueError("chosen propensity is absent from the action distribution")
    return explored


@dataclass(frozen=True)
class _Action:
    arm: tuple[str, bool, str] | tuple[str, bool, str, str]
    features: tuple[float | None, ...]
    seconds: float
    gain: int
    propensity: float
    censored: bool
    explored: bool

    @property
    def requested(self):
        return self.features[1]

    @property
    def target_gap(self):
        return int(self.features[2])


def _actions(raw, *, action_variants=False):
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
        arm, features = _features(dispatch["policy_features"], action_variants=action_variants)
        if "variant" in dispatch and dispatch["variant"] != dispatch["policy_features"].get("variant"):
            raise ValueError("dispatch variant differs from the policy features")
        if arm[0] != dispatch["engine"]:
            raise ValueError("dispatch engine differs from the policy features")
        for key in ("target_k", "target"):
            if key in dispatch and dispatch[key] != dispatch["policy_features"]["target_k"]:
                raise ValueError("dispatch target differs from the policy features")
        propensity = _number(dispatch["propensity"], "propensity")
        if not 0 < propensity <= 1:
            raise ValueError("chosen propensity must be in (0, 1]")
        explored = _audit_propensity(dispatch, propensity)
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
            yield _Action(arm, features, seconds, gain, propensity, outcome["censored"], explored)


def _read_development(harness_dirs, family_path, *, action_variants=False):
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
            actions = list(_actions(raw, action_variants=action_variants))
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
    horizon = min(action.seconds, action.requested, support[arm], width * bins)
    exposure = tuple(_exposures(horizon, width, bins))
    event_bin = exposure[-1][0] if action.gain and horizon == action.seconds else None
    return _Risk(arm, _encode(action.features, scales), exposure, event_bin)


@dataclass(frozen=True)
class _DecisionSupport:
    event_times: tuple[float, ...]
    gain_sums: tuple[int, ...]
    gain_squares: tuple[int, ...]
    censor_times: tuple[float, ...]

    def counts(self, horizon):
        events = bisect_right(self.event_times, horizon)
        known = len(self.event_times) + len(self.censor_times) - bisect_left(self.censor_times, horizon)
        return events, known


def _decision_support(samples, limit):
    groups = {}
    for action in samples:
        groups.setdefault((*action.arm, action.target_gap), []).append(action)
    result = []
    for key, actions in sorted(groups.items()):
        events, censor = [], []
        for action in actions:
            horizon = min(action.seconds, action.requested, limit)
            if action.gain and horizon == action.seconds:
                events.append((horizon, action.gain))
            else:
                censor.append(horizon)
        gain_sums, gain_squares = [0], [0]
        for _, gain in sorted(events):
            gain_sums.append(gain_sums[-1] + gain)
            gain_squares.append(gain_squares[-1] + gain * gain)
        result.append({
            "stratum": key, "event_times": sorted(t for t, _ in events),
            "gain_sums": gain_sums, "gain_squares": gain_squares,
            "censor_times": sorted(censor),
        })
    return result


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
    arms: tuple[tuple[str, bool] | tuple[str, bool, str] | tuple[str, bool, str, str], ...]
    support: tuple[float, ...]
    gain_means: tuple[float | None, ...]
    scales: tuple[float, ...]
    width: float
    bins: int
    intercept: float
    weights: tuple[float, ...]
    calibration: float
    decision_support: dict[tuple, _DecisionSupport] = field(default_factory=dict)
    min_support_actions: int = 3
    min_support_gains: int = 2
    action_variants: bool = False

    @property
    def has_decision_support(self):
        return bool(self.decision_support)

    def _prediction(self, features):
        arm, values = _features(features, action_variants=self.action_variants)
        if not self.has_decision_support and not self.action_variants:
            arm = arm[:2]
        horizon = features["slice_seconds"]
        if arm not in self.arms:
            raise ValueError("engine and source preference lack training exposure for this action")
        index = self.arms.index(arm)
        if horizon > self.support[index]:
            raise ValueError("slice_seconds exceeds observed training exposure")
        row = _Risk(index, _encode(values, self.scales),
                    tuple(_exposures(horizon, self.width, self.bins)), None)
        return -math.expm1(-self.calibration * self._integral(row)), index

    def _log_rates(self, row):
        n_features = len(row.features)
        base = self.intercept + self.weights[n_features + row.arm] + sum(
            v * w for v, w in zip(row.features, self.weights)
        )
        offset = n_features + len(self.arms)
        return (base + self.weights[offset + index] for index, _ in row.exposure)

    def _integral(self, row):
        return sum(duration * math.exp(rate) for (_, duration), rate in zip(
            row.exposure, self._log_rates(row)
        ))

    def __call__(self, features: dict) -> float:
        """Probability of a first verified gain by features['slice_seconds']."""
        return self._prediction(features)[0]

    def expected_gain(self, features: dict) -> float | None:
        """Compatibility estimate pooled by engine and source mode. See decision_estimate."""
        probability, index = self._prediction(features)
        mean = self.gain_means[index]
        return None if mean is None else probability * mean

    def decision_estimate(self, features: dict) -> dict:
        """Score verified kits by the requested horizon with local evidence guards.

        The probability interval varies the fitted hazard using the stratum's
        event count. It excludes model, calibration and run dependence uncertainty.
        """
        probability, index = self._prediction(features)
        horizon = features["slice_seconds"]
        stratum = (*self.arms[index], features["target_gap"])
        support = self.decision_support.get(stratum)
        if support is None:
            raise ValueError("source and target gap lack training support")
        events, known = support.counts(horizon)
        if known < self.min_support_actions or events < self.min_support_gains:
            raise ValueError("insufficient observed outcomes or gains by the requested slice")
        total = support.gain_sums[events]
        magnitude = total / events
        standard_error = None
        if events > 1:
            squares = support.gain_squares[events]
            standard_error = math.sqrt(max(0, events * squares - total * total) / (
                events * events * (events - 1)
            ))
        if probability == 1.0:
            interval = [1.0, 1.0]
        else:
            log_survival = math.log1p(-probability)
            margin = _LOG_RATE_MARGIN / math.sqrt(events)
            interval = [-math.expm1(log_survival * math.exp(sign * margin)) for sign in (-1, 1)]
        return {
            "probability": probability,
            "probability_hazard_sensitivity_interval": interval,
            "conditional_mean_gain": magnitude,
            "conditional_gain_standard_error": standard_error,
            "expected_gain": probability * magnitude,
            "expected_gain_per_second": probability * magnitude / horizon,
            "known_training_outcomes": known,
            "training_gains": events,
        }


def _model(payload, evidence_digest, model_digest, *, action_variants=False):
    decision_support = {
        tuple(row["stratum"]): _DecisionSupport(
            tuple(row["event_times"]), tuple(row["gain_sums"]),
            tuple(row["gain_squares"]), tuple(row["censor_times"]),
        )
        for row in payload.get("decision_support", ())
    }
    return HazardModel(
        evidence_digest, model_digest, tuple(tuple(arm) for arm in payload["arms"]),
        tuple(payload["support"]), tuple(payload["gain_means"]), tuple(payload["scales"]),
        payload["width"], payload["bins"], payload["intercept"], tuple(payload["weights"]),
        payload["calibration"], decision_support, payload.get("min_support_actions", 3),
        payload.get("min_support_gains", 2), action_variants,
    )


def load_model(path, *, expected_evidence_digest=None) -> HazardModel:
    """Load a frozen artifact and optionally require the intended evidence pin."""
    envelope = _json(Path(path).read_bytes())
    model_format = envelope.get("format") if isinstance(envelope, dict) else None
    if model_format not in (_LEGACY_FORMAT, _FORMAT, _VARIANT_FORMAT):
        raise ValueError("unsupported E3 model format")
    evidence = _digest(envelope["evidence"])
    if evidence != envelope["evidence_digest"] or (
        expected_evidence_digest is not None and evidence != expected_evidence_digest
    ):
        raise ValueError("E3 evidence digest mismatch")
    payload = envelope["model"]
    model_digest = _digest([model_format, evidence, payload])
    if model_digest != envelope["model_digest"]:
        raise ValueError("E3 model digest mismatch")
    return _model(payload, evidence, model_digest, action_variants=model_format == _VARIANT_FORMAT)


def _calibration_metrics(model, rows, actions):
    integrated = 0.0
    event_log_rate = 0.0
    events = 0
    for row in rows:
        for (index, duration), log_rate in zip(row.exposure, model._log_rates(row)):
            scaled = log_rate + math.log(model.calibration)
            integrated += duration * math.exp(scaled)
            if row.event_bin == index:
                event_log_rate += scaled
                events += 1

    probabilities = [[] for _ in range(5)]
    skipped = Counter()
    for action in actions:
        if action.arm not in model.arms:
            skipped["unsupported_horizon_or_source"] += 1
            continue
        arm = model.arms.index(action.arm)
        horizon = action.requested
        if horizon > model.support[arm]:
            skipped["unsupported_horizon_or_source"] += 1
            continue
        label = int(action.gain > 0 and action.seconds <= horizon)
        if not label and action.seconds < horizon:
            skipped["censored_before_horizon"] += 1
            continue
        row = _Risk(arm, _encode(action.features, model.scales),
                    tuple(_exposures(horizon, model.width, model.bins)), None)
        p = -math.expm1(-model.calibration * model._integral(row))
        probabilities[min(4, int(p * 5))].append((p, label))

    total = sum(map(len, probabilities))
    reliability = [
        {"lower": index / 5, "upper": (index + 1) / 5, "actions": len(pairs),
         "mean_prediction": sum(p for p, _ in pairs) / len(pairs),
         "observed_event_fraction": sum(y for _, y in pairs) / len(pairs)}
        for index, pairs in enumerate(probabilities) if pairs
    ]
    return {
        "at_risk_actions": len(rows),
        "events": events,
        "integrated_hazard": integrated,
        "mean_survival_negative_log_likelihood": (integrated - event_log_rate) / len(rows),
        "requested_horizon_observable_actions": total,
        "requested_horizon_exclusions": dict(skipped),
        "observable_only_brier_score": None if not total else sum(
            (p - label) ** 2 for pairs in probabilities for p, label in pairs
        ) / total,
        "observable_only_reliability": reliability,
    }


def _arm_metadata(arm):
    fields = {"engine": arm[0], "prefer_source": arm[1], "source_mode": arm[2] or None}
    if len(arm) == 4:
        fields["variant"] = arm[3] or None
    return fields


def _coverage(actions):
    counts = {}
    for action in actions:
        key = (*action.arm, action.target_gap, action.requested)
        counts.setdefault(key, Counter()).update(
            actions=1, deliberate_exploration_actions=int(action.explored),
            verified_gains=int(action.gain > 0 and action.seconds <= action.requested),
        )
    return [
        {**_arm_metadata(key[:-2]), "target_gap": key[-2], "slice_seconds": key[-1], **count}
        for key, count in sorted(counts.items())
    ]


def fit_model(harness_dirs, families, output, *, bin_seconds=0.5, max_seconds=30.0,
              ridge=0.05, min_support_actions=3, min_support_gains=2, action_variants=False) -> HazardModel:
    """Fit on train families, rescale on calibration families, freeze once.

    Logged propensities and censor flags are summarized for evidence. This is an
    observational likelihood with conditional independent censoring, without
    propensity reweighting or a causal policy comparison. action_variants
    fits only the supplied targeted development phases with explicit D6 modes.
    It keeps search variant distinct from source mode in the support strata.
    """
    width = _number(bin_seconds, "bin_seconds")
    limit = _number(max_seconds, "max_seconds")
    ridge = _number(ridge, "ridge")
    if not 0 < width <= limit or not 0 < ridge or limit / width > 256:
        raise ValueError("require positive ridge and 1 to 256 time bins")
    if any(type(value) is not int or value < 1 for value in (min_support_actions, min_support_gains)):
        raise ValueError("decision support minima must be positive integers")
    bins = math.ceil(limit / width)
    actions, evidence = _read_development(
        tuple(map(Path, harness_dirs)), Path(families), action_variants=action_variants,
    )
    model_format = _VARIANT_FORMAT if action_variants else _FORMAT
    train, calibration = actions["train"], actions["calibration"]
    def in_horizon(action):
        return action.gain > 0 and action.seconds <= min(limit, action.requested)

    if not any(in_horizon(action) for action in train):
        raise ValueError("train requires a verified gain within the configured horizon")
    arms = tuple(sorted({action.arm for action in train}))
    by_arm = [[action for action in train if action.arm == arm] for arm in arms]
    support = [min(limit, max(min(a.seconds, a.requested) for a in samples)) for samples in by_arm]
    gain_means = []
    for samples in by_arm:
        gains = [a.gain for a in samples if in_horizon(a)]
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
        "decision_support": _decision_support(train, limit),
        "min_support_actions": min_support_actions, "min_support_gains": min_support_gains,
    }
    uncalibrated = _model(payload, "", "", action_variants=action_variants)
    expected = sum(uncalibrated._integral(row) for row in cal_risk)
    events = sum(row.event_bin is not None for row in cal_risk)
    # One prior event at unit expected exposure shrinks a small calibration set toward 1.
    payload["calibration"] = (events + 1) / (expected + 1)
    calibrated = _model(payload, "", "", action_variants=action_variants)
    evidence.update({
        "settings": {"bin_seconds": width, "max_seconds": limit, "ridge": ridge},
        "calibration_before_scaling": {"events": events, "integrated_hazard": expected},
        "calibration_metrics": {
            "before": _calibration_metrics(uncalibrated, cal_risk, calibration),
            "after": _calibration_metrics(calibrated, cal_risk, calibration),
        },
        "training_support": [
            {**_arm_metadata(arm),
             "observed_horizon_seconds": horizon, "actions": len(samples),
             "in_horizon_gains": sum(in_horizon(a) for a in samples)}
            for arm, samples, horizon in zip(arms, by_arm, support)
        ],
        "coverage": {
            group: _coverage(observations) for group, observations in actions.items()
        },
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
    model_digest = _digest([model_format, evidence_digest, payload])
    envelope = {
        "format": model_format, "evidence": evidence, "evidence_digest": evidence_digest,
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
    return _model(payload, evidence_digest, model_digest, action_variants=action_variants)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness-dir", type=Path, required=True, action="append")
    parser.add_argument("--families", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bin-seconds", type=float, default=0.5)
    parser.add_argument("--max-seconds", type=float, default=30.0)
    parser.add_argument("--ridge", type=float, default=0.05)
    parser.add_argument("--min-support-actions", type=int, default=3)
    parser.add_argument("--min-support-gains", type=int, default=2)
    parser.add_argument("--action-variants", action="store_true",
                        help="fit variant-specific support from targeted development traces")
    args = parser.parse_args()
    try:
        model = fit_model(args.harness_dir, args.families, args.output,
                          bin_seconds=args.bin_seconds, max_seconds=args.max_seconds,
                          ridge=args.ridge, min_support_actions=args.min_support_actions,
                          min_support_gains=args.min_support_gains, action_variants=args.action_variants)
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps({"evidence_digest": model.evidence_digest, "model_digest": model.model_digest}))


if __name__ == "__main__":
    main()
