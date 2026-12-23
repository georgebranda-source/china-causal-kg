"""Simple alternatives: (A) original method with only the anchors changed; (B) one whole-claim match with one cut-off."""
import os, importlib, zlib
os.environ["ANCHORS"] = "anchors_v3"
from setup import *
import anchors_v3 as V3, anchors_v4 as V4
SOUTH = g6.HK_CANTON + ("colony", "kuang", "kwang", "macao", "swatow", "cheung chau", "kongmoon", "china", "wuchow", "new territor")
NORTH = ("shanghai", "hankow", "peking", "tientsin", "tsingtao", "amoy")
def wide(r):
    p = (r.get("effect_place") or "").lower().strip()
    return p in ("", "unknown") or (any(k in p for k in SOUTH) and not any(k in p for k in NORTH))
okw = np.array([wide(r) for r in rows])
fold = np.array([zlib.crc32(r["article_id"].encode()) % 5 if r["set"] == "dev" else -1 for r in rows])
f = lambda s: f"F1 {s['F1']:.2f} right {s['tp']}/{s['pred']} of {s['gold']}, scope {s['scope']}"
print("A. ORIGINAL METHOD, ONLY ANCHORS CHANGED (0.65 / 0.02 kept, nothing tuned)")
Xc, Xe = embed(T["desc_c"], EV), embed(T["desc_e"], EV)
def orig(cA, cN, eA, eN, place, rule=(.65, .02)):
    nc, Sc = nearest(Xc, cats(cA, cN, EV)); ne, Se = nearest(Xe, cats(eA, eN, EV))
    pe, pc = pick(ne, Se, *rule), pick(nc, Sc, *rule)
    return [None if e != "STRIKE" or not o else ("other" if c == "NONE" else c) for e, c, o in zip(pe, pc, place)]
S_OLD0 = {"STRIKE": g6.STRIKE, **OLD}
for name, a in {"original anchors": (OLD, None, S_OLD0, None),
                "reworded cause anchors only": (V3.CAUSE, None, S_OLD0, None),
                "contrast added to old anchors": (OLD, V3.CAUSE_NONE, S_OLD0, V3.EFFECT_NONE),
                "reworded + contrast (v3)": (V3.CAUSE, V3.CAUSE_NONE, V3.EFFECT, V3.EFFECT_NONE),
                "reworded + contrast (v4)": (V4.CAUSE, V4.CAUSE_NONE, V4.EFFECT, V4.EFFECT_NONE)}.items():
    for pn, pl in (("old places", ok), ("wide places", okw)):
        p = orig(*a, pl); print(f"  {name:32s} {pn:11s} dev {f(score(p, gold, dev))} | test {f(score(p, gold, ~dev))}")
print("B. ONE WHOLE-CLAIM MATCH, ONE CUT-OFF, no margin")
for an, V in (("v3", V3), ("v4", V4)):
    for view in ("pair", "pairq"):
        n, S = nearest(embed(T[view], EXP), cats(V.PAIR, V.PAIR_NONE, EXP)); a = S.argmax(1)
        PR = {t: [n[a[i]] if S[i, a[i]] >= t and n[a[i]] != "NONE" and okw[i] else None for i in range(len(rows))] for t in np.arange(.6, .84, .01).round(2)}
        b = lambda m: max(PR, key=lambda t: score(PR[t], gold, m)["F1"])
        cv = [None] * len(rows)
        for k in range(5):
            t = b(dev & (fold != k))
            for i in np.where(fold == k)[0]: cv[i] = PR[t][i]
        t = b(dev); print(f"  anchors {an} {view:5s} cut {t}: dev {f(score(PR[t], gold, dev))} (CV F1 {score(cv, gold, dev)['F1']:.2f}) | test {f(score(PR[t], gold, ~dev))}")
        print("     dev F1 by cut:", {float(x): round(score(PR[x], gold, dev)["F1"], 2) for x in (.66, .68, .7, .72, .74, .76)})
