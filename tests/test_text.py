from annolint.text import jaccard, normalize, shingles


def test_normalize_collapses_whitespace_and_case():
    assert normalize("  The   QUICK brown  ") == "the quick brown"


def test_normalize_strips_accents():
    assert normalize("Café RÉSUMÉ") == "cafe resume"


def test_shingles_window():
    assert shingles("one two three four", size=3) == {"one two three", "two three four"}


def test_shingles_shorter_than_window():
    assert shingles("one two", size=3) == {"one two"}


def test_jaccard_bounds():
    assert jaccard(set(), set()) == 1.0
    assert jaccard({"a"}, set()) == 0.0
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0
    assert jaccard({"a", "b"}, {"b", "c"}) == 1 / 3
