from annolint import Dataset, Example
from annolint.checks import ClassImbalanceCheck, LengthCheck, PIICheck
from annolint.models import Severity


def _labeled(*labels: str) -> Dataset:
    return Dataset(Example(input=f"text {i}", label=lab) for i, lab in enumerate(labels))


def test_class_imbalance_flags_skew():
    data = _labeled(*(["a"] * 20 + ["b"]))
    result = ClassImbalanceCheck(ratio_threshold=10).run(data)
    assert len(result.issues) == 1
    assert result.metrics["imbalance_ratio"] == 20.0


def test_class_imbalance_balanced_is_clean():
    data = _labeled("a", "a", "b", "b")
    result = ClassImbalanceCheck().run(data)
    assert result.issues == []
    assert result.metrics["imbalance_ratio"] == 1.0


def test_class_imbalance_needs_two_classes():
    data = _labeled("a", "a")
    result = ClassImbalanceCheck().run(data)
    assert result.issues == []
    assert result.metrics["classes"] == 1


def test_length_flags_empty_and_short():
    data = Dataset(
        [
            Example(input="", id="e"),
            Example(input="hi", id="s"),
            Example(input="a perfectly reasonable sentence", id="ok"),
        ]
    )
    result = LengthCheck(short_tokens=1).run(data)
    severities = {i.example_ids[0]: i.severity for i in result.issues}
    assert severities["e"] is Severity.ERROR
    assert severities["s"] is Severity.WARNING  # single token is short at threshold 1
    assert "ok" not in severities


def test_length_flags_short_at_higher_threshold():
    data = Dataset([Example(input="hi there", id="s"), Example(input="a b c d e", id="ok")])
    result = LengthCheck(short_tokens=2).run(data)
    assert any(i.example_ids == ["s"] and i.severity is Severity.WARNING for i in result.issues)


def test_pii_detects_email_and_valid_card():
    data = Dataset(
        [
            Example(input="reach me at jane.doe@example.com", id="1"),
            Example(input="card 4111 1111 1111 1111 on file", id="2"),
            Example(input="numbers 1234 5678 9012 3456 are random", id="3"),
            Example(input="nothing to see here", id="4"),
        ]
    )
    result = PIICheck().run(data)
    flagged = {i.example_ids[0]: i.details["kinds"] for i in result.issues}
    assert "email" in flagged["1"]
    assert "credit_card" in flagged["2"]  # passes Luhn
    assert "3" not in flagged  # fails Luhn
    assert "4" not in flagged
