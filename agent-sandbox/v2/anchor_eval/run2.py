from setup import *
CATS = ["AF", "WC", "SH", "CS", "CA", "IN"]
def sims(view, instr, anchors, none, ainstr):
    n, S = nearest(embed(T[view], instr), cats(anchors, none, ainstr)); return dict(zip(n, S.T))
P = {"pair": sims("pair", EXP, A.PAIR, A.PAIR_NONE, EXP), "pair_a": sims("pair", EXP, A.PAIR, A.PAIR_NONE, None),
     "pairq": sims("pairq", EXP, A.PAIR, A.PAIR_NONE, EXP), "pairq_a": sims("pairq", EXP, A.PAIR, A.PAIR_NONE, None)}
Cz = {"cev": sims("desc_c", EV, A.CAUSE, A.CAUSE_NONE, EV), "cwhy": sims("desc_c", WHY, A.CAUSE, A.CAUSE_NONE, WHY), "craw": sims("raw_c", WHY, A.CAUSE, A.CAUSE_NONE, WHY)}
Ez = {"eev": sims("desc_e", EV, A.EFFECT, A.EFFECT_NONE, EV), "eeff": sims("desc_e", EFF, A.EFFECT, A.EFFECT_NONE, EFF), "eraw": sims("raw_e", EFF, A.EFFECT, A.EFFECT_NONE, EFF)}
amb = np.array([g == ["?"] for g in gold]); pos = np.array([bool(g) for g in gold]) & ~amb
def ap(s, m):
    m = m & ~amb & ok; o = np.argsort(-s[m]); y = pos[m][o]; return (np.cumsum(y) / np.arange(1, len(y) + 1))[y].sum() / pos[m].sum()
feat = {}
for k, d in P.items(): b = np.max([d[c] for c in CATS], 0); feat[k] = b; feat[k + "-none"] = b - d["NONE"]
for k, d in Ez.items(): feat[k] = d["STRIKE"]; feat[k + "-none"] = d["STRIKE"] - d["NONE"]
print("scope average precision: dev (test not shown)")
for k, s in sorted(feat.items(), key=lambda kv: -ap(kv[1], dev)): print(f"  {k:14s} {ap(s, dev):.2f}")
combos = []
for r in (2, 3, 4):
    for c in itertools.combinations(feat, r): combos.append((ap(sum((feat[k] - feat[k][dev].mean()) / feat[k][dev].std() for k in c), dev), c))
combos.sort(reverse=True); print(*[f"  {a:.3f} {c}" for a, c in combos[:8]], sep="\n")
print("category accuracy on in-scope dev claims with a category (any 'NONE' ignored)")
g1 = [i for i in range(len(rows)) if dev[i] and pos[i] and gold[i][0] != "other"]
z = lambda d: np.stack([d[c] for c in CATS], 1)
M = {**{k: z(d) for k, d in P.items()}, **{k: z(d) for k, d in Cz.items()}}
for r in (1, 2, 3):
    res = []
    for c in itertools.combinations(M, r):
        S = sum(M[k] for k in c); res.append((np.mean([CATS[S[i].argmax()] in gold[i] for i in g1]), c))
    print(*[f"  {a:.2f} {c}" for a, c in sorted(res, reverse=True)[:4]], sep="\n")
