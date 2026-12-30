# Accuracy Evaluation vs Readiness (W0)

Readiness is "service dependencies respond". Accuracy is "the Risk Core's
decisions are valid on an independent sample". They are separate release gates.

## Accuracy targets (evaluated W15–16, harness built W3–4)

- High-risk scam recall >= 97% on an independent, representative Urdu /
  Roman-Urdu / English test set.
- False-positive rate <= 2% at the operating threshold.
- Calibration error (ECE) <= 0.05 on held-out data.
- Abstain (`inconclusive`) when evidence is weak; never force low/high.
- Subgroup gap <= 5 points (language, script, age, device tier).
- Human-review agreement on sampled high-risk verdicts >= 90%.

## Required reporting

Every accuracy report includes: dataset source, collection period, label
protocol, class balance (scam / benign by language and channel), confidence
intervals (Wilson for recall/FP), model/ruleset/policy versions, abstention
rate, and calibration curve. Test set is frozen before training and never used
for threshold tuning.

## Zero-cost evaluation

Labels come from public scam-awareness posts, partner/NGO samples, and
consenting campus volunteers. Synthetic Roman-Urdu lures generated locally.
No paid APIs or commercial AI services.

## Gate separation

- `pytest` readiness: service boots, `/readyz` reports dependencies.
- `accuracy` job: only passes when the frozen evaluation report meets targets.
- A green readiness run never implies accuracy; a fast response never implies
  a correct verdict.
