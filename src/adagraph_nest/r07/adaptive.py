"""R0.7 parent-side action selection over a caller-supplied legal menu.

Create one Policy per input invocation. The caller owns capabilities, target
bounds, transfer availability, reserves, dispatch and verified attribution.
Only feed back an executed decision, once its outcome has been observed.
"""

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import expm1, isfinite, log1p
from numbers import Real
from random import Random


_COUNT_FEATURES = (
    "n", "upper", "gap_to_bound", "piece_types", "kit_pieces", "vertex_count",
    "available_source_n",
)
_REAL_FEATURES = (
    "kit_area_fraction", "circle_fraction", "seconds_remaining", "elapsed_fraction",
)
FEATURE_KEYS = (
    "engine", "target_k", "prefer_source", "slice_seconds", "target_gap",
    *_COUNT_FEATURES, *_REAL_FEATURES,
)
_EXPLORATION = 0.25
_PRIOR_EXPOSURE = 4.0
_MAX_BASE_HAZARD = 8.0

FeatureValue = int | float | str | bool | None
Scorer = Callable[[dict[str, FeatureValue]], float]


@dataclass(frozen=True, slots=True)
class Action:
    engine: str
    target_k: int
    prefer_source: bool
    slice_seconds: float

    def __post_init__(self):
        if not isinstance(self.engine, str) or not self.engine:
            raise ValueError("an action requires an engine")
        if type(self.target_k) is not int or self.target_k < 1:
            raise ValueError("target_k must be a positive integer")
        if type(self.prefer_source) is not bool:
            raise ValueError("prefer_source must be boolean")
        if not _finite_number(self.slice_seconds) or self.slice_seconds <= 0:
            raise ValueError("slice_seconds must be positive and finite")
        object.__setattr__(self, "slice_seconds", float(self.slice_seconds))


@dataclass(frozen=True, slots=True)
class Decision:
    action: Action
    propensity: float
    reason: str
    features: dict[str, FeatureValue]
    prior_probability: float | None = None


@dataclass(slots=True)
class _Reward:
    gain: int = 0
    seconds: float = 0.0

    @property
    def rate(self) -> float:
        # One second of zero-gain prior exposure regularizes short samples.
        return self.gain / (1.0 + self.seconds)


@dataclass(slots=True)
class _Calibration:
    events: int = 0
    exposure: float = 0.0

    @property
    def multiplier(self) -> float:
        ratio = (_PRIOR_EXPOSURE + self.events) / (_PRIOR_EXPOSURE + self.exposure)
        return max(0.5, min(2.0, ratio))


def _finite_number(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)


def _observation_features(observation: Mapping[str, object]) -> dict[str, int | float | None]:
    context = {}
    for key in _COUNT_FEATURES:
        value = observation.get(key, 0 if key == "n" else None)
        if value is None and key != "n":
            context[key] = None
        elif type(value) is int and value >= 0:
            context[key] = value
        else:
            raise ValueError(f"{key} must be a nonnegative integer")
    for key in _REAL_FEATURES:
        value = observation.get(key)
        if value is None:
            context[key] = None
        elif _finite_number(value) and value >= 0:
            context[key] = float(value)
        else:
            raise ValueError(f"{key} must be a nonnegative finite number")
    return context


def _features(action: Action, context: dict[str, int | float | None]) -> dict[str, FeatureValue]:
    return {
        "engine": action.engine,
        "target_k": action.target_k,
        "prefer_source": action.prefer_source,
        "slice_seconds": action.slice_seconds,
        "target_gap": action.target_k - context["n"],
        **context,
    }


def _group(action: Action, n: int) -> tuple[str, bool, bool]:
    """Share local feedback across slice sizes and across targets of similar distance."""
    return action.engine, action.prefer_source, action.target_k == n + 1


def _cumulative_hazard(probability: float) -> float:
    if probability == 1.0:
        return _MAX_BASE_HAZARD
    return min(-log1p(-probability), _MAX_BASE_HAZARD)


