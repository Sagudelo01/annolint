from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from .i18n import DEFAULT_LANG, translate
from .models import Example

INPUT_KEYS = ("input", "text", "sentence", "content", "prompt", "question")
LABEL_KEYS = ("label", "class", "category", "target", "answer", "gold")
ID_KEYS = ("id", "uid", "example_id", "_id")
ANNOTATOR_KEYS = ("annotator", "worker", "annotator_id", "rater", "user")


class DatasetError(ValueError):
    """Raised when a dataset cannot be parsed into examples.

    The error carries a message ``key`` and ``params`` so the CLI can render it
    in the user's language; its string form is the English message.
    """

    def __init__(self, key: str, **params: object) -> None:
        self.key = key
        self.params = params
        super().__init__(translate(key, DEFAULT_LANG, **params))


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
        raise DatasetError("error.no_text_column", row=index + 1, columns=", ".join(INPUT_KEYS))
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
                raise DatasetError(
                    "error.invalid_json", path=path, line=line_no, detail=exc.msg
                ) from exc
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
        raise DatasetError("error.expected_json_array", path=path)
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
        raise DatasetError("error.file_not_found", path=path)

    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        raise DatasetError(
            "error.unsupported_format", name=path.name, supported=", ".join(sorted(_LOADERS))
        )

    rows = loader(path)
    if not rows:
        raise DatasetError("error.empty_dataset", path=path)

    examples = [_row_to_example(row, i) for i, row in enumerate(rows)]
    return Dataset(examples, source=str(path))
