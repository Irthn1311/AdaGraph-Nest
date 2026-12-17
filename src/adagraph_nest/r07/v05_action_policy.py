"""Opt-in parent rules for real actions in the caller's legal menu.

The rules use attributed outcomes within one invocation. A short censored
window does not establish that a search action has stalled at its horizon.
The parent owns variant readiness, source legality and remaining reserves.
"""

from collections import Counter
from collections.abc import Mapping
from re import fullmatch
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .adaptive import Action


DECISION_OBJECTIVES = ("gain_rate", "expected_gain")
_VARIANT_ORDER = {"ils": 0, "base": 1, None: 1, "grid": 2}


def objective_score(objective: str, expected_gain: float, slice_seconds: float) -> float:
    """Score the immediate first-gain proxy on a common legal menu.

    Compare whole policies by independently verified final waste area under a
    matched outer budget. Neither local objective estimates that endpoint.
    """
    return expected_gain / slice_seconds if objective == "gain_rate" else expected_gain


def _scope(action: "Action") -> tuple:
    # Adjacent slice lengths share failure history, but a change in target,
    # import mode or executed search variant is a different intervention.
    return action.engine, action.variant, action.target_k, action.prefer_source, action.source_mode


def guided_actions(menu: tuple["Action", ...], observation: Mapping[str, object]) -> dict:
    """Read scope-bound S8 summaries associated with ready menu entries.

    The parent validates worker identity, scope and source lineage before
    binding a summary to an action. This layer verifies the target and receipt
    shape and uses the association only as a ranking hint.
    """
    bindings = observation.get("guided_actions", {})
    if not isinstance(bindings, Mapping):
        return {}
    ready = {}
    for action in menu:
        summary = bindings.get(action)
        if action.variant is None or not isinstance(summary, Mapping):
            continue
        version, target = summary.get("version"), summary.get("target_k")
        if type(version) is not int or version != 1 or type(target) is not int or target != action.target_k:
            continue
        ids = {key: summary.get(key) for key in ("scope_digest", "receipt_digest")}
        if any(not isinstance(value, str) or not fullmatch("[0-9a-f]{64}", value)
               for value in ids.values()):
            continue
        recommendation = summary.get("recommendation")
        if not isinstance(recommendation, Mapping):
            continue
        role, intent = recommendation.get("role"), recommendation.get("action")
        if not all(isinstance(value, str) and value for value in (role, intent)):
            continue
        ready[action] = {**ids, "role": role, "action": intent}
    return ready


class ActionRules:
    def __init__(self):
        self.incumbent = None
        self.mature_misses = 0
        self._misses = Counter()

    def reset(self, incumbent: int) -> None:
        self.incumbent = incumbent
        self.mature_misses = 0
        self._misses.clear()

    def observe(self, action: "Action", incumbent: int, *, gain: int, mature: bool) -> None:
        if incumbent != self.incumbent:
            return
        if gain:
            self.reset(incumbent + gain)
        elif mature:
            self.mature_misses += 1
            self._misses[_scope(action)] += 1

    def rank(self, menu: tuple["Action", ...], context: Mapping[str, int | float | None],
             objective: str, guides: Mapping["Action", dict]) -> dict["Action", tuple]:
        n = context["n"]
        remaining = context["seconds_remaining"]
        full_slice = max(action.slice_seconds for action in menu)
        ample = remaining is not None and remaining >= 3.0 * full_slice
        tight = remaining is not None and remaining <= 2.0 * full_slice
        guided_increment = any(action.target_k == n + 1 and self._misses[_scope(action)] == 0
                               for action in guides)
        retarget = n > 0 and self.mature_misses >= 2 and ample and not guided_increment
        desired_gap = 2 if retarget else 1
        longer = not tight and (self.mature_misses > 0 or objective == "expected_gain")
        ranks = {}
        for action in menu:
            gap = action.target_k - n
            has_source = action.prefer_source and context["available_source_n"] != 0
            # D6 ILS is the initial preference based on the V0.4 DEV screens.
            # Later mature misses first favor under-tried legal actions at the
            # selected target. Unrecognized variants use stable menu order.
            engine_order = 0 if action.engine == "D6" else 1 if action.engine == "D0" else 2
            ranks[action] = (
                abs(gap - desired_gap), gap,
                self._misses[_scope(action)],
                action not in guides,
                has_source != (n > 0),
                engine_order, _VARIANT_ORDER.get(action.variant, 3),
                -action.slice_seconds if longer else action.slice_seconds,
            )
        return ranks

    def audit(self) -> dict[str, int]:
        return {"mature_misses_since_gain": self.mature_misses}
