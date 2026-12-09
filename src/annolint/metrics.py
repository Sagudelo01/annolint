from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence

from .dataset import Dataset
from .text import normalize


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float:
    """Cohen's kappa for two aligned sequences of categorical labels.

    ``a[i]`` and ``b[i]`` are the two annotators' labels for the same item.
    Returns ``nan`` for empty input and ``1.0`` when both annotators used a
    single shared category (agreement is total and chance is undefined).
    """
    if len(a) != len(b):
        raise ValueError("label sequences must have equal length")
    n = len(a)
    if n == 0:
        return math.nan

    observed = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n
    categories = set(a) | set(b)
    count_a = Counter(a)
    count_b = Counter(b)
    expected = sum((count_a[c] / n) * (count_b[c] / n) for c in categories)

    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1.0 - expected)


def krippendorff_alpha(units: Iterable[Sequence[str]]) -> float:
    """Krippendorff's alpha for nominal data.

    ``units`` is an iterable of per-item annotation sequences; each element
    holds the labels assigned to one item by the annotators who saw it. Only
    items with at least two annotations contribute. Returns ``nan`` when no
    such item exists and ``1.0`` under total agreement.
    """
    coincidence: dict[tuple[str, str], float] = defaultdict(float)
    for unit in units:
        values = list(unit)
        m = len(values)
        if m < 2:
            continue
        counts = Counter(values)
        factor = 1.0 / (m - 1)
        for va, ca in counts.items():
            for vb, cb in counts.items():
                pairs = ca * (ca - 1) if va == vb else ca * cb
                if pairs:
                    coincidence[(va, vb)] += factor * pairs

    categories = {v for pair in coincidence for v in pair}
    if not categories:
        return math.nan

    marginals = {
        c: sum(coincidence.get((c, other), 0.0) for other in categories) for c in categories
    }
    total = sum(marginals.values())
    if total < 2:
        return math.nan

    observed_disagreement = sum(
        coincidence.get((a, b), 0.0) for a in categories for b in categories if a != b
    )
    expected_disagreement = (
        sum(marginals[a] * marginals[b] for a in categories for b in categories if a != b)
        / (total - 1)
    )
    if expected_disagreement == 0.0:
        return 1.0
    return 1.0 - observed_disagreement / expected_disagreement


def build_reliability_table(dataset: Dataset) -> dict[str, dict[str, str]]:
    """Group labels by item and annotator.

    Items are keyed by their normalized input, so the same text annotated by
    several people forms one item. When an annotator labels the same item more
    than once, the first label is kept.
    """
    table: dict[str, dict[str, str]] = defaultdict(dict)
    for example in dataset:
        if example.label is None or example.annotator is None:
            continue
        item = normalize(example.input)
        table[item].setdefault(example.annotator, example.label)
    return dict(table)
