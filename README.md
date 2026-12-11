# annolint

[![CI](https://github.com/Sagudelo01/annolint/actions/workflows/ci.yml/badge.svg)](https://github.com/Sagudelo01/annolint/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/annolint.svg)](https://pypi.org/project/annolint/)
[![Python](https://img.shields.io/pypi/pyversions/annolint.svg)](https://pypi.org/project/annolint/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Audit labeled and annotated datasets for quality issues before you train or
evaluate a model on them. annolint reads a dataset, runs a set of checks over
it, and produces a quality report with an overall score. It is a command-line
tool and a small Python library, with no paid services and no required network
calls (an optional guideline linter can use your own LLM API key).

![annolint HTML report](docs/report-screenshot.jpg)

## Quickstart

```bash
pip install annolint

# See it in action on a generated example dataset:
annolint demo

# Audit your own dataset and open the HTML report in your browser:
annolint yourfile.csv
```

Passing a file as the first argument is shorthand for
`annolint check yourfile.csv --open`: it runs the checks, writes an HTML report
and opens it. Run `annolint` with no arguments for a short guide, and
`annolint check --help` for all options.

`annolint demo` writes a small example dataset with deliberate problems, checks
it, and opens an HTML report so you can see what the tool finds. A copy of a
report is committed under [`docs/sample-report.md`](docs/sample-report.md).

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

Reports can be written in other formats with `--format` (`text`, `json`,
`markdown`, `html`) and saved with `--output`:

```bash
annolint check samples/sentiment.jsonl --format html --output report.html
annolint check samples/sentiment.jsonl --format json | jq .score
```

Pass `--open` to write the HTML report and open it in your default browser; the
path defaults to `annolint-report.html` when `--output` is not given.

## Languages

Messages and reports are available in English (the default) and Spanish. Choose
the language with `--lang en|es` on `check` and `demo`, or set the
`ANNOLINT_LANG` environment variable. The system locale is never auto-detected.

```bash
annolint check data.csv --lang es
ANNOLINT_LANG=es annolint demo
```

Only the surrounding text is translated. JSON output, check names and the
individual finding messages stay in English so reports remain machine-readable
and stable for use in CI.

## Checks

| Check | Severity | What it finds |
| --- | --- | --- |
| `exact_duplicates` | warning | Inputs that are identical after normalization |
| `near_duplicates` | warning | Inputs that are highly similar but not identical |
| `label_conflicts` | error | Identical inputs annotated with different labels |
| `near_label_conflicts` | error | Near-identical inputs that disagree on their label |
| `class_imbalance` | warning | A label distribution skewed past a set ratio |
| `length` | error / warning | Empty, very short, or outlier-length inputs |
| `pii` | warning | Emails, phone numbers, SSNs, IPs, and Luhn-valid card numbers |
| `annotator_agreement` | warning | Low inter-annotator agreement and outlier annotators |

Normalization lowercases text, strips accents and collapses whitespace.
Near-duplicate detection compares word n-gram shingles with Jaccard
similarity, using shingle-based blocking so only inputs that already share
n-grams are scored against each other.

## Annotator agreement

When examples carry an `annotator` field and the same input is labeled by more
than one person, annolint treats each distinct input as an item and measures
how much the annotators agree. It reports Krippendorff's alpha (nominal) over
all multiply-annotated items and mean pairwise Cohen's kappa, and keeps
per-annotator statistics: how many items each person labeled, their label
distribution, their mean kappa against others, and how often they side with
the majority. An annotator whose agreement with the majority sits more than one
standard deviation below the group is flagged as an outlier.

```python
from annolint import load_dataset, AnnotatorAgreementCheck

dataset = load_dataset("samples/toxicity.jsonl")
result = AnnotatorAgreementCheck().run(dataset)
print(result.metrics["krippendorff_alpha"])
print(result.metrics["annotators"]["ann_z"])
```

### Dataset shape

annolint handles both common shapes without extra configuration:

- **Aggregated** (one row per item, a single final label): duplicate and
  label-conflict checks flag repeated inputs and contradictory labels.
- **Pre-aggregation** (several rows per item, one per annotator): the same item
  seen by different annotators is not a duplicate, and their disagreement on a
  label is not a conflict. When examples carry an `annotator`, the duplicate and
  conflict checks group by annotator, so cross-annotator repetition is left to
  the agreement check. A single annotator who repeats an input or contradicts
  their own earlier label is still flagged.

## Quality score

Every report carries an overall score from 0 to 100 with a letter grade. The
score is a weighted mean of per-dimension sub-scores over the dimensions that
apply to the dataset:

- **consistency** and **duplication** and **integrity** lose points in
  proportion to the fraction of examples their checks implicate (consistency,
  being error-level, is weighted more heavily).
- **balance** is scored against a uniform label distribution.
- **agreement** follows Krippendorff's alpha, and is only included when the
  dataset has multiple annotators.

```python
from annolint import load_dataset, audit, score_report

report = audit(load_dataset("samples/sentiment.jsonl"))
score = score_report(report)
print(score.overall, score.grade, score.components)
```

Reports render to JSON, Markdown and a standalone HTML page with no external
assets:

```python
from annolint import to_json, to_markdown, to_html

print(to_json(report))
open("report.html", "w").write(to_html(report))
```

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

## Guideline linter (optional)

annolint can also review an annotation guidelines document for ambiguous or
contradictory rules using a large language model. This is the only feature that
makes a network call, it is entirely optional, and the core audit never uses it.

It talks to any OpenAI-compatible chat completions endpoint with your own API
key, read from `ANNOLINT_API_KEY` (or `OPENAI_API_KEY`). The endpoint and model
default to OpenAI but can point anywhere, including a local server:

```bash
export ANNOLINT_API_KEY=sk-...
annolint guidelines samples/guidelines.md

# Or a local OpenAI-compatible server, no data leaves your machine:
export ANNOLINT_API_KEY=ollama
export ANNOLINT_BASE_URL=http://localhost:11434/v1
annolint guidelines samples/guidelines.md --model llama3.1
```

The guidelines text is sent to the endpoint only when you run this command.
Without a key the command exits with an error and makes no request.

## Development

From source with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/Sagudelo01/annolint
cd annolint
uv sync --extra dev
```

```bash
uv run ruff check .
uv run mypy
uv run pytest
```

## License

MIT
