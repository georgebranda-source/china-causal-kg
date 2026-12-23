"""Six-category strike graph: causes -> Hongkong strike layer only (plan: agent-sandbox/plan_graph_6cat.txt).

Standalone: reuses the logic of graph.py (same model, instruction, input format, normalisation, nearest-anchor rule, STRIKE
anchors, voice groups) but imports neither graph.py nor common.py, whose paths predate the move to v2/. No event layer.
Reads  out/normalised.jsonl, out/speakers.jsonl, out/articles_selected.jsonl, and out/graph/claims.csv (baseline, read only).
Writes out/graph_6cat/: claims.csv, concept_edges.csv, anchors.json, graph.json, counts.md, comparison.md, viewer.html.
Usage: .venv-kg/Scripts/python v2/graph_6cat.py            (embed, categorise, build the viewer)
       .venv-kg/Scripts/python v2/graph_6cat.py --viewer   (rebuild viewer.html only, from the existing graph.json)
"""
import csv
import json
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
G = OUT / "graph_6cat"
BASELINE = OUT / "graph" / "claims.csv"
MODEL = "qwen3-embedding:8b"
INSTRUCTION = ("Represent this event from a 1925 Hongkong newspaper so that descriptions of the same event are close, "
               "and different events are far apart, even if they share a topic.")  # as graph.py
THRESHOLD, MARGIN, SENSITIVITY = 0.65, 0.02, (0.60, 0.65, 0.70)
STRIKE = ["Chinese workers in Hongkong go on strike, a general strike.",
          "Workers leave Hongkong for Canton, an exodus of labour.",
          "A boycott of British trade and shipping, a boycott."]
# Anchor wording is unchanged from anchors v2 in graph.py; only the grouping differs. "Strikers are Red" (1b) is dropped.
CATEGORIES = {
    "anti_foreign": {
        "name": "Anti-foreign sentiment",
        "definition": "Nationalist anger, resentment of foreign privilege and unequal treaties, discrimination, or sympathy with "
                      "compatriots in Shanghai. Includes the wage disparity between Chinese and foreign workers.",
        "anchors": ["Chinese patriotic anger at the shooting of students in Shanghai, a nationalist protest.",
                    "Chinese resentment of foreign privilege and unequal treaties, an anti-foreign movement.",
                    "Workers strike in sympathy with their compatriots in Shanghai, a patriotic protest.",
                    "Chinese employees suffer discrimination and ill-treatment by foreign employers, a workplace grievance.",
                    "Chinese workers are paid far less than foreigners for the same work, a racial wage disparity."]},
    "working_conditions": {
        "name": "Working conditions",
        "definition": "Lack of labour laws, low wages and long hours, or the cost of living.",
        "anchors": ["Workers demand labour laws to protect them from exploitation, a labour reform demand.",
                    "Workers seek higher wages and shorter working hours, an economic grievance.",
                    "Workers cannot afford rising rents and the price of rice, a cost-of-living grievance."]},
    "shootings": {
        "name": "Shootings",
        "definition": "The shootings at Shaji (Canton) and in Shanghai.",
        "anchors": ["The shooting of Chinese demonstrators at Shakee in Canton, a massacre.",  # Shakee: the newspaper's spelling
                    "Police fire on Chinese students in Shanghai, a shooting."]},
    "canton_support": {
        "name": "Canton support",
        "definition": "The Canton authorities ordering the strike or sustaining it with pay, food, housing, transport and pickets.",
        "anchors": ["The Canton Government orders and directs the strike, a political intervention.",
                    "Canton authorities pay, feed and house strikers who leave Hongkong, strike support.",
                    "Canton provides transport for workers leaving Hongkong, an organised evacuation.",
                    "Canton pickets prevent strikers returning to Hongkong, picket enforcement."]},
    "communist_agitators": {
        "name": "Communist agitators",
        "definition": "Bolshevik or Communist agitators, or Soviet agents and propaganda.",
        "anchors": ["Bolshevik agitators instigate the strike, a Communist conspiracy.",
                    "Soviet agents and Communist propaganda stir up labour unrest, a Bolshevik plot."]},
    "intimidation": {
        "name": "Intimidation",
        "definition": "Workers being forced out by threats, coercion or secret societies.",
        "anchors": ["Workers are forced to strike by threats and intimidation, coercion.",
                    "Secret societies compel workers to stop work by threats, intimidation."]},
}
ANCHOR_VERSION = "6cat"
# baseline category -> where its claims go if only the names changed (comparison.md)
OLD_TO_NEW = {"1a_red_agitators": "communist_agitators", "1b_strikers_red": "(dropped)", "2_canton_support": "canton_support",
              "3T_shootings": "shootings", "3M_patriotic_motive": "anti_foreign", "4_working_conditions": "working_conditions",
              "C_intimidation": "intimidation", "other": "other"}
