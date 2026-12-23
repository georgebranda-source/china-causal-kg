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
