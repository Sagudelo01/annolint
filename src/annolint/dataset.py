from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from .models import Example

INPUT_KEYS = ("input", "text", "sentence", "content", "prompt", "question")
LABEL_KEYS = ("label", "class", "category", "target", "answer", "gold")
ID_KEYS = ("id", "uid", "example_id", "_id")
ANNOTATOR_KEYS = ("annotator", "worker", "annotator_id", "rater", "user")


class DatasetError(ValueError):
    """Raised when a dataset cannot be parsed into examples."""


class Dataset:
    """An ordered collection of :class:`Example` records."""

    def __init__(self, examples: Iterable[Example], *, source: str | None = None) -> None:
        self.examples: list[Example] = list(examples)
        self.source = source

    def __len__(self) -> int:
        return len(self.examples)

    def __iter__(self) -> Iterator[Example]:
        return iter(self.examples)

    def __getitem__(self, index: int) -> Example:
        return self.examples[index]

    @property
    def labels(self) -> list[str]:
        return [e.label for e in self.examples if e.label is not None]

    @property
    def annotators(self) -> list[str]:
        return sorted({e.annotator for e in self.examples if e.annotator is not None})


def _first_present(row: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return str(key)
    return None


def _row_to_example(row: dict[str, Any], index: int) -> Example:
    input_key = _first_present(row, INPUT_KEYS)
    if input_key is None:
        raise DatasetError(
            f"Row {index + 1} has no text column. annolint looks for a column named one of: "
            f"{', '.join(INPUT_KEYS)}. Rename your text column to one of these."
        )
    label_key = _first_present(row, LABEL_KEYS)
    id_key = _first_present(row, ID_KEYS)
    annotator_key = _first_present(row, ANNOTATOR_KEYS)

    consumed = {input_key, label_key, id_key, annotator_key}
    metadata = {k: v for k, v in row.items() if k not in consumed}

    return Example(
        input=str(row[input_key]),
        label=None if label_key is None else str(row[label_key]),
        id=None if id_key is None else str(row[id_key]),
        annotator=None if annotator_key is None else str(row[annotator_key]),
        metadata=metadata,
    )


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise DatasetError(f"{path}:{line_no}: invalid JSON ({exc.msg})") from exc
    return rows


def _load_json(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        for key in ("data", "examples", "records", "rows"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if not isinstance(data, list):
        raise DatasetError(f"{path}: expected a JSON array of records")
    return data


def _load_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


_LOADERS = {
    ".jsonl": _load_jsonl,
    ".ndjson": _load_jsonl,
    ".json": _load_json,
    ".csv": _load_csv,
}


def load_dataset(path: str | Path) -> Dataset:
    """Load a dataset from a ``.jsonl``, ``.json`` or ``.csv`` file.

    Field names are detected from a small set of common aliases, so most
    datasets load without configuration. Unrecognized fields are kept as
    metadata on each example.
    """
    path = Path(path)
    if not path.exists():
        raise DatasetError(
            f"Could not find a dataset file at '{path}'. Check the path and try again."
        )

    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        supported = ", ".join(sorted(_LOADERS))
        raise DatasetError(
            f"Cannot read '{path.name}'. annolint supports these file types: {supported}. "
            "Convert or rename your file to one of these."
        )

    rows = loader(path)
    if not rows:
        raise DatasetError(f"The dataset '{path}' is empty, it has no records to check.")

    examples = [_row_to_example(row, i) for i, row in enumerate(rows)]
    return Dataset(examples, source=str(path))
