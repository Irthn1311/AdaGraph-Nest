"""R0.7 parent-side action selection over a caller-supplied legal menu.

Create one Policy per input invocation. The caller owns capabilities, target
bounds, transfer availability, reserves, dispatch and verified attribution.
Only feed back an executed decision, once its outcome has been observed.
"""

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from math import expm1, isfinite, log1p
from numbers import Real
from random import Random

from .v05_action_policy import DECISION_OBJECTIVES, ActionRules, guided_actions, objective_score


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
    source_mode: str | None = None
    variant: str | None = None

    def __post_init__(self):
        if not isinstance(self.engine, str) or not self.engine:
            raise ValueError("an action requires an engine")
        if type(self.target_k) is not int or self.target_k < 1:
            raise ValueError("target_k must be a positive integer")
        if type(self.prefer_source) is not bool:
            raise ValueError("prefer_source must be boolean")
        if not _finite_number(self.slice_seconds) or self.slice_seconds <= 0:
            raise ValueError("slice_seconds must be positive and finite")
        for name in ("source_mode", "variant"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a nonempty pre-dispatch label")
        object.__setattr__(self, "slice_seconds", float(self.slice_seconds))


@dataclass(frozen=True, slots=True)
class Decision:
    action: Action
    propensity: float
    reason: str
    features: dict[str, FeatureValue]
    prior_probability: float | None = None
    action_probabilities: tuple[float, ...] = ()
    exploration_rate: float = 0.0
    exploration_selected: bool = False
    model_estimate: dict[str, object] | None = None
    rule_context: dict[str, int] | None = None
    guided_intent: dict[str, str] | None = None


@dataclass(slots=True)
class _Reward:
    gain: int = 0
    seconds: float = 0.0
    outcomes: int = 0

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
        **({"source_mode": action.source_mode} if action.source_mode is not None else {}),
        **({"variant": action.variant} if action.variant is not None else {}),
    }


def _group(action: Action, n: int, contextual: bool) -> tuple:
    """Share local feedback across slice sizes."""
    if contextual or action.variant is not None:
        return _calibration_group(action, n)
    return action.engine, action.prefer_source, action.target_k == n + 1


