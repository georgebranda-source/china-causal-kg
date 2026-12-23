# Causes of the Hongkong strike: simple version

Open `viewer.html` (needs internet). Built 2026-12-22 from the 1,578 v2 claims, China Mail, May 1925 - April 1926.

## Method
1. Each claim (effect, cause, place and quote) is compared as one text with a list of anchor sentences, using embeddings
   (`qwen3-embedding:8b`). Some anchors state a cause of the strike ("Hongkong workers struck on orders from Canton"); others are
   contrast sentences ("Strikers returned to Hongkong because work was offered").
2. The nearest sentence decides the category. The claim is dropped if that is a contrast sentence, if the similarity is below 0.72,
   or if the effect is placed outside Hongkong, Canton and South China ("China" or no place given is accepted).

All anchors and settings are at the top of `build.py`.

## Result (41 claims)
Canton support 22, Intimidation 13, Communist agitators 4, Shootings 1, Working conditions 1, Anti-foreign sentiment 0.

## Accuracy
Against Claude's own reading, **not yet checked by a person**. The remaining 4 of the 41 claims are ambiguous and not scored.

| | This version | `strike_causes_graph` |
|---|---|---|
| Labels right, May 1925 - Apr 1926 (used for tuning) | 27 of 37 | 30 of 38 |
| Real causes found, same period | 27 of 39 | 30 of 39 |
| Labels right, May - Nov 1926 | 6 of 22 | 7 of 15 |

- Do not use it beyond April 1926 without more work.
- The one Working conditions claim is wrong: it is about tenants not paying rent.
- Read the quotes before citing any count.

## Files
`viewer.html`; `counts.md` (counts at three cut-offs); `claims.csv` (every claim; `category` is empty if dropped);
`build.py` (rebuilds everything in about 3 minutes, needs Ollama and the `v2/` folder).
