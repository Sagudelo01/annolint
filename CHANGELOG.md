# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-10

Initial release.

### Added

- Dataset loading for JSONL, JSON and CSV with automatic field detection.
- Duplicate checks: exact and near-duplicate inputs.
- Label-conflict checks: exact and near-identical inputs with disagreeing labels.
- Annotator-aware grouping, so multi-annotator datasets are not flagged as
  duplicates or conflicts.
- Inter-annotator agreement: Krippendorff's alpha, pairwise Cohen's kappa, and
  per-annotator statistics with outlier detection.
- Quality checks: class imbalance, empty/short/outlier-length inputs, and basic
  PII patterns with Luhn validation for card numbers.
- Overall quality score with a per-dimension breakdown.
- Reports in text, JSON, Markdown and standalone HTML.
- Optional guideline linter over any OpenAI-compatible endpoint, using the
  user's own API key. It is the only feature that makes a network call.

[0.1.0]: https://github.com/Sagudelo01/annolint/releases/tag/v0.1.0
