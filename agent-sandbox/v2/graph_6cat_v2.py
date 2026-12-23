"""Six-category strike graph, anchor method v2: whole-claim matching (tuned in anchor_eval/, see anchor_eval/README.md).

Differences from graph_6cat.py: the category comes from the whole claim ("effect because of cause", place and quote), matched to
whole-claim anchors; scope is a combined score (three similarities, z-scored over the v2 claims) with contrast anchors for other
strikes, consequences and endings; the place filter accepts more spellings and South China places but not Shanghai or the north.
Writes out/graph_6cat_v2/: claims.csv, review.csv, concept_edges.csv, anchors.json, graph.json, counts.md, viewer.html.
Usage: .venv-kg/Scripts/python v2/graph_6cat_v2.py
"""
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "anchor_eval")]
import anchors_v4 as A  # noqa: E402
import graph_6cat as g6  # noqa: E402

G = g6.OUT / "graph_6cat_v2"
KEY = {"AF": "anti_foreign", "WC": "working_conditions", "SH": "shootings", "CS": "canton_support", "CA": "communist_agitators",
       "IN": "intimidation"}
EXP = "Given a causal claim from a 1925 Hongkong newspaper, retrieve the sentence that states the same outcome and the same reason."
EFF = "Represent the outcome described in a 1925 Hongkong newspaper, so that texts about the same kind of outcome are close."
# locked on 2026-12-22 (anchor_eval/locked.json); the viewer's loose and tight settings move only the scope cut-off
SCOPE_CUT, CAT_MIN, CAT_MARGIN = {"60": 1.3, "65": 1.6, "70": 1.9}, 0.64, 0.01
LEVEL = {"60": "loose", "65": "default", "70": "tight"}
SOUTH = g6.HK_CANTON + ("colony", "kuang", "kwang", "macao", "swatow", "cheung chau", "kongmoon", "china", "wuchow", "new territor")
NORTH = ("shanghai", "hankow", "peking", "tientsin", "tsingtao", "amoy")
# text of viewer_template_6cat.html that differs for this method
VIEWER_TEXT = {
    '<span>θ <select id="th"><option value="60">0.60</option><option value="65" selected>0.65</option><option value="70">0.70</option></select></span>':
        '<span>Matching <select id="th"><option value="60">loose</option><option value="65" selected>default</option><option value="70">tight</option></select></span>',
    "θ = 0.${f.th}": 'matching = ${$("th").selectedOptions[0].text}',
    'Each cause is matched to the nearest category anchor by cosine similarity (<i>qwen3-embedding:8b</i>). It is assigned if cos ≥ θ and beats the runner-up by 0.02, and is "other" otherwise. An effect counts as the Hongkong strike by the same rule, matched against three strike anchors as well as the category anchors.':
        'Each whole claim (effect, cause, place and quote) is matched to anchor sentences that state a cause of the strike, by cosine similarity (<i>qwen3-embedding:8b</i>). The nearest category is assigned if cos ≥ 0.64 and it beats the runner-up by 0.01, and is "other" otherwise. Whether a claim is about the Hongkong strike is a combined score, which also uses contrast anchors for other strikes, consequences and endings; "matching" moves its cut-off.',
    "<i>broad</i> = effect placed in Hongkong or Canton or unplaced;":
        '<i>broad</i> = effect placed in Hongkong, Canton, South China or "China", or unplaced;',
    "Counts are small, so read them as presence or absence.":
        "Against Claude's own reading of the claims, about 7 in 10 category labels are right on this period and about 5 in 10 on later 1926 claims. Counts are small, so read them as presence or absence.",
}


def embed(texts, instruction):
    g6.INSTRUCTION = instruction
    return g6.embed(texts)


def best(X, anchors, instruction):
    """Highest similarity of each row of X to each anchor group."""
    return {k: (X @ embed(v, instruction).T).max(1) for k, v in anchors.items()}


def load_codes():
    ids, codes = (HERE / "anchor_eval/pool_ids.txt").read_text().split(), {}
    for line in (HERE / "anchor_eval/codes_v2.txt").read_text(encoding="utf-8").splitlines():
        if line and line[0] != "#":
            n, c, _ = line.split("|")
            codes[ids[int(n)]] = "/".join(KEY.get(x, "ambiguous" if x == "?" else x) for x in c.split(","))
    return codes


