"""Pick a sample of sittings spread evenly across sessions and dates. Pure functions."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

from atlas.scrape.eparlib import SittingItem

T = TypeVar("T")


def evenly(seq: Sequence[T], n: int) -> list[T]:
    """n elements spaced evenly from first to last (all of them if n >= len)."""
    if n <= 0 or not seq:
        return []
    if n >= len(seq):
        return list(seq)
    if n == 1:
        return [seq[len(seq) // 2]]
    step = (len(seq) - 1) / (n - 1)
    return [seq[round(i * step)] for i in range(n)]


def allocate(sizes: Sequence[int], n: int) -> list[int]:
    """Split n across groups in proportion to size (largest remainder), at least 1 each
    when n allows, never more than a group holds."""
    total = sum(sizes)
    if n >= total:
        return list(sizes)
    floor_one = n >= len(sizes)
    shares = [n * s / total for s in sizes]
    alloc = [max(1 if floor_one and s else 0, int(x)) for s, x in zip(sizes, shares, strict=True)]
    alloc = [min(a, s) for a, s in zip(alloc, sizes, strict=True)]
    order = sorted(range(len(sizes)), key=lambda i: shares[i] - int(shares[i]), reverse=True)
    while sum(alloc) < n:
        for i in order:
            if sum(alloc) < n and alloc[i] < sizes[i]:
                alloc[i] += 1
    while sum(alloc) > n:
        i = max(range(len(alloc)), key=lambda j: (alloc[j] - shares[j], alloc[j]))
        alloc[i] -= 1
    return alloc


def stratified_sample(items: Sequence[SittingItem], n: int) -> list[SittingItem]:
    """About n sittings: allocated across sessions by sitting count, evenly by date within each."""
    by_date = sorted(items, key=lambda i: (i.date, i.uuid))
    sessions: dict[str, list[SittingItem]] = {}
    for item in by_date:
        sessions.setdefault(item.session, []).append(item)
    groups = sorted(sessions.values(), key=lambda g: g[0].date)
    counts = allocate([len(g) for g in groups], n)
    picked = [it for g, k in zip(groups, counts, strict=True) for it in evenly(g, k)]
    return sorted(picked, key=lambda i: (i.date, i.uuid))


def match_by_date(
    wanted: Sequence[SittingItem], candidates: Sequence[SittingItem]
) -> list[SittingItem]:
    """Candidates (e.g. Hindi items) whose sitting date equals one of `wanted`."""
    dates = {w.date for w in wanted}
    return sorted((c for c in candidates if c.date in dates), key=lambda i: (i.date, i.uuid))
