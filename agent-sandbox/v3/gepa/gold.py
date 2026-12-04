"""Load the v3 gold sheets (v3/gold/articles/*.md) with their train/val/test split from sample.json."""
import json
import re
from pathlib import Path

GOLD = Path(__file__).resolve().parents[1] / "gold"
FIELDS = ("reasoning", "quote", "cause", "effect", "hk_canton", "place_evidence")


def parse_sheet(path):
    t = path.read_text(encoding="utf-8")
    text = re.search(r"```text\n(.*?)\n```", t, re.S).group(1)
    head = dict(re.findall(r"^- (article_id|date|headline|parent headline): `?(.*?)`?$", t.split("## Text")[0], re.M))
    claims, notes = [], []
    for blk in re.split(r"^### Claim \d+", t.split("## Claims", 1)[1], flags=re.M)[1:]:
        d = {k: v.strip() for k, v in re.findall(r"^- (\w+):[ \t]*(.*)$", blk, re.M) if k in FIELDS}
        if d.get("quote"):
            claims.append(d)
        elif d.get("reasoning"):  # empty claim block: annotator's note on why nothing (more) was extracted
            notes.append(d["reasoning"])
    headline = head.get("headline", "(none)")
    if headline == "(none)":
        headline = head.get("parent headline", "")
    return {"article_id": head["article_id"], "date": head.get("date"), "headline": headline, "text": text, "claims": claims,
            "no_claim_reasoning": " ".join(notes)}


def load_gold(split=None):
    manifest = json.loads((GOLD / "sample.json").read_text(encoding="utf-8"))
    out = []
    for a in manifest["articles"]:
        if split and a["split"] != split:
            continue
        g = parse_sheet(GOLD / "articles" / a["sheet"])
        g["split"], g["sheet"] = a["split"], a["sheet"]
        out.append(g)
    return out
