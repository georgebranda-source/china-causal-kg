"""Draw the v3 gold sample and write the annotation sheets (user, 2026-12-02).

Population: v2's selected articles (May 1925 - Apr 1926) with at least one strike CORE term in headline or text.
Sample 1 (extraction + place): 30 articles, proportional to strike-term strata (1 / 2-3 / 4-7 / 8+), systematic by date
within each stratum, split 10/10/10 (train/val/test) by article, balanced by stratum.
Sample 2 (place only): 150 v2 kept claims from other eligible articles, proportional by stratum, split ~50/50/50 by article.
Stdlib only. Usage (from agent-sandbox/): python v3/gold/draw_sample.py
"""
import difflib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

SEED = 20261202
N_ARTICLES, N_PLACE = 30, 150
MAX_WORDS = 1000
HERE = Path(__file__).resolve().parent
SANDBOX = HERE.parents[1]
V1, V2 = SANDBOX / "v1" / "out", SANDBOX / "v2" / "out"

CORE = set("strike strikes striker strikers striking walkout walkouts boycott boycotts boycotted picket pickets "
           "picketing lockout stoppage downedtools".split())  # ocr/strike_screen.py CORE
STRATA = [("1", 1, 1), ("2-3", 2, 3), ("4-7", 4, 7), ("8+", 8, 10 ** 9)]
SPLITS = ("train", "val", "test")

# Exclusions -------------------------------------------------------------------------------------------------------
EXTRACT_SHOT_PATTERNS = ["^SHANGHAI STRIKE", "HAWKERS' REWARD", "SHOT IN FACE", "FOUND DEAD"]  # v1 prompt_v1.EXAMPLES
NORMALISE_SHOTS = ["page_001_NPCM19250616_01_0001#5", "page_001_NPCM19250720_01_0001#20", "page_001_NPCM19250623_01_0001#19",
                   "page_001_NPCM19250609_01_0001#10", "page_001_NPCM19250620_01_0001#9"]  # v1 normalise_prompt.EXAMPLES
RULINGS = [("due to low wages", "1925-06-16"), ("Indian soldiers have been sent", "1925-06-30"), ("forced, the Chairman", "1925-06-02"),
           ("co-operated with the defence", "1925-06-16"), ("cause of his death beyond", "1925-07-06"), ("too heavily loaded", "1925-06-20"),
           ("exploit the local strike", "1925-07-10"), ("In consequence of this and in order", "1925-07-09"),
           ("has protested to the British Consul", "1925-06-16"), ("most necessary in view", "1925-06-16"), ("threatening letters", "1925-07-03"),
           ("stayedores", "1925-07-03"), ("hesitators opened", "1925-06-27"), ("all Chinese have left Shameen", "1925-06-30"),
           ("mobbed and prevented", "1925-06-12"), ("compelled to supplement", "1925-06-23"), ("Tung Wah hospital will probably", "1925-06-27"),
           ("If these measures were adopted", "1925-07-10"), ("no connection whatever", "1925-07-06"), ("hardly operative", "1925-06-12")]  # v1 rulings_test.CASES
ALWAYS_FAILS = ["page_009_NPCM19250608_01_0009#7"]
FAINT_REFILMED_PAGES = ["page_005_NPCM19250727_01_0005", "page_002_NPCM19251019_01_0002", "page_007_NPCM19251015_01_0007",
                        "page_001_NPCM19250904_01_0001", "page_009_NPCM19260209_01_0009", "page_003_NPCM19260630_01_0003"]  # v1 refilmed.PAIRS


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def heads(a):
    return " ".join(x for x in (a.get("headline"), a.get("parent_headline")) if x)


def term_count(a):
    t = (heads(a) + " " + a["text"]).lower().replace("-", "")
    return sum(w in CORE for w in re.findall(r"[a-z]+", t))


def stratum(k):
    return next(name for name, lo, hi in STRATA if lo <= k <= hi)


