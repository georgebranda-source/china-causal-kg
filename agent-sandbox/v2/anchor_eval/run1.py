from experiment import *
rows, gold = load()
dev = np.array([r["set"] == "dev" for r in rows]); ok = np.array([place_ok(r) for r in rows])
EV = g6.INSTRUCTION
WHY = "Represent the reason given for a strike or boycott, so that texts giving the same kind of reason are close."
EFF = "Represent the outcome described in a 1925 Hongkong newspaper, so that texts about the same kind of outcome are close."
EXP = "Given a causal claim from a 1925 Hongkong newspaper, retrieve the sentence that states the same outcome and the same reason."
cl = lambda t: " ".join(t.split())
T = {"desc_c": [r["cause_description"] for r in rows], "desc_e": [r["effect_description"] for r in rows],
     "raw_c": [cl(r["cause"]) for r in rows], "raw_e": [f"{cl(r['effect'])} ({r['effect_place']})" for r in rows],
     "pair": [f"{cl(r['effect'])} because of {cl(r['cause'])}" for r in rows],
     "pairq": [f"{cl(r['effect'])} because of {cl(r['cause'])}. Place: {r['effect_place']}. Quote: {cl(r['quote'])[:500]}" for r in rows]}
def cats(d, none, instr):
    m = {k: embed(v, instr) for k, v in d.items()}
    if none: m["NONE"] = embed(none, instr)
    return m
def report(name, cfgs):
    best = max(cfgs, key=lambda c: (score(c[1], gold, dev)["F1"]))
    d, t = score(best[1], gold, dev), score(best[1], gold, ~dev)
    f = lambda s: f"P {s['cat P']:.2f} R {s['cat R']:.2f} F1 {s['F1']:.2f} ({s['tp']}/{s['pred']} of {s['gold']}) scope {s['scope']}"
    print(f"{name:34s} {best[0]}\n   dev  {f(d)}\n   test {f(t)}", flush=True)
    return best
def two(name, cv, ci, cA, cN, ev, ei, eA, eN, fixed=False, aci=True):
    Xc, Xe = embed(T[cv], ci), embed(T[ev], ei)
    nc, Sc = nearest(Xc, cats(cA, cN, ci if aci else None)); ne, Se = nearest(Xe, cats(eA, eN, ei if aci else None))
    out = []
    for te, me, tc, mc in ([(.65, .02, .65, .02)] if fixed else itertools.product(np.arange(.4, .8, .05), (0, .02, .05), np.arange(.4, .8, .05), (0, .02, .05))):
        pe, pc = pick(ne, Se, te, me), pick(nc, Sc, tc, mc)
        out.append(((round(te, 2), me, round(tc, 2), mc), [None if e != "STRIKE" or not o else ("other" if c == "NONE" else c) for e, c, o in zip(pe, pc, ok)]))
    return report(name, out)
S_OLD = {"STRIKE": g6.STRIKE, **OLD}
two("0 current method", "desc_c", EV, OLD, None, "desc_e", EV, S_OLD, None, fixed=True)
two("1 current, thresholds tuned", "desc_c", EV, OLD, None, "desc_e", EV, S_OLD, None)
two("2 +contrast anchors, event instr", "desc_c", EV, A.CAUSE, A.CAUSE_NONE, "desc_e", EV, A.EFFECT, A.EFFECT_NONE)
two("3 +reason/outcome instructions", "desc_c", WHY, A.CAUSE, A.CAUSE_NONE, "desc_e", EFF, A.EFFECT, A.EFFECT_NONE)
two("4 as 3, raw cause/effect text", "raw_c", WHY, A.CAUSE, A.CAUSE_NONE, "raw_e", EFF, A.EFFECT, A.EFFECT_NONE)
def pair(name, view, sym):
    X = embed(T[view], EXP); n, S = nearest(X, cats(A.PAIR, A.PAIR_NONE, EXP if sym else None))
    out = []
    for th, mg in itertools.product(np.arange(.3, .85, .02), (0, .01, .02, .04)):
        o = np.argsort(-S, 1)
        out.append(((round(th, 2), mg), [None if n[o[i, 0]] == "NONE" or S[i].max() < th or not ok[i] else
                    ("other" if S[i, o[i, 0]] - max(S[i, j] for j in o[i, 1:] if n[j] != "NONE") < mg else n[o[i, 0]]) for i in range(len(S))]))
    return report(name, out)
pair("5 whole claim, symmetric", "pair", True); pair("6 whole claim, asymmetric", "pair", False)
pair("7 whole claim+quote, symmetric", "pairq", True); pair("8 whole claim+quote, asymmetric", "pairq", False)
