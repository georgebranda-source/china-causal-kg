"""Causes of the Hongkong strike, simple anchor method.

Each claim (effect, cause, place, quote) is embedded as one text and compared with the anchor sentences below. The nearest anchor
decides: a category if the similarity is at least CUT, nothing if it is a contrast sentence, below CUT, or placed elsewhere.
Reads v2/out/{normalised,speakers,articles_selected}.jsonl; writes claims.csv, counts.md and viewer.html next to this script.
Usage (Ollama running): .venv-kg/Scripts/python strike_causes_graph_simple/build.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V2 = HERE.parent / "v2"
sys.path.insert(0, str(V2))
import graph_6cat as g6  # noqa: E402  (category names and definitions, embedding call, file helpers)

CUT = 0.72
LEVELS = {"60": ("loose", 0.70), "65": ("default", CUT), "70": ("tight", 0.74)}  # keys are the viewer's field names
g6.INSTRUCTION = "Given a causal claim from a 1925 Hongkong newspaper, retrieve the sentence that states the same outcome and the same reason."
ANCHORS = {
    "anti_foreign": [
        "The Hongkong strike was caused by Chinese patriotic anger against foreigners.",
        "Hongkong was boycotted out of resentment of foreign privilege and unequal treaties.",
        "Hongkong workers struck because Chinese are discriminated against and paid less than foreigners."],
    "working_conditions": [
        "The Hongkong strike was caused by bad labour conditions, low wages and long hours.",
        "Hongkong workers struck because of high rents and the cost of living."],
    "shootings": [
        "The Hongkong strike and boycott were caused by the shooting of Chinese in Shanghai on May 30.",
        "The Hongkong strike and boycott were caused by the shooting at Shakee and Shameen on June 23.",
        "A union called a general strike in Hongkong because of the deaths in Shanghai."],
    "canton_support": [
        "Hongkong workers struck on orders from Canton.",
        "The boycott of Hongkong continues because the Canton Government supports it.",
        "The strike and boycott continue because the Canton Government does not suppress the pickets.",
        "Strike pickets at Canton enforce the boycott and stop strikers returning to Hongkong.",
        "Canton is responsible for the trouble in Hongkong and is trying to ruin the Colony.",
        "Trade between Hongkong and Canton is stopped by order of the Canton authorities."],
    "communist_agitators": [
        "The Hongkong strike was instigated by Bolshevik agitators and Communist intrigue.",
        "The boycott of Hongkong is the work of Soviet Russian influence and the Reds."],
    "intimidation": [
        "Workers in Hongkong left their work because they were intimidated and threatened.",
        "The strike and boycott continue only because people are terrorised.",
        "Crews left their ships because of intimidation by the Seamen's Union."],
}
CONTRAST = [  # things that are not causes of this strike
    "The strike ended because of negotiations or lack of funds.",
    "Strikers returned to Hongkong because work was offered.",
    "The strike caused heavy losses to trade.",
    "Ships did not sail because of the strike.",
    "Newspaper delivery is uncertain because of the strike.",
    "New workers replaced the strikers in Hongkong.",
    "A strike in Shanghai was caused by students and agitators.",
    "A strike of British seamen was caused by a wage cut.",
    "A strike in Britain, Australia, France or India over wages.",
    "Strikers were killed or arrested after a clash.",
    "Pickets seized cargo at Canton.",
    "Disturbances in China were caused by civil war.",
    "A man was sentenced to hard labour for an offence.",
    "Workers stopped work because of the strike.",
    "The strikes in Hongkong caused a difficult situation.",
    "Rents are high because of building costs.",
]
SOUTH = g6.HK_CANTON + ("colony", "kuang", "kwang", "macao", "swatow", "cheung chau", "kongmoon", "china", "wuchow", "new territor")
NORTH = ("shanghai", "hankow", "peking", "tientsin", "tsingtao", "amoy")
VIEWER_TEXT = {  # changes to v2/viewer_template_6cat.html; this method has no "other"
    '<span>θ <select id="th"><option value="60">0.60</option><option value="65" selected>0.65</option><option value="70">0.70</option></select></span>':
        '<span>Cut-off <select id="th"><option value="60">0.70</option><option value="65" selected>0.72</option><option value="70">0.74</option></select></span>',
    "θ = 0.${f.th}": 'cut-off = ${$("th").selectedOptions[0].text}',
    '  <label><input type="checkbox" id="a-other"> "other"</label>\n': "",
    'showOther = $("a-other").checked': "showOther = false",
    ', other: "other" };': " };",
    ', ${sc.filter(c => f.cause(c) === "other").length} of them "other"${showOther ? "" : " (hidden)"}': "",
    'Each cause is matched to the nearest category anchor by cosine similarity (<i>qwen3-embedding:8b</i>). It is assigned if cos ≥ θ and beats the runner-up by 0.02, and is "other" otherwise. An effect counts as the Hongkong strike by the same rule, matched against three strike anchors as well as the category anchors.':
        "Each claim (effect, cause, place and quote) is compared as one text with anchor sentences that state a cause of the strike, and with contrast sentences for other strikes, consequences and endings (cosine similarity, <i>qwen3-embedding:8b</i>). The nearest sentence decides the category; the claim is dropped if that is a contrast sentence or the similarity is below the cut-off.",
    "<i>broad</i> = effect placed in Hongkong or Canton or unplaced;":
        '<i>broad</i> = effect placed in Hongkong, Canton, South China or "China", or unplaced;',
    'Many claims match no category and are "other" (hidden until ticked). ': "Claims whose cause fits none of the six categories are not shown. ",
}


def main():
    rows = g6.load_jsonl(V2 / "out/normalised.jsonl")
    letters = {a["article_id"]: a.get("is_letter", False) for a in g6.load_jsonl(V2 / "out/articles_selected.jsonl")}
    speakers = {(r["article_id"], c["quote"], c["cause"], c["effect"]): c for r in g6.load_jsonl(V2 / "out/speakers.jsonl") for c in r["claims"]}

    def clean(t):
        return " ".join(t.split())

    texts = [f"{clean(r['effect'])} because of {clean(r['cause'])}. Place: {r['effect_place']}. Quote: {clean(r['quote'])[:500]}" for r in rows]
    groups = {**ANCHORS, "contrast": CONTRAST}
    X = g6.embed(texts)
    sims = np.stack([(X @ g6.embed(v).T).max(1) for v in groups.values()], 1)  # claim x group, best anchor in each group

    claims = []
    for r, s in zip(rows, sims):
        nearest = list(groups)[int(s.argmax())]
        place = (r.get("effect_place") or "").lower().strip()
        named = any(p in place for p in g6.HK_CANTON)
        broad = place in ("", "unknown") or (any(p in place for p in SOUTH) and not any(p in place for p in NORTH))
        sp = speakers.get((r["article_id"], r["quote"], r["cause"], r["effect"]), {})
        c = {"id": r["key"], "date": r["date"], "category": nearest if nearest != "contrast" and s.max() >= CUT and broad else "",
             "speaker": sp.get("speaker", ""), "speaker_type": sp.get("speaker_type", "MISSING"),
             "voice_group": g6.voice_group(sp.get("speaker_type", "")), "cause": r["cause"], "effect": r["effect"],
             "effect_place": r.get("effect_place", ""), "quote": r["quote"], "headline": r["headline"],
             "is_letter": letters.get(r["article_id"], False), "article_id": r["article_id"], "page": r["page"],
             "cause_description": r["cause_description"], "effect_description": r["effect_description"],
             "nearest": nearest, **{f"sim_{k}": round(float(v), 3) for k, v in zip(groups, s)}}
        for tag, (_, cut) in LEVELS.items():
            hit = nearest != "contrast" and s.max() >= cut
            c[f"in_scope_{tag}"], c[f"in_scope_strict_{tag}"], c[f"cause_concept_{tag}"] = bool(hit and broad), bool(hit and named), nearest
        claims.append(c)

    drop = tuple(f"{p}_{t}" for t in LEVELS for p in ("in_scope", "in_scope_strict", "cause_concept"))
    g6.write_csv(HERE / "claims.csv", [{k: v for k, v in c.items() if k not in drop} for c in claims])
    built = time.strftime("%Y-%m-%d %H:%M")
    L = [f"# Counts, simple anchor method\n\nBuilt {built} from {len(claims)} claims. Broad scope: strict in brackets.\n",
         "| category | " + " | ".join(f"{n} ({cut:.2f})" for n, cut in LEVELS.values()) + " | British / Chinese / other voices, default |",
         "|---|---|---|---|---|"]
    for k in [*ANCHORS, None]:
        cells = []
        for t in LEVELS:
            sel = [c for c in claims if k in (None, c["nearest"])]
            cells.append(f"{sum(c[f'in_scope_{t}'] for c in sel)} ({sum(c[f'in_scope_strict_{t}'] for c in sel)})")
        v = [sum(c["voice_group"] == g for c in sel if c["in_scope_65"]) for g in g6.VOICES]
        L.append(f"| {g6.CATEGORIES[k]['name'] if k else 'total'} | " + " | ".join(cells) + f" | {v[0]} / {v[1]} / {v[2]} |")
    (HERE / "counts.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    html = (V2 / "viewer_template_6cat.html").read_text(encoding="utf-8")
    for a, b in VIEWER_TEXT.items():
        assert html.count(a) == 1, a[:60]
        html = html.replace(a, b)
    anchors = {"strike": None, "categories": {k: {**g6.CATEGORIES[k], "anchors": v} for k, v in ANCHORS.items()}}
    keep = [{k: v for k, v in c.items() if k in g6.VIEWER_FIELDS or k.startswith("sim_")} for c in claims]
    data = json.dumps({"meta": {"built": built}, "anchors": anchors, "claims": keep}, ensure_ascii=False).replace("</", "<\\/")
    (HERE / "viewer.html").write_text(html.replace("__GRAPH_JSON__", data), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