def largest_remainder(sizes, n):
    total = sum(sizes.values())
    quota = {k: n * v / total for k, v in sizes.items()}
    alloc = {k: int(q) for k, q in quota.items()}
    for k in sorted(quota, key=lambda k: -(quota[k] - alloc[k]))[:n - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


def sort_key(a):
    return (a["date"], a["page"], int(a["article"]))


def main():
    rng = random.Random(SEED)
    arts = load(V2 / "articles_selected.jsonl")
    for a in arts:
        a["terms"], a["words"] = term_count(a), len(a["text"].split())
    pop = [a for a in arts if a["terms"] >= 1]

    excluded = defaultdict(set)
    v1_arts = load(V1 / "articles_all.jsonl")  # as v1 extract.main: build_shots(load("articles_all.jsonl", BASE))
    for pat in EXTRACT_SHOT_PATTERNS:  # same lookup as v1 extract.build_shots
        a = next(r for r in v1_arts if r["headline"] and re.search(pat, r["headline"]))
        excluded["extraction few-shot example"].add(f"{a['page']}#{a['article']}")
    excluded["normalisation few-shot example"].update(NORMALISE_SHOTS)
    for mark, date in RULINGS:
        hits = [a["article_id"] for a in arts if a["date"] == date and mark in norm(a["text"])]
        excluded["rulings test article"].update(hits)
    excluded["fails extraction every time"].update(ALWAYS_FAILS)
    excluded["fainter copy of a re-filmed page"].update(a["article_id"] for a in pop if a["page"] in FAINT_REFILMED_PAGES)
    excluded[f"over {MAX_WORDS} words"].update(a["article_id"] for a in pop if a["words"] > MAX_WORDS)
    ex_ids = set().union(*excluded.values())
    elig = [a for a in pop if a["article_id"] not in ex_ids]

    by_s = defaultdict(list)
    for a in elig:
        by_s[stratum(a["terms"])].append(a)
    pop_sizes = Counter(stratum(a["terms"]) for a in pop)
    alloc = largest_remainder(pop_sizes, N_ARTICLES)  # proportional to the population, before exclusions

    # sample 1: systematic by date within stratum
    sample = []
    for name, _, _ in STRATA:
        rows, n = sorted(by_s[name], key=sort_key), alloc[name]
        step = len(rows) / n
        start = rng.uniform(0, step)
        sample += [{**rows[int(start + i * step)], "stratum": name} for i in range(n)]

    # split: each stratum spread over the three splits; the strata's leftover articles go to different splits
    order = list(SPLITS)
    rng.shuffle(order)
    extra_i = 0
    for name, _, _ in STRATA:
        rows = [a for a in sample if a["stratum"] == name]
        rng.shuffle(rows)
        base, rem = divmod(len(rows), 3)
        targets = []
        for s in SPLITS:
            targets += [s] * base
        for _ in range(rem):
            targets.append(order[extra_i % 3])
            extra_i += 1
        for a, s in zip(rows, targets):
            a["split"] = s

    # repeated text inside the sample must share a split
    repeats = []
    for i, a in enumerate(sample):
        for b in sample[i + 1:]:
            r = difflib.SequenceMatcher(None, a["text"][:3000], b["text"][:3000], autojunk=False).ratio()
            if r >= 0.6:
                repeats.append((a["article_id"], b["article_id"], round(r, 2)))
    if repeats:
        raise SystemExit(f"repeated text in sample, resolve by hand: {repeats}")

    # sample 2: place-only claims from other eligible articles
    sample_ids = {a["article_id"] for a in sample}
    elig_by_id = {a["article_id"]: a for a in elig}
    claims = [c for c in load(V2 / "normalised.jsonl") if c["article_id"] in elig_by_id and c["article_id"] not in sample_ids]
    c_by_s = defaultdict(list)
    for c in claims:
        c_by_s[stratum(elig_by_id[c["article_id"]]["terms"])].append(c)
    c_alloc = largest_remainder({k: len(v) for k, v in c_by_s.items()}, N_PLACE)
    place = []
    for name, _, _ in STRATA:
        place += [{**c, "stratum": name} for c in rng.sample(sorted(c_by_s[name], key=lambda c: c["key"]), c_alloc[name])]
    # group by article, and join articles that share a quote (reprints), then fill the splits greedily
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x
    by_quote = defaultdict(list)
    for c in place:
        find(c["article_id"])
        by_quote[norm(c["quote"]).lower()].append(c["article_id"])
    for ids in by_quote.values():
        for other in ids[1:]:
            parent[find(other)] = find(ids[0])
    groups = defaultdict(list)
    for c in place:
        groups[find(c["article_id"])].append(c)
    glist = list(groups.values())
    rng.shuffle(glist)
    glist.sort(key=len, reverse=True)
    fill = Counter({s: 0 for s in SPLITS})
    for g in glist:
        s = min(SPLITS, key=lambda s: (fill[s], rng.random()))
        for c in g:
            c["split"] = s
        fill[s] += len(g)

    write_sheets(sample, place, elig_by_id)
    manifest = {
        "seed": SEED, "drawn": "2026-12-02", "source": "v2/out/articles_selected.jsonl, v2/out/normalised.jsonl",
        "population": {"articles_with_strike_term": len(pop), "by_stratum": dict(pop_sizes)},
        "excluded": {k: sorted(v) for k, v in excluded.items()},
        "eligible_by_stratum": {k: len(v) for k, v in by_s.items()},
        "allocation": alloc,
        "articles": [{"sheet": sheet_name(i, a), "article_id": a["article_id"], "date": a["date"], "terms": a["terms"],
                      "words": a["words"], "stratum": a["stratum"], "split": a["split"]} for i, a in enumerate(sample, 1)],
        "place_only": {"allocation": c_alloc, "split_sizes": dict(fill),
                       "claims": [{"n": i, "key": c["key"], "article_id": c["article_id"], "stratum": c["stratum"], "split": c["split"]}
                                  for i, c in enumerate(place_order(place), 1)]},
    }
    (HERE / "sample.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("population", "eligible_by_stratum", "allocation")}))
    print("excluded:", {k: len(v) for k, v in excluded.items()})
    print("split x stratum:", sorted(Counter((a["split"], a["stratum"]) for a in sample).items()))
    print("place:", c_alloc, dict(fill))


def sheet_name(i, a):
    return f"{i:02d}_{a['article_id'].replace('#', '_a')}.md"


def place_order(place):
    return sorted(place, key=lambda c: (c["date"], c["article_id"], c["key"]))


def header(a):
    return "\n".join([f"- article_id: `{a['article_id']}`", f"- date: {a['date']}", f"- headline: {a.get('headline') or '(none)'}",
                      f"- parent headline: {a.get('parent_headline') or '(none)'}", f"- source: {a.get('source') or '(none)'}",
                      f"- dateline: {a.get('dateline') or '(none)'}", f"- words: {len(a['text'].split())}"])


CLAIM_BLOCK = """### Claim 1
- reasoning:
- quote:
- cause:
- effect:
- hk_canton:
- place_evidence:
- note:
"""

ARTICLE_HELP = """Mark every causal claim in the text under your rulings (see the annotation guide). Copy one block per claim.
- reasoning: why this is a causal claim: the words that state the link, and which way it runs
- quote: copied exactly from the text below, the shortest span showing the claim
- cause / effect: short phrases in your words
- hk_canton: `yes` if the effect takes place in Hongkong or Canton, else `no`
- place_evidence (optional): the words that decided hk_canton, e.g. "dateline: Canton" or "headline LOCAL STRIKE"
- note (optional): anything unsure
If the article has no causal claims, replace the block with `none`."""


def write_sheets(sample, place, elig_by_id):
    d = HERE / "articles"
    d.mkdir(exist_ok=True)
    existing = [p.name for p in d.glob("*.md")] + (["place_only.md"] if (HERE / "place_only.md").exists() else [])
    if existing:  # sheets hold the user's annotations: never overwrite them
        raise SystemExit(f"sheets already exist, not overwritten ({len(existing)} files); move them away to redraw")
    for i, a in enumerate(sample, 1):
        body = (f"# Gold article {i:02d}\n\n{header(a)}\n\n## Text\n\n```text\n{a['text']}\n```\n\n## Instructions\n\n{ARTICLE_HELP}\n\n"
                f"## Claims\n\n{CLAIM_BLOCK}")
        (d / sheet_name(i, a)).write_text(body, encoding="utf-8")
    out = ["# Place-only gold claims\n",
           "For each claim, label where its **effect** takes place. Read the article for context; the claim is as v2 extracted it.",
           "- hk_canton: `yes` if the effect takes place in Hongkong or Canton, `no` if elsewhere or not determinable",
           "- place_evidence (optional): the words that decided it",
           "- note (optional): anything unsure, or if the extracted claim itself is wrong\n"]
    by_art = defaultdict(list)
    for c in place_order(place):
        by_art[c["article_id"]].append(c)
    n = 0
    for aid, cs in by_art.items():
        a = elig_by_id[aid]
        out.append(f"---\n\n## {aid}\n\n{header(a)}\n\n```text\n{a['text']}\n```\n")
        for c in cs:
            n += 1
            out.append(f"### Place claim {n}\n- quote: {c['quote']}\n- cause: {c['cause']}\n- effect: {c['effect']}\n"
                       f"- hk_canton:\n- place_evidence:\n- note:\n")
    (HERE / "place_only.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
