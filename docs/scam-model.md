# Our scam-message model (prototype)

A second check for job scams, beside the fixed rules. ILMU still reads the job details; this model
only judges whether the wording resembles a scam.

## How it works

- Multinomial Naive Bayes written from scratch: `backend/app/services/scam_model.py`.
- Looks at words and word pairs, groups amounts into small and large, and expands common Malaysian
  chat shorthand (`sy`, `nk`, `dpt`, `x`).
- Runs only when no rule has already raised a warning, and says so only above a 0.7 score.
- Shows the words that stood out, so the warning can be questioned.

## Why have our own

- **Privacy:** this check runs inside our backend. (The message, with identifiers masked, is still
  sent to ILMU to extract the job details.)
- **Cost:** no per-message charge and no extra service.
- **Control:** we choose the examples and can inspect why it fired.

## How good is it

Leave-one-out on the 102 training examples (each judged by a model trained on the other 101):

| | Result |
|---|---|
| Scams caught | 32 of 51 |
| Normal jobs wrongly flagged | 1 of 51 |

Reproduce from `backend/`: `python -m scripts.evaluate_scam_model`

These numbers are **not real-world accuracy**. The examples are synthetic, written by one author,
and the threshold was chosen using this same test. It misses many scams, so no warning never means
a job is safe.

## Next steps

- Collect real scam examples from public advisories, with permission and no personal data.
- Measure on messages written by other people.
- Let workers report a wrong warning.
