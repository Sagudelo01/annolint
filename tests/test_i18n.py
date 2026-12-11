import pytest

from annolint import Dataset, Example, audit, resolve_lang, to_html, to_markdown, translate
from annolint.i18n import CATALOG, SUPPORTED_LANGS
from annolint.models import Severity


def test_every_key_exists_in_both_languages():
    en_keys = set(CATALOG["en"])
    es_keys = set(CATALOG["es"])
    assert en_keys == es_keys, en_keys.symmetric_difference(es_keys)


def test_all_supported_languages_present():
    assert set(SUPPORTED_LANGS) <= set(CATALOG)


def test_severity_and_dimension_keys_covered():
    for sev in Severity:
        assert f"severity.{sev.value}" in CATALOG["en"]
    for dim in ("consistency", "duplication", "integrity", "balance", "agreement"):
        assert f"dimension.{dim}" in CATALOG["en"]


def test_translate_formats_params():
    assert "report.html" in translate("cli.wrote_report", "en", fmt="html", path="report.html")
    assert translate("report.issues", "es") == "Problemas"


def test_translate_unknown_lang_falls_back_to_english():
    assert translate("report.issues", "de") == translate("report.issues", "en")


def test_resolve_lang_priority(monkeypatch):
    monkeypatch.delenv("ANNOLINT_LANG", raising=False)
    assert resolve_lang("es") == "es"
    assert resolve_lang(None) == "en"  # no env, no auto-detection of the system locale
    monkeypatch.setenv("ANNOLINT_LANG", "es")
    assert resolve_lang(None) == "es"
    assert resolve_lang("en") == "en"  # explicit wins over env


def test_resolve_lang_ignores_unsupported(monkeypatch):
    monkeypatch.setenv("ANNOLINT_LANG", "fr")
    assert resolve_lang(None) == "en"


def _report():
    data = Dataset(
        [
            Example(input="same text", label="a", id="1"),
            Example(input="same text", label="b", id="2"),
        ]
    )
    return audit(data)


@pytest.mark.parametrize("lang", list(SUPPORTED_LANGS))
def test_reports_render_without_missing_keys(lang):
    report = _report()
    md = to_markdown(report, lang=lang)
    html = to_html(report, lang=lang)
    assert md and html.startswith("<!doctype html>")


def test_spanish_markdown_uses_spanish_labels():
    md = to_markdown(_report(), lang="es")
    assert "Puntuación de calidad" in md
    assert "Comprobaciones" in md
    assert "exact_duplicates" in md  # check names stay untranslated
