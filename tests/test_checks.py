from annolint import (
    Dataset,
    ExactDuplicateCheck,
    LabelConflictCheck,
    NearDuplicateCheck,
    NearLabelConflictCheck,
)
from annolint.models import Example, Severity


def ds(*pairs: tuple[str, str]) -> Dataset:
    return Dataset(
        Example(input=text, label=label, id=f"e{i}") for i, (text, label) in enumerate(pairs)
    )


def test_exact_duplicates_groups_identical_inputs():
    data = ds(("hello world", "a"), ("HELLO   world", "a"), ("different", "b"))
    result = ExactDuplicateCheck().run(data)
    assert len(result.issues) == 1
    assert set(result.issues[0].example_ids) == {"e0", "e1"}
    assert result.metrics["redundant_examples"] == 1


def test_exact_duplicates_clean_dataset():
    data = ds(("one", "a"), ("two", "b"))
    assert ExactDuplicateCheck().run(data).issues == []


def test_near_duplicates_flags_similar_inputs():
    data = ds(
        ("the cat sat quietly on the warm mat", "a"),
        ("the cat sat quietly on the warm rug", "a"),
    )
    result = NearDuplicateCheck(threshold=0.4).run(data)
    assert len(result.issues) == 1
    assert result.issues[0].details["similarity"] > 0


def test_near_duplicates_skips_exact():
    data = ds(("same text here now", "a"), ("same text here now", "a"))
    assert NearDuplicateCheck().run(data).issues == []


def test_label_conflicts_detects_disagreement():
    data = ds(("ambiguous input", "a"), ("ambiguous input", "b"))
    result = LabelConflictCheck().run(data)
    assert len(result.issues) == 1
    assert result.issues[0].severity is Severity.ERROR
    assert result.issues[0].details["labels"] == ["a", "b"]


def test_label_conflicts_agreement_is_clean():
    data = ds(("same", "a"), ("same", "a"))
    assert LabelConflictCheck().run(data).issues == []


def test_near_label_conflict_flags_similar_with_different_labels():
    data = ds(
        ("the service was slow but the food was great", "positive"),
        ("the service was slow but the food was good", "negative"),
    )
    result = NearLabelConflictCheck(threshold=0.4).run(data)
    assert len(result.issues) == 1
    assert result.issues[0].details["labels"] == ["positive", "negative"]


def test_near_label_conflict_same_label_is_clean():
    data = ds(
        ("the service was slow but the food was great", "positive"),
        ("the service was slow but the food was good", "positive"),
    )
    assert NearLabelConflictCheck(threshold=0.4).run(data).issues == []


def test_missing_ids_fall_back_to_position():
    data = Dataset([Example(input="dup"), Example(input="dup")])
    result = ExactDuplicateCheck().run(data)
    assert set(result.issues[0].example_ids) == {"#0", "#1"}


def test_exact_duplicates_ignore_different_annotators():
    data = Dataset(
        [
            Example(input="same item", label="a", id="1", annotator="x"),
            Example(input="same item", label="a", id="2", annotator="y"),
        ]
    )
    assert ExactDuplicateCheck().run(data).issues == []


def test_exact_duplicates_flag_same_annotator_repeat():
    data = Dataset(
        [
            Example(input="same item", label="a", id="1", annotator="x"),
            Example(input="same item", label="a", id="2", annotator="x"),
        ]
    )
    result = ExactDuplicateCheck().run(data)
    assert len(result.issues) == 1
    assert result.issues[0].details["annotator"] == "x"


def test_label_conflicts_ignore_cross_annotator_disagreement():
    data = Dataset(
        [
            Example(input="same item", label="a", id="1", annotator="x"),
            Example(input="same item", label="b", id="2", annotator="y"),
        ]
    )
    assert LabelConflictCheck().run(data).issues == []


def test_label_conflicts_flag_self_contradiction():
    data = Dataset(
        [
            Example(input="same item", label="a", id="1", annotator="x"),
            Example(input="same item", label="b", id="2", annotator="x"),
        ]
    )
    result = LabelConflictCheck().run(data)
    assert len(result.issues) == 1
    assert result.issues[0].details["annotator"] == "x"


def test_near_checks_ignore_different_annotators():
    great = "the service was slow but the food was great"
    good = "the service was slow but the food was good"
    data = Dataset(
        [
            Example(input=great, label="pos", annotator="x"),
            Example(input=good, label="neg", annotator="y"),
        ]
    )
    assert NearDuplicateCheck(threshold=0.4).run(data).issues == []
    assert NearLabelConflictCheck(threshold=0.4).run(data).issues == []
