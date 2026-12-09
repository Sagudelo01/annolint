from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from ..dataset import Dataset
from ..models import CheckResult, Example
from ..text import normalize, shingles


def example_ref(example: Example, index: int) -> str:
    """A stable identifier for an example, falling back to its position."""
    return example.id if example.id is not None else f"#{index}"


def different_annotators(a: Example, b: Example) -> bool:
    """True when both examples name an annotator and the two differ.

    Used to tell genuine duplication from the same item being seen by several
    annotators, which is the agreement check's concern rather than a defect.
    """
    return a.annotator is not None and b.annotator is not None and a.annotator != b.annotator


@dataclass
class Blocking:
    """Precomputed signatures and candidate pairs for similarity checks."""

    normals: list[str]
    signatures: list[set[str]]
    candidates: list[tuple[int, int]]


def build_blocking(dataset: Dataset, shingle_size: int) -> Blocking:
    """Index examples by shared word n-grams and return candidate pairs.

    Only examples that share at least one shingle become candidates, which
    keeps similarity scoring near-linear on datasets without heavy overlap.
    """
    normals: list[str] = []
    signatures: list[set[str]] = []
    index_by_shingle: dict[str, list[int]] = defaultdict(list)

    for index, example in enumerate(dataset):
        normal = normalize(example.input)
        sig = shingles(normal, shingle_size)
        normals.append(normal)
        signatures.append(sig)
        for shingle in sig:
            index_by_shingle[shingle].append(index)

    candidates: set[tuple[int, int]] = set()
    for members in index_by_shingle.values():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                candidates.add((members[i], members[j]))

    return Blocking(normals=normals, signatures=signatures, candidates=sorted(candidates))


@runtime_checkable
class Check(Protocol):
    name: str

    def run(self, dataset: Dataset) -> CheckResult: ...
