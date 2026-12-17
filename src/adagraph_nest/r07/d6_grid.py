"""A mutable bounding-box grid for the D6 floating-point proxy."""

from math import floor, sqrt

from .continuous import _GAP, _Layout, _check_time, _pair_penalty


class GridLayout(_Layout):
    """Skip proxy pairs known to contribute zero. Final geometry stays exact."""

    def __init__(self, problem, poses, vertices, deadline, profile=None):
        self._profile = profile
        self._step = max(96.0, sqrt(problem.L * problem.W / len(poses)) / 2)
        self._cells = {}
        self._large = set()
        self._positions = []
        super().__init__(problem, poses, vertices, deadline)

    def _keys(self, footprint, pad):
        x0, y0, x1, y1 = footprint.bounds
        left, bottom, right, top = (floor(value / self._step)
                                    for value in (x0-pad, y0-pad, x1+pad, y1+pad))
        if (right-left+1) * (top-bottom+1) > 64:
            return None
        return tuple((x, y) for x in range(left, right+1) for y in range(bottom, top+1))

    def _insert(self, idx, keys):
        if keys is None:
            self._large.add(idx)
        else:
            for key in keys:
                self._cells.setdefault(key, set()).add(idx)

    def _query(self, i, shape, deadline):
        _check_time(deadline)
        while len(self._positions) < len(self.shapes):
            _check_time(deadline)
            idx = len(self._positions)
            keys = self._keys(self.shapes[idx], 0)
            self._insert(idx, keys)
            self._positions.append(keys)
        query_keys = self._keys(shape, _GAP + 1.0e-7)
        if query_keys is None:
            return range(len(self.shapes))
        possible = set(self._large)
        for key in query_keys:
            possible.update(self._cells.get(key, ()))
        return sorted(possible - {i})

    def _score_pairs(self, i, shape, indices, deadline):
        result = {}
        count = 0
        for j in indices:
            _check_time(deadline)
            if j != i:
                count += 1
                penalty = _pair_penalty(shape, self.shapes[j])
                if penalty:
                    result[j] = penalty
        if self._profile is not None:
            self._profile.count("proxy_pairs_scanned", count)
            self._profile.count("proxy_pairs_positive", len(result))
        return result

    def incident(self, i, shape, deadline):
        if self._profile is None:
            return self._score_pairs(i, shape, self._query(i, shape, deadline), deadline)
        indices = self._profile.measure("grid_lookup", self._query, i, shape, deadline)
        return self._profile.measure("incident", self._score_pairs, i, shape, indices, deadline)

    def move(self, i, pose, shape, wall, pairs, deadline):
        super().move(i, pose, shape, wall, pairs, deadline)
        if i < len(self._positions):
            previous = self._positions[i]
            current = self._keys(shape, 0)
            if previous != current:
                if previous is None:
                    self._large.remove(i)
                else:
                    for key in previous:
                        members = self._cells[key]
                        members.remove(i)
                        if not members:
                            del self._cells[key]
                self._insert(i, current)
                self._positions[i] = current
        if self._profile is not None:
            self._profile.count("accepted_moves")

    def near(self, deadline):
        near = super().near(deadline)
        if near and self._profile is not None:
            self._profile.count("strict_checks_started")
        return near