BRITISH = {"PAPER", "BRITISH_OFFICIAL", "BRITISH_OTHER"}
CHINESE = {"CHINESE", "CANTON_GOVT"}
VOICES = ("BRITISH", "CHINESE", "OTHER")
HK_CANTON = ("hongkong", "hong kong", "kowloon", "canton", "shameen", "kwangtung")
VIEWER_FIELDS = ["id", "article_id", "page", "date", "headline", "is_letter", "speaker", "speaker_type", "voice_group", "quote",
                 "cause_description", "effect_description", "effect_place", "effect_strike_sim",
                 *[f"{p}_{t}" for t in ("60", "65", "70") for p in ("in_scope", "in_scope_strict", "cause_concept")]]


def load_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def embed(texts):
    vecs = []
    inputs = [f"Instruct: {INSTRUCTION}\nQuery:{t}" for t in texts]
    for i in range(0, len(inputs), 32):
        body = {"model": MODEL, "input": inputs[i:i + 32], "keep_alive": "2m"}
        req = urllib.request.Request("http://localhost:11434/api/embed", json.dumps(body).encode(), {"Content-Type": "application/json"})
        vecs += json.load(urllib.request.urlopen(req, timeout=600))["embeddings"]
        if i % 640 == 0:
            print(f"embedded {len(vecs)}/{len(inputs)}", flush=True)
    m = np.array(vecs, dtype=np.float64)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def assign(sims, threshold):
    """Nearest category if its similarity is >= threshold and >= MARGIN above the next; else 'other'."""
    ranked = sorted(sims.items(), key=lambda kv: -kv[1])
    (c1, s1), (_, s2) = ranked[0], ranked[1]
    return c1 if s1 >= threshold and s1 - s2 >= MARGIN else "other"


def voice_group(t):
    return "BRITISH" if t in BRITISH else "CHINESE" if t in CHINESE else "OTHER"


def write_csv(path, recs):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(recs[0]))
        w.writeheader()
        w.writerows(recs)


