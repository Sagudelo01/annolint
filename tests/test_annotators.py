from pathlib import Path

from annolint import AnnotatorAgreementCheck, Dataset, Example

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _item(item_id: str, label: str, annotator: str) -> Example:
    return Example(input=f"item {item_id}", label=label, annotator=annotator, id=item_id)


def test_no_multi_annotation_is_skipped():
    data = Dataset([Example(input="a", label="x", annotator="p")])
    result = AnnotatorAgreementCheck().run(data)
    assert result.issues == []
    assert "no multiply-annotated" in (result.summary or "")


def test_agreement_metrics_present():
    data = Dataset(
        [
            _item("1", "a", "p"),
            _item("1", "a", "q"),
            _item("2", "b", "p"),
            _item("2", "b", "q"),
        ]
    )
    result = AnnotatorAgreementCheck().run(data)
    assert result.metrics["krippendorff_alpha"] == 1.0
    assert result.metrics["multi_annotated_items"] == 2
    assert "p|q" in result.metrics["pairwise_kappa"]


def test_outlier_annotator_is_flagged():
    data = Dataset(_build_outlier_dataset())
    result = AnnotatorAgreementCheck().run(data)
    flagged = [i.details["annotator"] for i in result.issues if "annotator" in i.details]
    assert "ann_z" in flagged
    assert "ann_x" not in flagged


def test_outlier_needs_enough_annotators():
    # Two annotators only: no group to compare an outlier against.
    data = Dataset(
        [
            _item("1", "a", "p"),
            _item("1", "b", "q"),
            _item("2", "a", "p"),
            _item("2", "b", "q"),
            _item("3", "a", "p"),
            _item("3", "b", "q"),
        ]
    )
    result = AnnotatorAgreementCheck().run(data)
    assert all("annotator" not in i.details for i in result.issues)


def test_per_annotator_stats_recorded():
    data = Dataset(_build_outlier_dataset())
    stats = AnnotatorAgreementCheck().run(data).metrics["annotators"]
    assert stats["ann_z"]["majority_agreement"] < stats["ann_x"]["majority_agreement"]
    assert stats["ann_x"]["items"] == 8


def _build_outlier_dataset() -> list[Example]:
    # ann_x and ann_y agree on every item; ann_z disagrees on half.
    plan = {
        "1": ("clean", "clean", "toxic"),
        "2": ("toxic", "toxic", "toxic"),
        "3": ("clean", "clean", "clean"),
        "4": ("toxic", "toxic", "clean"),
        "5": ("clean", "clean", "toxic"),
        "6": ("toxic", "toxic", "toxic"),
        "7": ("clean", "clean", "clean"),
        "8": ("toxic", "toxic", "clean"),
    }
    examples: list[Example] = []
    for item_id, (lx, ly, lz) in plan.items():
        examples.append(_item(item_id, lx, "ann_x"))
        examples.append(_item(item_id, ly, "ann_y"))
        examples.append(_item(item_id, lz, "ann_z"))
    return examples
