# annolint report

- Dataset: `samples/sentiment.jsonl`
- Examples: 12
- Quality score: **57/100 (F)**
- Issues: 3 error, 4 warning, 0 info

## Score breakdown

| Dimension | Score |
| --- | --- |
| consistency | 38 |
| duplication | 58 |
| integrity | 100 |
| balance | 50 |

## Checks

### exact_duplicates

- **warning** 2 examples share an identical input (s1, s4)
- **warning** 2 examples share an identical input (s5, s9)

### near_duplicates

- **warning** inputs are 89% similar (s1, s6)
- **warning** inputs are 89% similar (s4, s6)

### label_conflicts

- **error** identical input labeled 2 different ways: negative, neutral (s5, s9)

### near_label_conflicts

- **error** 89%-similar inputs disagree: 'positive' vs 'negative' (s1, s6)
- **error** 89%-similar inputs disagree: 'positive' vs 'negative' (s4, s6)

### class_imbalance
_3 classes, imbalance 3.0:1_

No issues.

### length

No issues.

### pii

No issues.

### annotator_agreement
_no multiply-annotated items to measure agreement_

No issues.

