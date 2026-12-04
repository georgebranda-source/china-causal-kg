"""Claim-level soft F1 for v3 extraction, plus the text feedback given to the GEPA teacher (see v3/GEPA_PLAN.md §3-4).

1. A predicted claim whose quote, cause or effect is not verbatim in the article (whitespace collapsed only) is invalid:
   it counts as a prediction but scores 0 against every gold claim.
2. Pair score = mean of token F1 on stripped (lowercase, no punctuation) cause and effect.
3. One-to-one Hungarian matching; pairs under MIN_PAIR are unmatched. Soft P = sum/|pred|, soft R = sum/|gold|.
"""
import difflib
import re
from collections import Counter

from scipy.optimize import linear_sum_assignment

MIN_PAIR = 0.2


def ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def toks(s):
    return re.sub(r"[^\w\s]", " ", (s or "").lower()).split()


def tok_f1(a, b):
    a, b = toks(a), toks(b)
    if not a and not b:
        return 1.0
    common = sum((Counter(a) & Counter(b)).values())
    if not common:
        return 0.0
    p, r = common / len(a), common / len(b)
    return 2 * p * r / (p + r)


def is_empty(c):
    return not any(ws(c.get(k)) for k in ("quote", "cause", "effect"))


def invalid_reason(c, text):
    t = ws(text)
    bad = [k for k in ("quote", "cause", "effect") if not ws(c.get(k)) or ws(c.get(k)) not in t]
    return f"not verbatim: {', '.join(bad)} not found in article" if bad else None


def pair_score(p, g):
    return (tok_f1(p.get("cause"), g["cause"]) + tok_f1(p.get("effect"), g["effect"])) / 2


def delta(pred, gold):
    """Words the prediction added / dropped relative to gold, in order, grouped by contiguous run."""
    a, b = toks(pred), toks(gold)
    added, dropped = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            added.append(" ".join(a[i1:i2]))
        if op in ("replace", "insert"):
            dropped.append(" ".join(b[j1:j2]))
    return added, dropped


def fmt(c):
    return f'quote: "{ws(c.get("quote"))}" | cause: "{ws(c.get("cause"))}" | effect: "{ws(c.get("effect"))}"'


def why(g):
    r = ws(g.get("reasoning"))
    return f"\n      annotator's reasoning: {r}" if r else ""


def score_article(text, gold, pred, no_claim_reasoning=""):
    """no_claim_reasoning: the annotator's note from empty claim blocks (gold.py), shown with false positives."""
    pred = [c for c in pred if not is_empty(c)]
    invalid = {i: invalid_reason(c, text) for i, c in enumerate(pred)}
    if not gold and not pred:
        return {"score": 1.0, "p": 1.0, "r": 1.0, "n_gold": 0, "n_pred": 0, "n_invalid": 0, "matches": [],
                "feedback": "Score: 1.00. Correct: the article has no causal claims and none were extracted."}
    m = [[0.0 if invalid[i] else pair_score(p, g) for g in gold] for i, p in enumerate(pred)]
    matches = []
    if pred and gold:
        rows, cols = linear_sum_assignment(m, maximize=True)
        matches = [(i, j, m[i][j]) for i, j in zip(rows, cols) if m[i][j] >= MIN_PAIR]
    total = sum(s for _, _, s in matches)
    p = total / len(pred) if pred else 0.0
    r = total / len(gold) if gold else 0.0
    score = 2 * p * r / (p + r) if p + r else 0.0
    mp, mg = {i for i, _, _ in matches}, {j for _, j, _ in matches}

    lines = [f"Score: {score:.2f} (soft precision {p:.2f}, soft recall {r:.2f}). Gold claims: {len(gold)}, "
             f"extracted: {len(pred)} ({sum(1 for v in invalid.values() if v)} invalid)."]
    fn = [g for j, g in enumerate(gold) if j not in mg]
    if fn:
        lines.append("\nMISSED gold claims (false negatives):")
        lines += [f"  - {fmt(g)}{why(g)}" for g in fn]
    fp = [(i, c) for i, c in enumerate(pred) if i not in mp]
    if fp:
        lines.append("\nEXTRA extracted claims (false positives):")
        lines += [f"  - [{invalid[i] or 'no matching gold claim'}] {fmt(c)}" for i, c in fp]
        if ws(no_claim_reasoning):
            lines.append(f"  Annotator's note on what is not a claim here: {ws(no_claim_reasoning)}")
    imperfect = [(i, j, s) for i, j, s in matches if s < 0.999]
    if imperfect:
        lines.append("\nMATCHED claims with span differences:")
        for i, j, s in imperfect:
            lines.append(f"  - pair score {s:.2f}; gold {fmt(gold[j])}{why(gold[j])}")
            for k in ("cause", "effect"):
                add, drop = delta(pred[i].get(k), gold[j][k])
                if add or drop:
                    lines.append(f"      {k:6s} added: {'; '.join(repr(x) for x in add) or '-'}   "
                                 f"dropped: {'; '.join(repr(x) for x in drop) or '-'}")
    if not (fn or fp or imperfect):
        lines.append("All gold claims found with exact cause and effect spans.")
    return {"score": score, "p": p, "r": r, "n_gold": len(gold), "n_pred": len(pred),
            "n_invalid": sum(1 for v in invalid.values() if v), "matches": matches, "feedback": "\n".join(lines)}
