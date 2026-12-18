"""Serial D6/Packing decisions over a supervisor-owned, ordered legal menu."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from math import isfinite, log, sqrt
from random import Random
from re import fullmatch
from typing import Protocol

from .problem import Problem


def number(value: object, label: str, *, minimum: float = 0.0) -> float:
    if type(value) not in (float, int) or not minimum <= value <= 1e100 or not isfinite(value):
        raise ValueError(f"invalid {label}")
    return float(value)


def count(value: object, label: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"invalid {label}")
    return value


@dataclass(frozen=True, slots=True)
class Geometry:
    kit_area_fraction: float
    piece_types: int
    kit_pieces: int
    circle_fraction: float
    vertex_count: int
    sheet_aspect: float

    def __post_init__(self):
        for name in ("kit_area_fraction", "circle_fraction"):
            if number(getattr(self, name), name) > 1:
                raise ValueError(f"invalid {name}")
        count(self.piece_types, "piece_types", minimum=1)
        count(self.kit_pieces, "kit_pieces", minimum=self.piece_types)
        count(self.vertex_count, "vertex_count")
        number(self.sheet_aspect, "sheet_aspect", minimum=1)


def geometry_features(problem: Problem) -> Geometry:
    """Compute cheap input-only summaries. The area ratio is a lower endpoint."""
    pieces = sum(piece.quantity for piece in problem.pieces)
    return Geometry(
        float(min(1, problem.a_kit_interval[0] / (problem.L * problem.W))),
        len(problem.pieces),
        pieces,
        sum(piece.quantity for piece in problem.pieces if piece.radius is not None) / pieces,
        sum(len(piece.vertices or ()) for piece in problem.pieces),
        max(problem.L, problem.W) / min(problem.L, problem.W),
    )


@dataclass(frozen=True, slots=True)
class Context:
    n: int
    upper: int
    seconds_remaining: float
    geometry: Geometry | None = None
    memory_limit_bytes: int | None = None

    def __post_init__(self):
        count(self.n, "incumbent")
        count(self.upper, "upper", minimum=self.n)
        object.__setattr__(self, "seconds_remaining", number(self.seconds_remaining, "time remaining"))
        if self.geometry is not None and not isinstance(self.geometry, Geometry):
            raise ValueError("invalid geometry")
        if self.memory_limit_bytes is not None:
            count(self.memory_limit_bytes, "memory limit", minimum=1)


@dataclass(frozen=True, slots=True)
class Action:
    engine: str
    target_k: int
    slice_seconds: float
    source_mode: str = "cold"
    variant: str = "default"

    def __post_init__(self):
        if self.engine not in ("D6", "Packing"):
            raise ValueError("invalid S15 engine")
        count(self.target_k, "target", minimum=1)
        duration = number(self.slice_seconds, "slice")
        if duration == 0:
            raise ValueError("slice must be positive")
        object.__setattr__(self, "slice_seconds", duration)
        for value in (self.source_mode, self.variant):
            if not isinstance(value, str) or not fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
                raise ValueError("source_mode and variant must be capability labels")


def validate_menu(options: Sequence[Action], context: Context) -> tuple[Action, ...]:
    menu = tuple(dict.fromkeys(options))
    if not menu or any(not isinstance(action, Action) for action in menu):
        raise ValueError("expected a nonempty Action menu")
    if any(not context.n < action.target_k <= context.upper
           or action.slice_seconds > context.seconds_remaining + 1e-9 for action in menu):
        raise ValueError("action outside incumbent, bound, or time mask")
    return menu


def action_scope(action: Action, context: Context) -> tuple:
    """Group comparable actions using features known at selection."""
    load = shape = None
    if context.geometry is not None:
        load = (action.target_k * context.geometry.kit_pieces).bit_length()
        fraction = context.geometry.circle_fraction
        shape = "polygon" if fraction == 0 else "disk" if fraction == 1 else "mixed"
    return (action.engine, action.source_mode, action.variant, action.target_k - context.n,
            action.slice_seconds, load, shape, context.memory_limit_bytes)


class Model(Protocol):
    def score(self, action: Action, context: Context) -> float | None:
        """Return a supported first verified gain rate, or None."""


def probabilities(size: int, preferred: int, exploration: float) -> tuple[float, ...]:
    uniform = exploration / size
    return tuple(uniform + (1 - exploration if i == preferred else 0) for i in range(size))


@dataclass(frozen=True, slots=True)
class Decision:
    menu: tuple[Action, ...]
    context: Context
    selected_index: int
    preferred_index: int
    action_probabilities: tuple[float, ...]
    mode: str
    exploration_rate: float
    reason: str

    @property
    def action(self) -> Action:
        return self.menu[self.selected_index]

    @property
    def propensity(self) -> float:
        return self.action_probabilities[self.selected_index]

    def as_dict(self) -> dict:
        return {**asdict(self), "propensity": self.propensity}


def outcome_at_horizon(action: Action, *, gain: int, seconds: float, censored: bool,
                       time_to_gain: float | None) -> int | None:
    """First gain within the planned slice. None means the outcome is unknown."""
    count(gain, "gain")
    duration = number(seconds, "exposure")
    if type(censored) is not bool:
        raise ValueError("invalid censor flag")
    if gain:
        if time_to_gain is None or number(time_to_gain, "first gain time") > duration:
            raise ValueError("gain needs an observed in-action commit time")
        return gain if time_to_gain <= action.slice_seconds else 0
    if time_to_gain is not None:
        raise ValueError("zero gain has no first commit time")
    return None if censored and duration < action.slice_seconds else 0


class Policy:
    """One instance per serial invocation. Observe each real attempt once."""

    def __init__(self, mode: str, seed: int, *, model: Model | None = None, exploration_rate: float = 0.0):
        if mode not in ("static", "bandit", "learned", "learned-online"):
            raise ValueError("expected static, bandit, learned, or learned-online")
        exploration = number(exploration_rate, "exploration rate")
        if exploration > 1 or (mode == "static" and exploration):
            raise ValueError("invalid exploration for policy")
        if (mode in ("learned", "learned-online")) != (model is not None):
            raise ValueError("a frozen model is required exactly for learned modes")
        if type(seed) is not int:
            raise ValueError("seed must be an integer")
        self._mode = mode
        self._model = model
        self._exploration = exploration
        self._rng = Random(seed)
        self._pending: Decision | None = None
        self._incumbent_floor = 0
        self._history: dict[tuple, tuple[int, int, int]] = {}

    def _preferred(self, menu: tuple[Action, ...], context: Context) -> tuple[int, str]:
        if self._model is not None:
            estimates = [self._model.score(action, context) for action in menu]
            if any(score is None for score in estimates):
                return 0, "missing_support_static"
            scores = [number(value, "model score") for value in estimates]
            if self._mode == "learned-online":
                scores = [self._online_score(action, context, estimate) for action, estimate in zip(menu, scores, strict=True)]
            return max(range(len(menu)), key=scores.__getitem__), self._mode
        if self._mode == "static":
            return 0, "static"

        histories = [self._history.get(action_scope(action, context), (0, 0, 0)) for action in menu]
        for index, (attempts, _, _) in enumerate(histories):
            if attempts == 0:
                return index, "bandit_untried"

        # Charge each attempt for exploration. Censored early misses have no
        # reward label and therefore do not enter the mean's denominator.
        visits = sum(attempts for attempts, _, _ in histories)
        scores = [
            (kits / max(1, observed) + sqrt(2 * log(1 + visits) / attempts)) / action.slice_seconds
            for action, (attempts, observed, kits) in zip(menu, histories)
        ]
        return max(range(len(menu)), key=scores.__getitem__), "bandit_ucb"

    def _online_score(self, action: Action, context: Context, estimate: float) -> float:
        _, observed, kits = self._history.get(action_scope(action, context), (0, 0, 0))
        if not observed:
            return estimate
        prior_kits = estimate * action.slice_seconds
        adjusted = (4 * prior_kits + kits) / (4 + observed)
        limit = max(0.25, prior_kits * 0.5)
        adjusted = min(context.upper - context.n, prior_kits + limit, max(0, prior_kits - limit, adjusted))
        return adjusted / action.slice_seconds

    def choose(self, options: Sequence[Action], context: Context) -> Decision:
        if self._pending is not None or context.n < self._incumbent_floor:
            raise ValueError("decisions require serial observation and a current incumbent")
        menu = validate_menu(options, context)
        preferred, reason = self._preferred(menu, context)
        mass = probabilities(len(menu), preferred, self._exploration)
        selected = preferred
        if self._exploration and self._rng.random() < self._exploration:
            selected = self._rng.randrange(len(menu))
        self._pending = Decision(menu, context, selected, preferred, mass, self._mode, self._exploration, reason)
        return self._pending

    def observe(self, decision: Decision, *, gain: int, seconds: float, censored: bool,
                time_to_gain: float | None = None) -> None:
        if self._pending is not decision or decision is None:
            raise ValueError("expected the live decision exactly once")
        label = outcome_at_horizon(decision.action, gain=gain, seconds=seconds, censored=censored,
                                   time_to_gain=time_to_gain)
        if decision.context.n + gain > decision.context.upper:
            raise ValueError("gain exceeds the decision bound")
        if self._mode in ("bandit", "learned-online"):
            scope = action_scope(decision.action, decision.context)
            attempts, observed, kits = self._history.get(scope, (0, 0, 0))
            self._history[scope] = (attempts + 1, observed + (label is not None), kits + (label or 0))
        self._incumbent_floor = decision.context.n + gain
        self._pending = None