class Policy:
    """E0 static, E1 rules, E2 contextual exploration, E3/E4 trained hazard.

    The first menu entry is the E0 control. E2 mixes greedy selection with
    uniform exploration of distinct actions and reports the marginal probability
    of the selected action. A scorer for E3/E4 returns P(first verified gain by
    the requested slice). ValueError from that scorer denotes unsupported input.
    """

    def __init__(self, profile: str, seed: int, model: Scorer | None = None):
        if profile not in ("E0", "E1", "E2", "E3", "E4"):
            raise ValueError(f"unknown adaptive profile {profile!r}")
        if profile in ("E3", "E4") and not callable(model):
            raise ValueError(f"{profile} requires a trained hazard scorer")
        self.profile = profile
        self._model = model
        self._rng = Random(seed)
        self._attempt_n = None
        self._attempts = Counter()
        self._rewards: dict[tuple[str, bool, bool], _Reward] = {}
        self._calibration: dict[tuple[str, bool, bool], _Calibration] = {}

    def _rule_key(self, action: Action, context: dict[str, int | float | None]) -> tuple:
        n = context["n"]
        remaining = context["seconds_remaining"]
        source_n = context["available_source_n"]
        use_source = action.prefer_source and source_n is not None and source_n > 0
        time_tight = remaining is not None and remaining <= 2.0 * action.slice_seconds
        return (
            self._attempts[_group(action, n)],
            n == 0 and action.engine != "D0",
            action.target_k,
            not use_source,
            action.slice_seconds if time_tight else 0.0,
        )

    def choose(self, options: tuple[Action, ...], observation: Mapping[str, object]) -> Decision:
        """Select an offered action and snapshot the decision-time features."""
        menu = tuple(dict.fromkeys(options))
        if not menu:
            raise ValueError("action menu is empty")
        context = _observation_features(observation)
        n = context["n"]
        if self._attempt_n != n:
            self._attempt_n = n
            self._attempts.clear()
        if self.profile == "E0":
            action = menu[0]
            return Decision(action, 1.0, "e0_static", _features(action, context))

        if self.profile in ("E3", "E4"):
            decision = self._choose_trained(menu, context)
            if decision is not None:
                return decision
            reason = f"{self.profile.lower()}_model_unsupported_e1"
        else:
            reason = "e1_rules"
        if self.profile != "E2":
            action = min(menu, key=lambda candidate: self._rule_key(candidate, context))
            return Decision(action, 1.0, reason, _features(action, context))

        def rank(candidate: Action) -> tuple:
            reward = self._rewards.get(_group(candidate, n))
            return (0.0 if reward is None else -reward.rate, self._rule_key(candidate, context))

        greedy = min(menu, key=rank)
        explore = self._rng.random() < _EXPLORATION
        action = self._rng.choice(menu) if explore else greedy
        propensity = _EXPLORATION / len(menu)
        if action == greedy:
            propensity += 1.0 - _EXPLORATION
        reason = "e2_explore" if explore else "e2_exploit"
        return Decision(action, propensity, reason, _features(action, context))

    def _choose_trained(
        self, menu: tuple[Action, ...], context: dict[str, int | float | None],
    ) -> Decision | None:
        best_rate = -1.0
        best = None
        reason = "e3_frozen_hazard" if self.profile == "E3" else "e4_trained_prior"
        if self.profile == "E4" and self._calibration:
            reason = "e4_online_hazard"
        for action in menu:
            features = _features(action, context)
            try:
                prior = self._model(features.copy())
            except ValueError:
                return None
            if not _finite_number(prior) or not 0.0 <= prior <= 1.0:
                raise ValueError("the model must supply a finite probability in [0, 1]")
            probability = float(prior)
            if self.profile == "E4":
                local = self._calibration.get(_group(action, context["n"]))
                if local is not None and probability < 1.0:
                    probability = -expm1(log1p(-probability) * local.multiplier)
            rate = probability / action.slice_seconds
            if rate > best_rate:
                best_rate = rate
                best = Decision(action, 1.0, reason, features, float(prior))
        return best

    def observe(self, decision: Decision, *, gain: int, seconds: float, censored: bool) -> None:
        """Record action cost and attributed verified gain after execution.

        A censored zero adds no reward or calibration label. It counts as an
        attempt for diversity. A verified positive event remains usable when
        the observation window ended early.
        """
        if type(gain) is not int or gain < 0:
            raise ValueError("gain must be a nonnegative integer")
        if not _finite_number(seconds) or seconds < 0 or (gain > 0 and seconds == 0):
            raise ValueError("seconds must be finite and positive for a gain")
        if type(censored) is not bool:
            raise ValueError("censored must be boolean")
        n = decision.features["n"]
        group = _group(decision.action, n)
        if n == self._attempt_n:
            self._attempts[group] += 1
        if seconds == 0 or (censored and gain == 0):
            return
        if self.profile == "E2":
            reward = self._rewards.setdefault(group, _Reward())
            reward.gain += gain
            reward.seconds += seconds
        elif self.profile == "E4" and decision.prior_probability is not None:
            # Approximate the prior hazard as constant within this slice. The
            # execution contributes only its observed exposure, capped at the
            # scored horizon. The prior and all other invocations stay frozen.
            fraction = min(1.0, seconds / decision.action.slice_seconds)
            calibration = self._calibration.setdefault(group, _Calibration())
            calibration.events += int(gain > 0)
            calibration.exposure += _cumulative_hazard(decision.prior_probability) * fraction
