import json

import pytest

from annolint import load_dataset
from annolint.dataset import DatasetError


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return path


def test_load_jsonl_detects_fields(tmp_path):
    path = _write(
        tmp_path / "d.jsonl",
        [
            {"id": "1", "text": "hello", "label": "greeting", "annotator": "a"},
            {"id": "2", "text": "bye", "label": "farewell", "annotator": "b"},
        ],
    )
    data = load_dataset(path)
    assert len(data) == 2
    assert data[0].input == "hello"
    assert data[0].label == "greeting"
    assert data[0].annotator == "a"
    assert data.annotators == ["a", "b"]


def test_alternative_field_aliases(tmp_path):
    path = _write(tmp_path / "d.jsonl", [{"sentence": "x", "category": "c"}])
    data = load_dataset(path)
    assert data[0].input == "x"
    assert data[0].label == "c"


def test_unknown_fields_become_metadata(tmp_path):
    path = _write(tmp_path / "d.jsonl", [{"text": "x", "label": "c", "source": "wiki"}])
    data = load_dataset(path)
    assert data[0].metadata == {"source": "wiki"}


def test_csv_loading(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("text,label\nhello,a\nworld,b\n", encoding="utf-8")
    data = load_dataset(path)
    assert [e.label for e in data] == ["a", "b"]


def test_json_array_with_wrapper_key(tmp_path):
    path = tmp_path / "d.json"
    path.write_text(json.dumps({"data": [{"text": "x", "label": "c"}]}), encoding="utf-8")
    data = load_dataset(path)
    assert len(data) == 1


def test_missing_file(tmp_path):
    with pytest.raises(DatasetError, match="Could not find"):
        load_dataset(tmp_path / "nope.jsonl")


def test_unsupported_extension(tmp_path):
    path = tmp_path / "d.txt"
    path.write_text("x", encoding="utf-8")
    with pytest.raises(DatasetError, match="supports these file types"):
        load_dataset(path)


def test_missing_input_field(tmp_path):
    path = _write(tmp_path / "d.jsonl", [{"label": "c"}])
    with pytest.raises(DatasetError, match="no text column"):
        load_dataset(path)