def main():
    G.mkdir(exist_ok=True)
    rows = g6.load_jsonl(g6.OUT / "normalised.jsonl")
    arts = {a["article_id"]: a for a in g6.load_jsonl(g6.OUT / "articles_selected.jsonl")}
    spk = {(r["article_id"], c["quote"], c["cause"], c["effect"]): c for r in g6.load_jsonl(g6.OUT / "speakers.jsonl") for c in r["claims"]}

    def cl(t):
        return " ".join(t.split())

    def z(s):
        return (s - s.mean()) / s.std()

    pair = [f"{cl(r['effect'])} because of {cl(r['cause'])}" for r in rows]
    full = [f"{p}. Place: {r['effect_place']}. Quote: {cl(r['quote'])[:500]}" for p, r in zip(pair, rows)]
    P = best(embed(pair, EXP), A.PAIR, EXP)
    Q = best(embed(full, EXP), {**A.PAIR, "NONE": A.PAIR_NONE}, EXP)
    E = best(embed([r["effect_description"] for r in rows], EFF), {"STRIKE": A.EFFECT["STRIKE"]}, EFF)["STRIKE"]
    qs = np.stack([Q[c] for c in KEY], 1)
    scope = (z(np.max([P[c] for c in KEY], 0)) + z(qs.max(1) - Q["NONE"]) + z(E)) / 3
    codes = load_codes()

    claims = []
    for i, r in enumerate(rows):
        sp = spk.get((r["article_id"], r["quote"], r["cause"], r["effect"]), {})
        place = (r.get("effect_place") or "").lower().strip()
        named = any(p in place for p in g6.HK_CANTON)
        broad = place in ("", "unknown") or (any(p in place for p in SOUTH) and not any(p in place for p in NORTH))
        o = np.argsort(-qs[i])
        sure = qs[i, o[0]] >= CAT_MIN and qs[i, o[0]] - qs[i, o[1]] >= CAT_MARGIN
        cat = list(KEY.values())[o[0]] if sure else "other"
        rec = {"id": r["key"], "article_id": r["article_id"], "page": r["page"], "date": r["date"], "headline": r["headline"],
               "is_letter": arts.get(r["article_id"], {}).get("is_letter", False), "speaker": sp.get("speaker", ""),
               "speaker_type": sp.get("speaker_type", "MISSING"), "voice_group": g6.voice_group(sp.get("speaker_type", "")),
               "quote": r["quote"], "cause": r["cause"], "effect": r["effect"], "cause_description": r["cause_description"],
               "effect_place": r.get("effect_place", ""), "effect_description": r["effect_description"],
               "scope_score": round(float(scope[i]), 3)}
        for tag, cut in SCOPE_CUT.items():
            rec[f"in_scope_{tag}"] = bool(scope[i] >= cut and broad)
            rec[f"in_scope_strict_{tag}"] = bool(scope[i] >= cut and named)
            rec[f"cause_concept_{tag}"] = cat
        rec["cause_concept"], rec["in_scope"] = cat, rec["in_scope_65"]
        rec.update({f"sim_{KEY[c]}": round(float(qs[i, j]), 3) for j, c in enumerate(KEY)})
        claims.append(rec)

    g6.write_csv(G / "claims.csv", claims)
    edges = defaultdict(Counter)
    for c in claims:
        if c["in_scope"]:
            edges[c["cause_concept"]][c["voice_group"]] += 1
    g6.write_csv(G / "concept_edges.csv", [{"source": s, "target": "HK_STRIKE", "total": sum(v.values()), **{g: v[g] for g in g6.VOICES}}
                                           for s, v in sorted(edges.items(), key=lambda kv: -sum(kv[1].values()))])
    # everything that either the method or Claude's reading puts in scope, for the user to settle
    g6.write_csv(G / "review.csv", [
        {"id": c["id"], "date": c["date"], "speaker": c["speaker"], "cause": c["cause"], "effect": c["effect"], "place": c["effect_place"],
         "quote": c["quote"], "headline": c["headline"], "method": c["cause_concept"] if c["in_scope"] else "out of scope",
         "claude_reading": codes.get(c["id"], "out of scope"), "your_code": ""}
        for c in claims if c["in_scope"] or c["id"] in codes])
    cats = {k: {**g6.CATEGORIES[k], "anchors": A.PAIR[s]} for s, k in KEY.items()}
    built = time.strftime("%Y-%m-%d %H:%M")
    (G / "anchors.json").write_text(json.dumps(
        {"model": g6.MODEL, "version": "6cat-v2", "instruction_claim": EXP, "instruction_effect": EFF, "scope_cut": SCOPE_CUT,
         "category_min": CAT_MIN, "category_margin": CAT_MARGIN, "strike": A.EFFECT["STRIKE"], "contrast": A.PAIR_NONE,
         "categories": cats}, indent=1, ensure_ascii=False), encoding="utf-8")
    (G / "graph.json").write_text(json.dumps({"built": built, "concepts": ["HK_STRIKE", *KEY.values(), "other"], "claims": claims},
                                             ensure_ascii=False), encoding="utf-8")
    L = ["# Six-category strike graph, anchor method v2: counts\n",
         f"Built {built}. Claims {len(claims)}. Accuracy: see anchor_eval/README.md."]
    for tag, cut in SCOPE_CUT.items():
        for sx, d in (("", "broad"), ("strict_", "strict")):
            sc = [c for c in claims if c[f"in_scope_{sx}{tag}"]]
            L += [f"\n## {LEVEL[tag].capitalize()} matching (score >= {cut}), {d} scope: {len(sc)} claims\n",
                  *g6.count_table(sc, "cause_concept")]
    (G / "counts.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    html = (HERE / "viewer_template_6cat.html").read_text(encoding="utf-8")
    for a, b in VIEWER_TEXT.items():
        assert html.count(a) == 1, a[:60]
        html = html.replace(a, b)
    keep = [{k: v for k, v in c.items() if k in g6.VIEWER_FIELDS or k.startswith("sim_")} for c in claims]
    data = json.dumps({"meta": {"built": built}, "anchors": {"strike": A.EFFECT["STRIKE"], "categories": cats}, "claims": keep}, ensure_ascii=False)
    (G / "viewer.html").write_text(html.replace("__GRAPH_JSON__", data.replace("</", "<\\/")), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
