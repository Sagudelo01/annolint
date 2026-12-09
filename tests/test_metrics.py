import math

from annolint import cohen_kappa, krippendorff_alpha
from annolint.dataset import Dataset
from annolint.metrics import build_reliability_table
from annolint.models import Example


def test_cohen_kappa_perfect_agreement():
    assert cohen_kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0


def test_cohen_kappa_chance_agreement_is_zero():
    # One shared item, one disagreement: observed equals expected.
    assert cohen_kappa(["a"], ["b"]) == 0.0


def test_cohen_kappa_single_category_is_one():
    assert cohen_kappa(["a", "a"], ["a", "a"]) == 1.0


def test_cohen_kappa_empty_is_nan():
    assert math.isnan(cohen_kappa([], []))


def test_krippendorff_alpha_perfect_agreement():
    assert krippendorff_alpha([["a", "a"], ["b", "b"]]) == 1.0


def test_krippendorff_alpha_no_comparable_units_is_nan():
    assert math.isnan(krippendorff_alpha([["a"], []]))


def test_krippendorff_alpha_reference_value():
    # Three-observer worked example from Krippendorff (2011), by unit. The
    # nominal-metric alpha works out to 0.6753 by hand (observed disagreement
    # 7, expected 21.556); single-observer units do not contribute.
    units = [
        ["1", "1"],
        ["2", "2", "3"],
        ["3", "3", "3"],
        ["3", "3", "3"],
        ["2", "2", "2"],
        ["1", "2", "3"],
        ["4", "4", "4"],
        ["1", "1", "2"],
        ["2", "2", "2"],
        ["5", "5"],
        ["1"],
        ["3"],
    ]
    assert math.isclose(krippendorff_alpha(units), 0.6753, abs_tol=0.001)


def test_build_reliability_table_groups_by_input():
    data = Dataset(
        [
            Example(input="hi", label="a", annotator="x"),
            Example(input="HI", label="b", annotator="y"),
            Example(input="bye", label="c", annotator="x"),
        ]
    )
    table = build_reliability_table(data)
    assert table["hi"] == {"x": "a", "y": "b"}
    assert table["bye"] == {"x": "c"}


def test_build_reliability_table_keeps_first_label_per_annotator():
    data = Dataset(
        [
            Example(input="hi", label="a", annotator="x"),
            Example(input="hi", label="b", annotator="x"),
        ]
    )
    assert build_reliability_table(data)["hi"] == {"x": "a"}
