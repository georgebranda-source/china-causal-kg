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
