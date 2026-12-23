import os; os.environ["ANCHORS"] = "anchors_v4"
from setup2 import *
import zlib
WIDE = g6.HK_CANTON + ("colony", "kuang", "kwang", "macao", "swatow", "cheung chau", "kongmoon", "south china", "china", "wuchow", "new territor")
NOT = ("shanghai", "hankow", "peking", "tientsin", "tsingtao", "amoy")
def wide(r):
    p = (r.get("effect_place") or "").lower().strip()
    return p in ("", "unknown") or (any(k in p for k in WIDE) and not any(k in p for k in NOT))
okw = np.array([wide(r) for r in rows])
cs = nearest(embed(T["raw_c"], WHY), {"S": embed(A.CAUSE_STRIKE, WHY)})[1][:, 0]
strike_cause = cs - np.max([Cz["craw"][c] for c in CATS], 0)
Zs = lambda s: (s - s[dev].mean()) / s[dev].std()
S = np.stack([P["pairq"][c] for c in CATS], 1); O = np.sort(S, 1); a = S.argmax(1)
FS = {"pair,pairq-none,eeff": ("pair", "pairq-none", "eeff"), "pairq,pairq-none,eeff": ("pairq", "pairq-none", "eeff"), "pair,eeff": ("pair", "eeff"), "pair,pairq,eeff": ("pair", "pairq", "eeff")}
SC = {k: sum(Zs(feat[f]) for f in v) / len(v) for k, v in FS.items()}
def model(fs, pl, veto, t, o, m):
    s, place = SC[fs], okw if pl else ok
    keep = (s >= t) & place & (strike_cause < veto)
    c = [CATS[a[i]] if O[i, -1] >= o and O[i, -1] - O[i, -2] >= m else "other" for i in range(len(rows))]
    return [c[i] if keep[i] else None for i in range(len(rows))]
GRID = [(f, pl, v, round(t, 2), o, m) for f in FS for pl in (0, 1) for v in (9, .1, .05, 0) for t in np.arange(.8, 2.5, .1) for o in (0, .64, .68, .7) for m in (0, .01, .02)]
def best(mask): return max(GRID, key=lambda g: score(PR[g], gold, mask)["F1"])
if __name__ == "__main__":
    PR = {g: model(*g) for g in GRID}
    fold = np.array([zlib.crc32(r["article_id"].encode()) % 5 if r["set"] == "dev" else -1 for r in rows])
    cv = [None] * len(rows)
    for k in range(5):
        b = best(dev & (fold != k)); print("fold", k, b)
        for i in np.where(fold == k)[0]: cv[i] = PR[b][i]
    print("dev, 5-fold cross-validated thresholds:", score(cv, gold, dev))
    b = best(dev); print("LOCKED", b); print("dev ", score(PR[b], gold, dev))
    json.dump(b, open("locked.json", "w"), default=float)
    if "--test" in sys.argv:
        print("TEST", score(PR[b], gold, ~dev))
        for i in np.argsort(-SC[b[0]]):
            if not dev[i] and (PR[b][i] is not None or (pos[i])): print(f"{SC[b[0]][i]:.2f} {PR[b][i]} gold={gold[i]} {rows[i]['date']} {rows[i]['effect'][:75]} <= {rows[i]['cause'][:75]} @{rows[i]['effect_place'][:15]}")
