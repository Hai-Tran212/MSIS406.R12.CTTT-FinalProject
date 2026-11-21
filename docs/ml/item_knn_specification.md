# SCOPE-003: fixed LSO ItemKNN development experiment

M1 delegated implementation to M2; the user authorized the complete producer
and handoff task on 20 November 2026. This additive stage preserves H03,
History, preparation, protocol, catalog and the 78 frozen users. M3 independently
replays after delivery. No intermediate owner approval is required.

## Prospectively frozen method

One configuration: `configs/item_knn.yaml`, version 1.0.0. Build binary item
support n_i and directed off-diagonal cooccurrences c_ij from all positive
training pairs. For scoring user u and source i in that user's history:

`c_minus = c_ij - 1[j in H_u]`, `ni_minus = n_i - 1`,
`nj_minus = n_j - 1[j in H_u]`.

Retain positive peer counts and degrees. Similarity is
`c_minus / (sqrt(ni_minus * nj_minus) + 10)`.
Quantize each similarity with HALF_UP rounding at 1e-9 to a signed 64-bit
integer. Rank neighbors by this integer descending then raw target product ID
ascending; select 50 **per (user, source item), after leave-out**. Sum retained
integers per user/target; rank by integer sum then raw product ID. Zero-quantized
edges do not provide recommendations. No diagonal edges; repeat/seen targets
remain eligible. This is a disclosed peer-only variant, not a leakage fix.
Denominator regularization is not Koren's support-multiplier shrinkage.

Select at most m=min(10,catalog size) KNN candidates. Fill from global weighted
popularity without duplicates. KNN rank r receives ordinal score 2m-r+1;
fallback receives m-r+1 using its original global popularity rank. The top m
popular items suffice even after removing at most h selected KNN duplicates.
Scores encode priority, not purchase probabilities. Persist raw integer scores
and source attribution separately.

No tuning or alternative model selection on holdout. Correctness fixes require
recorded version/attempt changes; low quality is not a reason to change config.
This prospective freeze is not a blind preregistration: development holdout
aggregates and three-method results have already been examined.

## Workload and reproduction

Keep 100k interaction and 1M conservative evaluation-user/catalog pair caps.
Before the training self-join, compute sum d_u(d_u-1) and reject above 1M.
Before history/edge expansion, sum graph outdegrees over requested histories
and reject above 1M. Guards limit rows, not time/RAM. Do not trim data to pass.
Persist item support, directed cooccurrences, popularity scores, retained
per-user/source neighbors, selected recommendation diagnostics, predictions
and per-user metrics. Read-back validates statistics against training data,
recreates ranking from persisted statistics and recomputes evaluation.
Labels are inputs only to evaluation and subsequent descriptive analysis.

## Analysis plan frozen before ItemKNN quality is observed

RQ1: compare fixed non-personalized, history, peer-neighborhood and latent-factor
methods on unchanged MAP@10, macro Recall@10 and full-catalog coverage.
RQ2: report recovery separately for the 30 seen and 70 unseen eligible labels
for all four methods; distinguish these pooled counts from macro recall.
Also attribute ItemKNN recommendations/hits to KNN versus fallback.
RQ3: compute per-user pairwise top-10 set Jaccard. This is overlap, not ranking
quality or catalog concentration.

For all six method pairs, paired user bootstrap (B=10000, seed=42), common
resampled user indices across methods; percentile 95% intervals for MAP and
Recall differences. Conditional on this selected cohort/fitted models, these
exploratory intervals omit cohort/training uncertainty and receive no
multiple-comparison correction. Do not claim general superiority or causal
discovery. Retain all results, including zero/negative differences.

## Delivery and stop boundary

Commit specification/config before producer. Run from committed clean source;
separate persisted read-back, clean receiver checks, Git source publication and
data-only overlay precede H04 handoff. Historical receipts remain immutable.
M3 replay/ACK remains pending until M3 supplies evidence. If a validated producer
is unavailable by end of 21 November, retain the three-method submission and
record ItemKNN as unfinished; 23–25 November is correctness buffer.
