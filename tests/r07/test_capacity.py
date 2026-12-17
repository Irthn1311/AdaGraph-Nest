from dataclasses import replace
from itertools import product

import pytest

from adagraph_nest.r07.capacity import CapacityScope, quota_capacity
from adagraph_nest.r07.problem import ContractError


def test_T08_cut_and_cross_clique_conflict():
    scope = CapacityScope("instance", "policy", "fixed", "pool", "branch", 1, (1, 1))
    with pytest.raises(ContractError, match="pairwise"):
        quota_capacity(scope, (0, 1, 0), ((0, 1, 2),), frozenset({(0, 1), (1, 2)}))
    cut = quota_capacity(scope, (0, 1), ((0, 1),), frozenset({(0, 1)}))
    assert cut.status == "CUT_UNSAT"
    assert cut.cut_capacity == cut.flow == 1 < cut.demand
    assert (cut.cut_types, cut.cut_cliques) == ((0, 1), (0,))
    relaxed = quota_capacity(scope, (0, 1), ((0,), (1,)), frozenset({(0, 1)}))
    assert relaxed.status == "SATURATED"
    assert relaxed.scope_digest != cut.scope_digest
    assert quota_capacity(
        scope, (0, 1), ((0,), (1,)), frozenset(), augmentation_limit=1
    ).status == "UNKNOWN"


def test_T17_sink_residual_connects_free_slot():
    scope = CapacityScope("instance", "policy", "fixed", "pool", "branch", 1, (1,))
    result = quota_capacity(scope, (0, 0), ((0,), (1,)), frozenset())
    assert result.status == "SATURATED"
    assert result.supported == {(0, 0), (0, 1)}
    expanded = quota_capacity(replace(scope, pool_digest="expanded"), (0, 0), ((0,), (1,)), frozenset())
    assert result.scope_digest != expanded.scope_digest


def test_T09_support_matches_exhaustive_assignment():
    eligible = ((0, 1), (0,), (0, 1, 2), (1, 2))
    pose_types = []
    cliques = []
    for types in eligible:
        cliques.append(tuple(range(len(pose_types), len(pose_types) + len(types))))
        pose_types.extend(types)
    pairs = frozenset((a, b) for clique in cliques for a in clique for b in clique if a < b)
    assignments = list(product(*[(-1, *types) for types in eligible]))
    for deficits in product(range(3), repeat=3):
        scope = CapacityScope("instance", "policy", "fixed", "pool", "branch", 1, deficits)
        result = quota_capacity(scope, tuple(pose_types), tuple(cliques), pairs)
        matches = [a for a in assignments if tuple(a.count(i) for i in range(3)) == deficits]
        if matches:
            assert result.status == "SATURATED"
            assert result.supported == {(i, j) for a in matches for j, i in enumerate(a) if i >= 0}
        else:
            assert result.status == "CUT_UNSAT"
            assert result.cut_capacity < sum(deficits)
