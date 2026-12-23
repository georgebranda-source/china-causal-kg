"""Compare anchor set-ups on dev (v2, my codes) and test (v1 claims May-Nov 1926, coded 2026-11-11)."""
import csv, hashlib, json, sys, itertools
from collections import Counter
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
sys.path[:0] = [str(H), str(H.parent)]
import graph_6cat as g6
import os, importlib; A = importlib.import_module(os.environ.get("ANCHORS", "anchors_v3"))
V1 = H.parents[1] / "v1/analysis"
OLD = dict(zip(["AF", "WC", "SH", "CS", "CA", "IN"], [v["anchors"] for v in g6.CATEGORIES.values()]))
CACHE = H / "cache"; CACHE.mkdir(exist_ok=True)

def embed(texts, instr):
    texts = [t if not instr else f"Instruct: {instr}\nQuery:{t}" for t in texts]
    f = CACHE / (hashlib.sha1("\0".join(texts).encode()).hexdigest()[:16] + ".npy")
    if not f.exists():
        import urllib.request
        v = []
        for i in range(0, len(texts), 32):
            body = {"model": g6.MODEL, "input": texts[i:i + 32], "keep_alive": "5m"}
            r = urllib.request.Request("http://localhost:11434/api/embed", json.dumps(body).encode(), {"Content-Type": "application/json"})
            v += json.load(urllib.request.urlopen(r, timeout=600))["embeddings"]
        m = np.array(v, dtype=np.float32); np.save(f, m / np.linalg.norm(m, axis=1, keepdims=True))
    return np.load(f)

def load():
    rows, gold = [], {}
    codes = {}
    ids = (H / "pool_ids.txt").read_text().split()
    for line in (H / "codes_v2.txt").read_text(encoding="utf-8").splitlines():
        if line and line[0] != "#":
            n, c, _ = line.split("|"); codes[ids[int(n)]] = c.split(",")
    for r in g6.load_jsonl(g6.OUT / "normalised.jsonl"):
        rows.append({**r, "id": r["key"], "set": "dev"}); gold[r["key"]] = codes.get(r["key"], [])
    fam = {"MASSACRE": "SH", "BOL": "CA", "PICKET_COERCION": "IN", "CANTON_SUPPORT": "CS", "CHIANG_SUPPORT": "CS",
           "CANTON_CONNIVE": "CS", "CANTON_WEAK": "CS", "PICKET_STRENGTH": "CS", "NAT_DEFENCE": "AF"}
    tc = {}
    for c in csv.DictReader(open(V1 / "strike_causes/coded_claims.csv", encoding="utf-8")):
        if c["q"] != "E":
            tc[c["full"]] = [fam.get(x, "other") for x in c["families"].split("+")]
        else:
            tc[c["full"]] = []
    for r in csv.DictReader(open(V1 / "temporal/snapshot_v1_ceb6e08a/event-035/claims.csv", encoding="utf-8")):
        if r["date"] >= "1926-05":
            rows.append({**r, "set": "test"}); gold[r["id"]] = tc.get(r["id"], [])
    return rows, [gold[r["id"]] for r in rows]

def place_ok(r):
    p = (r.get("effect_place") or "").lower().strip()
    return p in ("", "unknown") or any(k in p for k in g6.HK_CANTON)

def nearest(X, cats):
    """cats: {name: anchor matrix}; returns names, sims (claims x cats)"""
    return list(cats), np.stack([(X @ m.T).max(1) for m in cats.values()], 1)

def pick(names, S, th, mg):
    o = np.argsort(-S, 1); s1 = np.take_along_axis(S, o[:, :1], 1)[:, 0]; s2 = np.take_along_axis(S, o[:, 1:2], 1)[:, 0]
    return [names[o[i, 0]] if s1[i] >= th and s1[i] - s2[i] >= mg else "other" for i in range(len(S))]

def score(pred, gold, mask):
    """pred: None = out of scope, else category or 'other'."""
    tp = np_ = ng = sp = sc = 0
    for p, g, m in zip(pred, gold, mask):
        if not m or g == ["?"]: continue
        gi, gc = bool(g), bool(g) and g[0] != "other"
        sp += p is not None; sc += p is not None and gi; ng += gc
        if p not in (None, "other"): np_ += 1; tp += p in g
    ns = sum(bool(g) and g != ["?"] for g, m in zip(gold, mask) if m)
    P, R = tp / max(np_, 1), tp / max(ng, 1)
    return {"cat P": P, "cat R": R, "F1": 2 * P * R / max(P + R, 1e-9), "tp": tp, "pred": np_, "gold": ng, "scope": f"{sc}/{sp} of {ns}"}
