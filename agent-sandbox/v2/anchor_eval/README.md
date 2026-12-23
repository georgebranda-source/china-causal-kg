# Making the anchor method work: evaluation (2026-12-22)

## Problem
In `out/graph_6cat` most labels in three categories were wrong. Causes that are themselves strikes or labour events sit close to
anchors that mention workers, and the scope rule let in other strikes, consequences and endings.

## Labels used for scoring
- **Tuning set:** all 1,578 v2 claims (May 1925 - Apr 1926). Claude read a pool of 446 (effect similarity >= 0.60 or a strike keyword)
  and coded 48 as in scope, 39 of them with one of the six categories (`codes_v2.txt`). 24 ambiguous claims are not scored. Claims
  outside the pool count as out of scope, unread.
- **Test set:** 1,565 v1 claims from May - Nov 1926, a period v2 does not cover, using the coding of 2026-11-11
  (`v1/analysis/strike_causes`), mapped to the six categories. 22 in scope, 17 with a category.
- Both were coded by Claude, not by the user. Where a claim fits two categories, either counts as right.

## Results (category labels: right / assigned, of all that should be found)

| Set-up | Tuning | F1 | Test | F1 |
|---|---|---|---|---|
| Original method | 13/28 of 39 | 0.39 | 4/20 of 17 | 0.22 |
| Original, thresholds tuned | 17/35 of 39 | 0.46 | 5/25 of 17 | 0.24 |
| + contrast anchors | 20/28 of 39 | 0.60 | 5/20 of 17 | 0.27 |
| + reason/outcome instructions | 20/32 of 39 | 0.56 | 7/17 of 17 | 0.41 |
| Whole claim matched to whole-claim anchors | 22/38 of 39 | 0.57 | 6/22 of 17 | 0.31 |
| **Final: whole claim + quote, combined scope score** | 30/38 of 39 | 0.78 | 7/15 of 17 | 0.44 |
| Final, thresholds chosen by 5-fold cross-validation | 27/39 of 39 | 0.69 | | |

The 0.69 is the fairer figure for the tuning period; 0.78 is fitted. Even 0.69 is somewhat optimistic, because the second round of
anchors and the wider place list were written after looking at errors on the same claims.

## What helped
1. Matching the whole claim with its quote. Given that a claim is in scope, this alone picks an accepted category for 97% of the
   tuning claims.
2. Contrast anchors for things that are not causes of this strike.
3. A combined scope score (average precision 0.71, best single score 0.59, both on the tuning set).
4. A wider place filter ("the Colony", "Kuang-tung Province", "Cheung Chau", Macao, "China").

## Limits
- The test set is small: one more correct label moves its score by about 6 points. Test scores were printed for the earlier set-ups while
  the work was going on, but every choice was made on the tuning set.
- The test coding asked slightly different questions and did not code why people joined in 1926, so some "wrong" test labels may be
  acceptable. It was not corrected after seeing the results.
- Scope is still the weak point, above all for claims that never name the strike ("trade is paralysed", "the present trouble").

## Files
`pool.txt`, `pool_ids.txt`, `codes_v2.txt` (labels); `anchors_v3.py`, `anchors_v4.py` (anchors; v4 is final); `experiment.py`,
`setup.py`, `setup2.py`, `run1.py` - `run4.py` (experiments); `run1.log`; `locked.json` (final settings); `cache/` (embeddings, not for git).