def build_claims():
    rows = load_jsonl(OUT / "normalised.jsonl")
    arts = {a["article_id"]: a for a in load_jsonl(OUT / "articles_selected.jsonl")}
    spk = {(r["article_id"], c["quote"], c["cause"], c["effect"]): c for r in load_jsonl(OUT / "speakers.jsonl") for c in r["claims"]}
    texts = sorted({r[k] for r in rows for k in ("cause_description", "effect_description")})
    cats = ["STRIKE"] * len(STRIKE) + [k for k, v in CATEGORIES.items() for _ in v["anchors"]]
    M = embed(texts + STRIKE + [t for v in CATEGORIES.values() for t in v["anchors"]])
    S = M[:len(texts)] @ M[len(texts):].T  # description x anchor
    sims = {}
    for t, row in zip(texts, S):
        d = sims[t] = {}
        for c, s in zip(cats, row):
            d[c] = max(d.get(c, -1.0), float(s))

    claims = []
    for r in rows:
        sp = spk.get((r["article_id"], r["quote"], r["cause"], r["effect"]), {})
        eplace = (r.get("effect_place") or "").lower()
        es = sims[r["effect_description"]]
        cs = {k: v for k, v in sims[r["cause_description"]].items() if k != "STRIKE"}
        rec = {"id": r["key"], "article_id": r["article_id"], "page": r["page"], "date": r["date"], "headline": r["headline"],
               "is_letter": arts.get(r["article_id"], {}).get("is_letter", False),
               "speaker": sp.get("speaker", ""), "speaker_type": sp.get("speaker_type", "MISSING"),
               "voice_group": voice_group(sp.get("speaker_type", "")),
               "quote": r["quote"], "cause": r["cause"], "effect": r["effect"],
               "cause_place": r.get("cause_place", ""), "cause_description": r["cause_description"],
               "effect_place": r.get("effect_place", ""), "effect_description": r["effect_description"],
               "effect_hk_canton": any(p in eplace for p in HK_CANTON),
               "effect_place_unknown": eplace.strip() in ("", "unknown"),
               "effect_strike_sim": round(es["STRIKE"], 3)}
        for th in SENSITIVITY:
            tag = f"{th * 100:.0f}"
            strike = assign(es, th) == "STRIKE"
            rec[f"in_scope_strict_{tag}"] = rec["effect_hk_canton"] and strike
            rec[f"in_scope_{tag}"] = (rec["effect_hk_canton"] or rec["effect_place_unknown"]) and strike
            rec[f"cause_concept_{tag}"] = assign(cs, th)
        rec["effect_concept"] = assign(es, THRESHOLD)
        rec["cause_concept"], rec["in_scope"] = rec["cause_concept_65"], rec["in_scope_65"]
        for c in CATEGORIES:
            rec[f"sim_{c}"] = round(cs[c], 3)
        claims.append(rec)
    return claims, arts, len(texts)


def count_table(claims, cause_key):
    L = ["| cause | British | Chinese | Other | total |\n|---|---|---|---|---|"]
    cnt = Counter((c[cause_key], c["voice_group"]) for c in claims)
    for k in [*CATEGORIES, "other"]:
        v = [cnt[(k, g)] for g in VOICES]
        L.append(f"| {CATEGORIES[k]['name'] if k in CATEGORIES else k} | " + " | ".join(map(str, v)) + f" | {sum(v)} |")
    return L


def counts_report(claims, n_texts):
    L = ["# Six-category strike graph: counts (unvalidated)\n",
         f"Built {time.strftime('%Y-%m-%d %H:%M')}. Claims {len(claims)}, descriptions {n_texts}. "
         f"Default threshold {THRESHOLD}, margin {MARGIN}, broad scope."]
    for th in SENSITIVITY:
        for sx, desc in (("", "broad (Hongkong, Canton or no place given)"), ("strict_", "strict (Hongkong or Canton named)")):
            tag = f"{th * 100:.0f}"
            sc = [c for c in claims if c[f"in_scope_{sx}{tag}"]]
            L.append(f"\n## Threshold {th:.2f}, scope {desc}: {len(sc)} claims\n")
            L += count_table(sc, f"cause_concept_{tag}")
    return "\n".join(L) + "\n"


