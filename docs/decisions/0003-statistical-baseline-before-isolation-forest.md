# ADR 0003: Statistical baseline first, IsolationForest only on top of it

## Status
Accepted (records a choice made in Phase 5; written down on 2026-11-27)

## Context
The platform flags unusual machine-days (production volume per machine and
per day, from `mart_production_daily`). The data is synthetic and there is
no labelled history of real incidents, so no anomaly method can be
validated against ground truth. The risk is to present a model score as if
it were a diagnosis.

## Options considered
1. **IsolationForest alone**: one call to scikit-learn, but its scores are
   hard to explain and depend on an unvalidated contamination estimate.
2. **Statistical baseline alone**: per-machine mean, standard deviation and
   z-score; easy to explain, but blind to combinations of features.
3. **Baseline first, IsolationForest as a second signal** (chosen).

## Decision
`src/factoryflow/scoring.py` always computes the baseline first and writes
it to `anomaly_scores`. IsolationForest is added as a second, separate
signal, and only when there are at least `MIN_ROWS_FOR_ISOLATION_FOREST`
(20) machine-days.

## How the baseline works
- For each machine, the mean and standard deviation of `total_quantity`
  are computed **leave-one-out**: the day being scored is excluded from its
  own reference. A first version included it, which diluted real outliers
  (bug found and fixed in Phase 5, see `docs/backlog.md`).
- A machine-day is flagged when `|z| > 2.5` (`BASELINE_Z_THRESHOLD`).

## How IsolationForest is used
- `IsolationForest(contamination="auto", random_state=42)`: `contamination`
  is left at its documented default `'auto'`, and the fixed random state
  keeps runs reproducible.
- Below 20 rows the model is skipped and the result says so
  (`isolation_forest_ran: false`), instead of returning meaningless scores.

## Consequences
- Every flag can be explained in one sentence ("this day is 2.5 standard
  deviations away from this machine's other days").
- Both signals are illustrative: they point a human to days worth looking
  at; they do not say a machine is malfunctioning.
- The 2.5 threshold and the 20-row minimum are design choices, not values
  tuned on data. Tuning them would require labelled incidents that this
  project does not have.

## Sources
- [scikit-learn documentation, IsolationForest (stable docs, version 1.9.1 at the time of reading; the project pins 1.9.0)](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html)
