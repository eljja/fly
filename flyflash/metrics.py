"""Maximization Pareto utilities and exact fixed-reference hypervolume."""
from functools import lru_cache

import numpy as np


def pareto(points):
    p = np.unique(np.asarray(points, dtype=float), axis=0)
    if not len(p):
        return p
    keep = [not np.any(np.all(p >= row, axis=1) & np.any(p > row, axis=1)) for row in p]
    return p[keep]


def hypervolume(points):
    """Union of axis-aligned boxes from fixed zero reference to each point.

    Values at/below any reference coordinate add zero volume. Reference and
    metric scales come only from the frozen oracle schema, never the results.
    """
    p = np.asarray(points, dtype=float)
    if not p.size:
        return 0.0
    p = pareto(p[np.all(p > 0, axis=1)])
    if not len(p):
        return 0.0

    @lru_cache(maxsize=10000)
    def union(rows, dim):
        if not rows:
            return 0.0
        a = np.array(rows)
        if dim == 1:
            return float(np.max(a[:, 0]))
        levels = np.unique(a[:, 0])
        total, previous = 0.0, 0.0
        for level in levels:
            tail = pareto(a[a[:, 0] >= level, 1:])
            total += (level - previous) * union(tuple(map(tuple, tail)), dim - 1)
            previous = level
        return float(total)

    return union(tuple(map(tuple, p)), p.shape[1])
