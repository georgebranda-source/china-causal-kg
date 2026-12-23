from setup2 import *
Zs = lambda s: (s - s[dev].mean()) / s[dev].std()
def model(scope_feats, scope_th, oth, mg):
    s = sum(Zs(feat[k]) for k in scope_feats) / len(scope_feats)
    S = np.stack([P["pairq"][c] for c in CATS], 1); o = np.sort(S, 1); a = S.argmax(1)
    return s, [None if s[i] < scope_th or not ok[i] else (CATS[a[i]] if o[i, -1] >= oth and o[i, -1] - o[i, -2] >= mg else "other") for i in range(len(rows))]
if __name__ == "__main__":
    for fs in (("pair", "pairq-none", "eeff"), ("pairq", "pairq-none", "eeff"), ("pairq", "eeff"), ("pair", "eeff")):
        r = [((round(t, 2), round(o, 2), m), model(fs, t, o, m)) for t in np.arange(.8, 3, .1) for o in (0, .6, .64, .68, .7, .72) for m in (0, .01, .02)]
        r.sort(key=lambda x: -score(x[1][1], gold, dev)["F1"])
        for c, (s, p) in r[:2]: print(fs, c, score(p, gold, dev))
    fs = ("pair", "pairq-none", "eeff")
    r = max(((t, o, m) for t in np.arange(.8, 3, .1) for o in (0, .6, .64, .68, .7, .72) for m in (0, .01, .02)), key=lambda c: score(model(fs, *c)[1], gold, dev)["F1"])
    s, p = model(fs, *r)
    for kind in ("FP", "MISSED", "WRONGCAT"):
        print("\n", kind)
        for i in np.argsort(-s):
            if not dev[i] or amb[i]: continue
            if {"FP": p[i] is not None and not pos[i], "MISSED": p[i] is None and pos[i], "WRONGCAT": p[i] is not None and pos[i] and p[i] not in gold[i]}[kind]:
                print(f"{s[i]:.2f} {p[i]} gold={gold[i]} {rows[i]['date']} {rows[i]['effect'][:80]} <= {rows[i]['cause'][:80]} @{rows[i]['effect_place']}")
