"""Select a serial portfolio action from the controller's feasible menu.

The controller supplies the dispatchable wall time under a common deadline,
owns admission, and reports only independently committed kit gains. A Policy
instance sees one invocation's decisions and outcomes.
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from math import isfinite
from random import Random
from typing import Literal, get_args

from .problem import Problem
from .v06_adaptive import count, number


PROFILES = ("P0", "P1", "P2", "P3", "P4", "P5", "P6")
Operator = Literal["direct", "team", "nestcore", "widen", "warm", "repair", "geometry"]
SourceMode = Literal["cold", "full", "selective", "persistent", "destroy"]
_OPERATORS = get_args(Operator)
_SOURCES = get_args(SourceMode)


@dataclass(frozen=True, slots=True)
class Geometry:
    """Input-only summaries. Counts and fractions include copies within a kit."""

    kit_pieces: int
    circle_fraction: float = 0.0
    vertex_count: int = 0
    cardinal_blocked_types: int = 0

    def __post_init__(self) -> None:
        count(self.kit_pieces, "kit pieces", minimum=1)
        count(self.vertex_count, "kit vertices")
        count(self.cardinal_blocked_types, "cardinal-blocked types")
        if number(self.circle_fraction, "circle fraction") > 1:
            raise ValueError("invalid circle fraction")
        if self.cardinal_blocked_types > self.kit_pieces or (
            self.circle_fraction == 1 and self.cardinal_blocked_types
        ):
            raise ValueError("invalid cardinal-blocked polygon count")


def geometry_features(problem: Problem, *, cardinal_blocked_types: int = 0) -> Geometry:
    """Summarize a parsed input once. The optional fit count comes from the caller."""
    pieces = sum(piece.quantity for piece in problem.pieces)
    circles = sum(piece.quantity for piece in problem.pieces if piece.radius is not None)
    vertices = sum(piece.quantity * len(piece.vertices or ()) for piece in problem.pieces)
    return Geometry(pieces, circles / pieces, vertices, cardinal_blocked_types)


@dataclass(frozen=True, slots=True)
class Action:
    operator: Operator
    target_k: int
    slice_seconds: float
    source_mode: SourceMode = "cold"

    def __post_init__(self) -> None:
        if type(self.operator) is not str or self.operator not in _OPERATORS:
            raise ValueError("unknown portfolio operator")
        if type(self.source_mode) is not str or self.source_mode not in _SOURCES:
            raise ValueError("unknown source mode")
        if self.operator == "nestcore" and self.source_mode != "cold":
            raise ValueError("nestcore requires a cold source")
        count(self.target_k, "target", minimum=1)
        seconds = number(self.slice_seconds, "slice seconds")
        if seconds == 0:
            raise ValueError("slice must be positive")
        object.__setattr__(self, "slice_seconds", seconds)


Menu = tuple[Action, ...]


@dataclass(frozen=True, slots=True)
class Context:
    n: int
    upper: int
    seconds_remaining: float
    geometry: Geometry | None = None

    def __post_init__(self) -> None:
        count(self.n, "incumbent")
        count(self.upper, "upper", minimum=self.n)
        object.__setattr__(self, "seconds_remaining", number(self.seconds_remaining, "time remaining"))
        if self.geometry is not None and type(self.geometry) is not Geometry:
            raise ValueError("invalid geometry features")


@dataclass(frozen=True, slots=True)
class PolicyConfig:
    enabled: bool = True
    miss_trigger: int = 2
    stagnation_seconds: float = 16.0
    late_guard_seconds: float = 12.0
    team_start_fraction: float = 1 / 3
    team_end_fraction: float = 2 / 3
    large_layout_poses: int = 128
    large_layout_vertices: int = 1024
    exploration_rate: float = 0.25
    max_probes: int = 3
    probe_budget_seconds: float = 30.0
    min_online_observations: int = 1

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool:
            raise ValueError("invalid policy enable flag")
        count(self.miss_trigger, "miss trigger", minimum=1)
        count(self.large_layout_poses, "large layout poses", minimum=1)
        count(self.large_layout_vertices, "large layout vertices", minimum=1)
        count(self.max_probes, "maximum probes")
        count(self.min_online_observations, "minimum online observations", minimum=1)
        number(self.stagnation_seconds, "stagnation seconds")
        number(self.late_guard_seconds, "late guard seconds")
        number(self.probe_budget_seconds, "probe budget seconds")
        start = number(self.team_start_fraction, "team start fraction")
        end = number(self.team_end_fraction, "team end fraction")
        if not 0 < start < end < 1:
            raise ValueError("team phase must leave time for both direct phases")
        if number(self.exploration_rate, "exploration rate") > 1:
            raise ValueError("invalid exploration rate")


@dataclass(frozen=True, slots=True)
class RunState:
    elapsed_seconds: float
    occupied_seconds: float
    stagnant_seconds: float
    direct_misses: int
    probes: int
    probe_seconds: float


@dataclass(frozen=True, slots=True)
class OnlineEvidence:
    attempts: int = 0
    labeled: int = 0
    gain_kits: int = 0
    seconds: float = 0.0

    def gain_rate(self, min_observations: int) -> float | None:
        if self.labeled < min_observations or self.seconds <= 0:
            return None
        mean_cost = self.seconds / self.attempts
        rate = (self.gain_kits / self.labeled) / mean_cost if mean_cost else None
        return rate if rate is not None and isfinite(rate) else None


@dataclass(frozen=True, slots=True)
class Decision:
    menu: Menu
    context: Context
    state: RunState
    profile: str
    selected_index: int
    preferred_index: int
    eligible_indices: tuple[int, ...]
    action_probabilities: tuple[float, ...]
    reason: str
    exploration_rate: float = 0.0
    explored: bool = False
    probe_indices: tuple[int, ...] = ()
    online_evidence: tuple[OnlineEvidence, ...] = ()
    scores: tuple[float | None, ...] = ()

    @property
    def action(self) -> Action:
        return self.menu[self.selected_index]

    @property
    def propensity(self) -> float:
        return self.action_probabilities[self.selected_index]

    def as_dict(self) -> dict:
        """Serialize the exact ordered menu and its conditional choice probabilities."""
        return {**asdict(self), "propensity": self.propensity}


def _validated_menu(options: Sequence[Action], context: Context) -> Menu:
    supplied = tuple(options)
    if not supplied or any(type(action) is not Action for action in supplied):
        raise ValueError("expected a nonempty Action menu")
    menu = tuple(dict.fromkeys(supplied))
    if any(
        not context.n < action.target_k <= context.upper
        or action.slice_seconds > context.seconds_remaining
        for action in menu
    ):
        raise ValueError("action outside the incumbent, bound, or time mask")
    return menu


def _online_scope(action: Action, n: int) -> tuple[Operator, SourceMode, int, float]:
    return (action.operator, action.source_mode, action.target_k - n, action.slice_seconds)


def _plateau_scope(action: Action) -> tuple[Operator, SourceMode, int]:
    return (action.operator, action.source_mode, action.target_k)


class Policy:
    """One instance per invocation. Observe or abandon each decision before the next."""

    def __init__(self, profile: str, seed: int, *, config: PolicyConfig | None = None):
        if type(profile) is not str or profile not in PROFILES:
            raise ValueError("expected a P0–P6 policy profile")
        if type(seed) is not int:
            raise ValueError("seed must be an integer")
        if config is not None and type(config) is not PolicyConfig:
            raise ValueError("invalid policy config")
        self._profile = profile
        self._config = config if config is not None else PolicyConfig()
        self._rng = Random(seed)
        self._pending: Decision | None = None
        self._incumbent: int | None = None
        self._initial_remaining: float | None = None
        self._last_remaining: float | None = None
        self._elapsed_floor = 0.0
        self._occupied_seconds = 0.0
        self._last_gain_elapsed = 0.0
        self._direct_misses = 0
        self._last_switch_at = -1
        self._plateau_uses: dict[tuple[Operator, SourceMode, int], int] = {}
        self._online: dict[tuple[Operator, SourceMode, int, float], OnlineEvidence] = {}
        self._probes = 0
        self._probe_seconds = 0.0

    def choose(self, options: Sequence[Action], context: Context) -> Decision:
        if self._pending is not None:
            raise ValueError("observe or abandon the live decision before choosing again")
        if type(context) is not Context:
            raise ValueError("expected a Context")
        if self._incumbent is not None and context.n != self._incumbent:
            raise ValueError("incumbent does not reconcile with the observed gain")
        remaining = context.seconds_remaining
        if self._last_remaining is not None and remaining > self._last_remaining:
            raise ValueError("remaining time must be nonincreasing within an invocation")
        menu = _validated_menu(options, context)
        initial = remaining if self._initial_remaining is None else self._initial_remaining
        elapsed = max(self._elapsed_floor, initial - remaining)
        state = RunState(
            elapsed_seconds=elapsed,
            occupied_seconds=self._occupied_seconds,
            stagnant_seconds=elapsed - self._last_gain_elapsed,
            direct_misses=self._direct_misses,
            probes=self._probes,
            probe_seconds=self._probe_seconds,
        )
        eligible = self._eligible(menu, remaining)
        evidence = ()
        if self._profile == "P5" and self._config.enabled:
            evidence = tuple(
                self._online.get(_online_scope(action, context.n), OnlineEvidence()) for action in menu
            )
        scores = tuple(item.gain_rate(self._config.min_online_observations) for item in evidence)
        preferred, reason = self._preferred(menu, context, state, eligible, scores, initial)
        probes = self._probe_menu(menu, eligible, preferred)
        exploration = self._config.exploration_rate if probes else 0.0
        mass = [0.0] * len(menu)
        if probes:
            for index in probes:
                mass[index] = exploration / len(probes)
        mass[preferred] += 1 - exploration
        explored = bool(probes) and self._rng.random() < exploration
        selected = self._rng.choice(probes) if explored else preferred

        decision = Decision(
            menu=menu,
            context=context,
            state=state,
            profile=self._profile,
            selected_index=selected,
            preferred_index=preferred,
            eligible_indices=eligible,
            action_probabilities=tuple(mass),
            reason=reason,
            exploration_rate=exploration,
            explored=explored,
            probe_indices=probes,
            online_evidence=evidence,
            scores=scores,
        )
        self._pending = decision
        self._initial_remaining = initial
        self._last_remaining = remaining
        return decision

    def _eligible(self, menu: Menu, remaining: float) -> tuple[int, ...]:
        if self._profile not in ("P3", "P4", "P5") or not self._config.enabled:
            return tuple(range(len(menu)))
        available = remaining - self._config.late_guard_seconds
        return tuple(index for index, action in enumerate(menu) if index == 0 or action.slice_seconds <= available)

    def _preferred(self, menu: Menu, context: Context, state: RunState, eligible: tuple[int, ...],
                   scores: tuple[float | None, ...], initial: float) -> tuple[int, str]:
        if not self._config.enabled:
            return 0, "disabled_static"
        if self._profile == "P6":
            return 0, "learning_unsupported_static"
        if self._profile in ("P0", "P1", "P2"):
            return self._fixed(menu, state.elapsed_seconds, initial)
        if eligible == (0,) and (
            len(menu) > 1 or context.seconds_remaining <= self._config.late_guard_seconds
        ):
            return 0, "late_guard_static"
        if self._profile == "P5":
            rates = {index: scores[index] or 0.0 for index in eligible}
            preferred = max(rates, key=rates.__getitem__)
            if rates[preferred] > 0:
                return preferred, "observed_verified_kits_per_second"
            return 0, "online_no_positive_rate_static"
        return self._switch(menu, context, state, eligible)

    def _fixed(self, menu: Menu, elapsed: float, initial: float) -> tuple[int, str]:
        direct = next((index for index, action in enumerate(menu) if action.operator == "direct"), None)
        if self._profile == "P0":
            return (direct, "fixed_direct") if direct is not None else (0, "direct_unavailable_static")
        phase = "fixed_team"
        if self._profile == "P2":
            if elapsed < initial * self._config.team_start_fraction:
                return (direct, "split_first_direct") if direct is not None else (0, "direct_unavailable_static")
            if elapsed >= initial * self._config.team_end_fraction:
                return (direct, "split_final_direct") if direct is not None else (0, "direct_unavailable_static")
            phase = "split_cold_team"
        for index, action in enumerate(menu):
            if action.operator == "team" and action.source_mode == "cold":
                return index, phase
        return (direct if direct is not None else 0), "cold_team_unavailable_static"

    def _switch(self, menu: Menu, context: Context, state: RunState, eligible: tuple[int, ...]) -> tuple[int, str]:
        target = menu[0].target_k
        alternatives = [index for index in eligible[1:]
                        if menu[index].target_k == target and menu[index].operator != "direct"]
        geometry = context.geometry if self._profile == "P4" else None
        widened = any(operator == "widen" and tried_target == target
                      for operator, _, tried_target in self._plateau_uses)
        if geometry and geometry.cardinal_blocked_types and not widened:
            for index in alternatives:
                if menu[index].operator == "widen":
                    return index, "cardinal_fit_widen"
        config = self._config
        if (
            menu[0].operator != "direct" or target != context.n + 1 or state.direct_misses < config.miss_trigger
            or state.stagnant_seconds < config.stagnation_seconds or state.direct_misses == self._last_switch_at
        ):
            return 0, "direct_continuation"
        if geometry is None:
            if not alternatives:
                return 0, "switch_unavailable_static"
            preferred = min(alternatives, key=lambda index: self._plateau_uses.get(_plateau_scope(menu[index]), 0))
            return preferred, "stagnation_switch"

        if geometry.circle_fraction == 1:
            alternatives = [index for index in alternatives if menu[index].operator != "widen"]
        large = (target * geometry.kit_pieces >= config.large_layout_poses
                 or target * geometry.vertex_count >= config.large_layout_vertices)
        if large:
            priority = ("team", "nestcore", "warm", "geometry", "widen", "repair")
        elif geometry.circle_fraction < 1:
            priority = ("geometry", "widen", "warm", "repair", "team", "nestcore")
        else:
            priority = ("warm", "team", "nestcore", "repair", "geometry", "widen")
        if not alternatives:
            return 0, "switch_unavailable_static"
        preferred = min(alternatives, key=lambda index: (
            self._plateau_uses.get(_plateau_scope(menu[index]), 0), priority.index(menu[index].operator)
        ))
        return preferred, "geometry_stagnation_switch"

    def _probe_menu(self, menu: Menu, eligible: tuple[int, ...], preferred: int) -> tuple[int, ...]:
        config = self._config
        if (
            self._profile != "P5" or not config.enabled or not config.exploration_rate
            or self._probes >= config.max_probes
        ):
            return ()
        left = config.probe_budget_seconds - self._probe_seconds
        probes = tuple(index for index in eligible if menu[index].slice_seconds <= left)
        return () if probes == (preferred,) else probes

    def observe(self, decision: Decision, *, gain: int, seconds: float, censored: bool,
                time_to_gain: float | None = None) -> None:
        """Account for one dispatch, including worker, verification and cleanup wall time.

        A censored zero contributes cost without a label. A gain's optional time
        is measured from dispatch through the first committed gain.
        """
        self._require_pending(decision)
        count(gain, "verified gain")
        duration = number(seconds, "occupied seconds")
        if type(censored) is not bool:
            raise ValueError("invalid censor flag")
        if time_to_gain is not None and (not gain or number(time_to_gain, "first gain time") > duration):
            raise ValueError("first gain time must belong to an observed gain within the action")
        incumbent = decision.context.n + gain
        if incumbent > decision.context.upper:
            raise ValueError("verified gain exceeds the certified upper bound")

        action = decision.action
        self._elapsed_floor = decision.state.elapsed_seconds + duration
        self._occupied_seconds += duration
        if self._profile == "P5" and self._config.enabled:
            scope = _online_scope(action, decision.context.n)
            previous = self._online.get(scope, OnlineEvidence())
            if time_to_gain is not None:
                label = gain if time_to_gain <= action.slice_seconds else 0
            elif gain:
                label = gain if duration <= action.slice_seconds else None
            else:
                label = None if censored else 0
            self._online[scope] = OnlineEvidence(
                attempts=previous.attempts + 1,
                labeled=previous.labeled + (label is not None),
                gain_kits=previous.gain_kits + (label or 0),
                seconds=previous.seconds + duration,
            )
        if decision.explored:
            self._probes += 1
            self._probe_seconds += duration

        if gain:
            self._last_gain_elapsed = self._elapsed_floor
            self._direct_misses = 0
            self._last_switch_at = -1
            self._plateau_uses.clear()
        elif action.operator == "direct" and action.target_k == incumbent + 1 and not censored:
            self._direct_misses += 1
        elif action.operator != "direct" and self._profile in ("P3", "P4"):
            scope = _plateau_scope(action)
            self._plateau_uses[scope] = self._plateau_uses.get(scope, 0) + 1
            self._last_switch_at = self._direct_misses
        self._incumbent = incumbent
        self._pending = None

    def abandon(self, decision: Decision) -> None:
        """Release an undispatched choice without charging a probe or an outcome."""
        self._require_pending(decision)
        self._pending = None

    def _require_pending(self, decision: Decision) -> None:
        if self._pending is None or self._pending is not decision:
            raise ValueError("expected the live decision exactly once")