def _calibration_group(action: Action, n: int) -> tuple:
    return action.engine, action.prefer_source, action.source_mode, action.target_k - n, action.variant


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
    context_actions opts into the V0.5 rules for E1, E2's rule tie-break and
    E3/E4 fallback. E0 still uses the first legal action. The optional
    observation["guided_actions"] binds ready actions to validated S8 summaries.
    """

    def __init__(
        self, profile: str, seed: int, model: Scorer | None = None, *, exploration_rate: float = 0.0,
        context_actions: bool = False, decision_objective: str = "gain_rate",
    ):
        if profile not in ("E0", "E1", "E2", "E3", "E4"):
            raise ValueError(f"unknown adaptive profile {profile!r}")
        if profile in ("E3", "E4") and not callable(model):
            raise ValueError(f"{profile} requires a trained hazard scorer")
        if not _finite_number(exploration_rate) or not 0.0 <= exploration_rate <= 1.0:
            raise ValueError("exploration_rate must be finite and in [0, 1]")
        if type(context_actions) is not bool:
            raise ValueError("context_actions must be boolean")
        if decision_objective not in DECISION_OBJECTIVES:
            raise ValueError(f"unknown decision_objective {decision_objective!r}")
        self.profile = profile
        self.decision_objective = decision_objective
        self._action_rules = ActionRules() if context_actions else None
        self._model = model
        self._rng = Random(seed)
        self._exploration_rng = Random(f"r07-deliberate-exploration:{seed}")
        self._exploration_rate = float(exploration_rate)
        self._attempt_n = None
        self._attempts = Counter()
        self._rewards: dict[tuple, _Reward] = {}
        self._calibration: dict[tuple, _Calibration] = {}

    def _rule_key(self, action: Action, context: dict[str, int | float | None]) -> tuple:
        n = context["n"]
        remaining = context["seconds_remaining"]
        source_n = context["available_source_n"]
        use_source = action.prefer_source and source_n is not None and source_n > 0
        time_tight = remaining is not None and remaining <= 2.0 * action.slice_seconds
        return (
            self._attempts[_group(action, n, False)],
            n == 0 and action.engine != "D0",
            action.target_k,
            not use_source,
            action.slice_seconds if time_tight else 0.0,
        )

    def choose(self, options: tuple[Action, ...], observation: Mapping[str, object]) -> Decision:
        """Select from the distinct legal menu and report marginal probabilities in menu order."""
        menu = tuple(dict.fromkeys(options))
        if not menu:
            raise ValueError("action menu is empty")
        context = _observation_features(observation)
        n = context["n"]
        if self._attempt_n != n:
            self._attempt_n = n
            self._attempts.clear()
        guides = guided_actions(menu, observation) if self._action_rules is not None else {}
        base = self._choose_base(menu, context, guides)
        base_probs = base.action_probabilities or tuple(float(a == base.action) for a in menu)
        rate = self._exploration_rate
        probabilities = tuple((1.0 - rate) * p + rate / len(menu) for p in base_probs)
        explore = rate > 0 and self._exploration_rng.random() < rate
        if explore:
            action = self._exploration_rng.choice(menu)
            if action == base.action:
                base = replace(base, reason="deliberate_exploration")
            elif base.prior_probability is not None:
                chosen = self._choose_trained((action,), context)
                if chosen is not None:
                    base = replace(chosen, reason="deliberate_exploration")
                else:
                    base = Decision(action, 0.0, "deliberate_exploration", _features(action, context))
            else:
                base = Decision(action, 0.0, "deliberate_exploration", _features(action, context))
        return replace(base, propensity=probabilities[menu.index(base.action)],
                       action_probabilities=probabilities, exploration_rate=rate,
                       exploration_selected=explore,
                       rule_context=None if self._action_rules is None else self._action_rules.audit(),
                       guided_intent=guides.get(base.action))

    def _choose_base(self, menu, context, guides):
        n = context["n"]
        if self._action_rules is not None and self._action_rules.incumbent != n:
            self._action_rules.reset(n)
        if self.profile == "E0":
            action = menu[0]
            return Decision(action, 1.0, "e0_static", _features(action, context))

        if self.profile in ("E3", "E4"):
            decision = self._choose_trained(menu, context)
            if decision is not None:
                return decision
            reason = f"{self.profile.lower()}_model_unsupported_e1"
        else:
            reason = "e1_context_actions" if self._action_rules is not None else "e1_rules"
        contextual = self._action_rules is not None
        if contextual:
            ranks = self._action_rules.rank(menu, context, self.decision_objective, guides)
        else:
            ranks = {action: self._rule_key(action, context) for action in menu}
        if self.profile != "E2":
            action = min(menu, key=ranks.__getitem__)
            return Decision(action, 1.0, reason, _features(action, context))

        def rank(candidate: Action) -> tuple:
            reward = self._rewards.get(_group(candidate, n, contextual))
            if reward is None:
                return 0.0, ranks[candidate]
            if self.decision_objective == "expected_gain":
                return -reward.gain / (1 + reward.outcomes), ranks[candidate]
            return -reward.rate, ranks[candidate]

        greedy = min(menu, key=rank)
        explore = self._rng.random() < _EXPLORATION
        action = self._rng.choice(menu) if explore else greedy
        probabilities = tuple(
            _EXPLORATION / len(menu) + (1.0 - _EXPLORATION) * (candidate == greedy)
            for candidate in menu
        )
        reason = "e2_explore" if explore else "e2_exploit"
        return Decision(action, probabilities[menu.index(action)], reason, _features(action, context),
                        action_probabilities=probabilities)

    def _choose_trained(
        self, menu: tuple[Action, ...], context: dict[str, int | float | None],
    ) -> Decision | None:
        best_score = -1.0
        best = None
        reason = "e3_frozen_hazard" if self.profile == "E3" else "e4_trained_prior"
        estimator = getattr(self._model, "decision_estimate", None)
        if estimator is not None and not getattr(self._model, "has_decision_support", True):
            estimator = None
        for action in menu:
            features = _features(action, context)
            try:
                estimate = estimator(features.copy()) if estimator is not None else None
                prior = estimate["probability"] if estimate is not None else self._model(features.copy())
            except ValueError:
                return None
            if not _finite_number(prior) or not 0.0 <= prior <= 1.0:
                raise ValueError("the model must supply a finite probability in [0, 1]")
            probability = float(prior)
            local = self._calibration.get(_calibration_group(action, context["n"]))
            multiplier = local.multiplier if local is not None else 1.0
            if local is not None and probability < 1.0:
                probability = -expm1(log1p(-probability) * multiplier)
            magnitude = 1.0 if estimate is None else estimate["conditional_mean_gain"]
            if not _finite_number(magnitude) or magnitude <= 0:
                raise ValueError("the model must supply a positive finite conditional gain")
            expected = probability * magnitude
            score = objective_score(self.decision_objective, expected, action.slice_seconds)
            if score > best_score:
                best_score = score
                audit = None if estimate is None else {
                    **estimate, "decision_probability": probability,
                    "decision_expected_gain_per_second": expected / action.slice_seconds,
                    "online_hazard_multiplier": multiplier,
                }
                if self._action_rules is not None or self.decision_objective != "gain_rate":
                    audit = {
                        **(audit or {}), "decision_objective": self.decision_objective,
                        "decision_score": score,
                    }
                best = Decision(action, 1.0, "e4_online_hazard" if local is not None else reason,
                                features, float(prior), model_estimate=audit)
        return best

    def observe(self, decision: Decision, *, gain: int, seconds: float, censored: bool,
                time_to_gain: float | None = None, mature: bool | None = None) -> None:
        """Record total elapsed cost and the time of the first verified event.

        For V0.5, a zero is mature by default after observing a full slice.
        Pass mature=True for a confirmed early completion and mature=False
        for an interrupted observation. A censored zero contributes observed
        E4 exposure without a failure label. V0.4 calls retain their semantics.
        """
        if type(gain) is not int or gain < 0:
            raise ValueError("gain must be a nonnegative integer")
        if not _finite_number(seconds) or seconds < 0 or (gain > 0 and seconds == 0):
            raise ValueError("seconds must be finite and positive for a gain")
        if type(censored) is not bool:
            raise ValueError("censored must be boolean")
        if time_to_gain is not None and (
            not _finite_number(time_to_gain) or not gain or not 0 < time_to_gain <= seconds
        ):
            raise ValueError("time_to_gain must be within the observed duration of a gain")
        if mature is not None and type(mature) is not bool:
            raise ValueError("mature must be boolean or None")
        n = decision.features["n"]
        contextual = self._action_rules is not None
        group = _group(decision.action, n, contextual)
        horizon = decision.action.slice_seconds
        observed = seconds if time_to_gain is None else time_to_gain
        if mature is None:
            mature = seconds >= horizon if contextual else not censored and seconds > 0
        if contextual:
            self._action_rules.observe(decision.action, n, gain=gain, mature=mature and seconds > 0)
        elif n == self._attempt_n:
            self._attempts[group] += 1
        if seconds == 0:
            return
        if self.profile == "E2" and (gain or mature):
            reward = self._rewards.setdefault(group, _Reward())
            reward.gain += gain
            reward.seconds += seconds
            reward.outcomes += 1
        elif self.profile == "E4" and decision.prior_probability is not None and (
            gain or mature or contextual
        ):
            # Approximate the prior hazard as constant within this slice. The
            # execution contributes only its observed exposure, capped at the
            # scored horizon. The prior and all other invocations stay frozen.
            fraction = min(1.0, observed / horizon)
            calibration = self._calibration.setdefault(_calibration_group(decision.action, n), _Calibration())
            calibration.events += int(gain > 0 and observed <= horizon)
            calibration.exposure += _cumulative_hazard(decision.prior_probability) * fraction