def comparison_report(claims):
    """Every claim that entered or left the scope, or changed category, against v2/out/graph (0.65, broad)."""
    with open(BASELINE, encoding="utf-8", newline="") as fh:
        old = {r["id"]: r for r in csv.DictReader(fh)}
    new = {c["id"]: c for c in claims}
    assert len(new) == len(claims) and old.keys() == new.keys(), "claim ids differ from the baseline"
    was = {i for i, r in old.items() if r["in_scope"] == "True"}
    now = {i for i, c in new.items() if c["in_scope"]}
    moved = [i for i in was & now if OLD_TO_NEW[old[i]["cause_concept"]] != new[i]["cause_concept"]]
    # these three groups kept exactly the same anchors, so their similarities show whether the embeddings reproduce
    same = {"1a_red_agitators": "communist_agitators", "2_canton_support": "canton_support", "3T_shootings": "shootings",
            "C_intimidation": "intimidation"}
    drift = max(abs(float(old[i][f"sim_{a}"]) - new[i][f"sim_{b}"]) for i in new for a, b in same.items())
    L = ["# Six-category graph against the baseline (v2/out/graph; threshold 0.65, broad scope)\n",
         f"In scope: {len(was)} before, {len(now)} now; {len(now - was)} entered, {len(was - now)} left, "
         f"{len(moved)} stayed but changed category.",
         f"Largest similarity difference on the four unchanged anchor groups: {drift:.3f} (0 = embeddings reproduce exactly).\n",
         "| baseline category | n before | new category | n now |\n|---|---|---|---|"]
    oc, nc = Counter(old[i]["cause_concept"] for i in was), Counter(new[i]["cause_concept"] for i in now)
    for a, b in OLD_TO_NEW.items():
        L.append(f"| {a} | {oc[a]} | {b} | {nc[b] if b != '(dropped)' else '-'} |")
    L.append(f"| total | {len(was)} | | {len(now)} |")
    for title, ids in (("Entered the scope", now - was), ("Left the scope", was - now), ("Changed category", moved)):
        L.append(f"\n## {title} ({len(ids)})\n")
        for i in sorted(ids, key=lambda i: (new[i]["date"], i)):
            o, c = old[i], new[i]
            L.append(f"- `{i}` {c['date']}, {c['speaker'] or 'no speaker'}: {o['cause_concept']} -> {c['cause_concept']}; "
                     f"effect {o['effect_concept']} -> {c['effect_concept']} (strike sim {c['effect_strike_sim']})\n"
                     f"  - {c['cause_description']} -> {c['effect_description']}\n  - \"{c['quote']}\"")
    return "\n".join(L) + "\n"


def build_viewer():
    g = json.loads((G / "graph.json").read_text(encoding="utf-8"))
    anchors = json.loads((G / "anchors.json").read_text(encoding="utf-8"))
    claims = [{k: v for k, v in c.items() if k in VIEWER_FIELDS or k.startswith("sim_")} for c in g["claims"]]
    data = json.dumps({"meta": {"built": g["built"]}, "anchors": anchors, "claims": claims}, ensure_ascii=False).replace("</", "<\\/")
    html = (HERE / "viewer_template_6cat.html").read_text(encoding="utf-8").replace("__GRAPH_JSON__", data)
    (G / "viewer.html").write_text(html, encoding="utf-8")
    print(f"{G / 'viewer.html'}: {len(claims)} claims, {len(html) / 1e6:.1f} MB")


def main():
    G.mkdir(exist_ok=True)
    claims, arts, n_texts = build_claims()
    write_csv(G / "claims.csv", claims)
    ce = defaultdict(Counter)
    for c in claims:
        tgt = "HK_STRIKE" if c["in_scope"] else "STRIKE_ELSEWHERE" if c["effect_concept"] == "STRIKE" else c["effect_concept"]
        ce[(c["cause_concept"], tgt)][c["voice_group"]] += 1
    write_csv(G / "concept_edges.csv", [{"source": s, "target": t, "total": sum(v.values()), **{g: v[g] for g in VOICES}}
                                        for (s, t), v in sorted(ce.items(), key=lambda kv: -sum(kv[1].values()))])
    (G / "anchors.json").write_text(json.dumps(
        {"model": MODEL, "instruction": INSTRUCTION, "threshold": THRESHOLD, "margin": MARGIN, "version": ANCHOR_VERSION,
         "strike": STRIKE, "categories": CATEGORIES}, indent=1, ensure_ascii=False), encoding="utf-8")
    used = {c["article_id"] for c in claims}
    (G / "graph.json").write_text(json.dumps(
        {"built": time.strftime("%Y-%m-%d %H:%M"), "layers": ["article", "claim", "concept"],
         "concepts": ["HK_STRIKE", "STRIKE_ELSEWHERE", *CATEGORIES, "other"], "claims": claims,
         "articles": [{"article_id": k, "page": a["page"], "date": a["date"], "headline": a.get("headline"),
                       "is_letter": a.get("is_letter")} for k, a in arts.items() if k in used]}, ensure_ascii=False), encoding="utf-8")
    (G / "counts.md").write_text(counts_report(claims, n_texts), encoding="utf-8")
    (G / "comparison.md").write_text(comparison_report(claims), encoding="utf-8")
    build_viewer()


if __name__ == "__main__":
    build_viewer() if sys.argv[1:] == ["--viewer"] else main()
