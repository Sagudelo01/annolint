# annolint

Audit labeled and annotated datasets for quality issues before you train or
evaluate a model on them. annolint reads a dataset, runs a set of checks over
it, and reports the problems it finds: duplicated examples, contradictory
labels, and more in later releases.

It is a command-line tool and a small Python library. There are no required
network calls and no paid services; an optional guideline linter can use your
own LLM API key, but nothing else does.

## Install

```bash
pip install annolint
```

From source with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/Sagudelo01/annolint
cd annolint
uv sync --extra dev
```

## Usage

```bash
annolint check samples/sentiment.jsonl
```

Datasets can be JSONL, JSON or CSV. Field names are detected from common
aliases (`text`/`input`/`sentence` for the input, `label`/`class`/`category`
for the label, and similar for `id` and `annotator`), so most files work
without configuration. Any field annolint does not recognize is preserved as
metadata on the example.

The command exits with a non-zero status when it finds errors, which makes it
usable as a gate in CI. Pass `--no-fail-on-error` to always exit zero, or
`--near-threshold` to tune how similar two inputs must be to count as near
duplicates.

## Checks

| Check | Severity | What it finds |
| --- | --- | --- |
| `exact_duplicates` | warning | Inputs that are identical after normalization |
| `near_duplicates` | warning | Inputs that are highly similar but not identical |
| `label_conflicts` | error | Identical inputs annotated with different labels |
| `near_label_conflicts` | error | Near-identical inputs that disagree on their label |

Normalization lowercases text, strips accents and collapses whitespace.
Near-duplicate detection compares word n-gram shingles with Jaccard
similarity, using shingle-based blocking so only inputs that already share
n-grams are scored against each other.

## Library

```python
from annolint import load_dataset, audit

dataset = load_dataset("samples/sentiment.jsonl")
report = audit(dataset)

for issue in report.issues:
    print(issue.severity.value, issue.check, issue.message, issue.example_ids)
```

You can run a specific set of checks, each with its own configuration:

```python
from annolint import audit, NearDuplicateCheck, LabelConflictCheck

report = audit(dataset, checks=[NearDuplicateCheck(threshold=0.9), LabelConflictCheck()])
```

## Development

```bash
uv run ruff check .
uv run mypy
uv run pytest
```

## License

MIT
