# Causes of the Hongkong strike: six-category graph (anchor method v2)

Open `viewer.html` (needs internet). Built 2026-12-22 from the 1,578 v2 claims, China Mail, May 1925 - April 1926.

## What's different
Compared with the first six-category graph (`v2/out/graph_6cat`):
- **Whole claims are matched, not just causes.** Cause, effect, place and quote are compared together with anchor sentences such as
  "Hongkong workers struck on orders from Canton".
- **Contrast sentences** help filter out other strikes, consequences of the strike, and endings.
- **More places count**, such as "the Colony" and "Kuang-tung Province".
- **One layer only**, causes -> strike, as in the first six-category graph. The category definitions are the same; the anchor sentences are new.

## Result (default settings, 44 claims)
Canton support 18, Intimidation 14, Communist agitators 8, Shootings 1, Anti-foreign sentiment 1, Working conditions 0, other 2.

## Accuracy
Measured against Claude's own reading of the claims, **not yet checked by a person**:

| | First version | This version |
|---|---|---|
| Labels right, May 1925 - Apr 1926 (used for tuning) | 13 of 28 | 30 of 38 |
| Labels right, May - Nov 1926 (not used for tuning) | 4 of 20 | 7 of 15 |

Read the quotes before citing any count. The main remaining error is including claims that are not about this strike.

## Files
`viewer.html`, `counts.md` (all settings), `claims.csv` (every claim with its label). These are copies from `v2/out/graph_6cat_v2/`;
to rebuild, run `v2/graph_6cat_v2.py`. Claims to hand-check: `v2/out/graph_6cat_v2/review.csv`. Full evaluation: `v2/anchor_eval/README.md`.
