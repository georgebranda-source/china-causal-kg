"""Score prompts × models × splits on the v3 gold (v3/GEPA_PLAN.md §3.6, §6).

    python evaluate.py --name baseline --prompts seed --models qwen,gemma,ministral --splits train,val,test
    python evaluate.py --name final --prompts seed,qwen,gemma,ministral --models qwen,gemma,ministral --splits test

A prompt is `seed` (v3/seed_prompt.txt), a run name (out/<name>/best_prompt.txt) or a file path. Student calls go
through the ollama_client cache, so repeated cells are free. Models run one after another (all prompts for a model
before the next model, so Ollama loads each model once).

Writes out/eval/<name>/: rows.jsonl (one row per article), summary.json, summary.md.
"""
import argparse
import json
import time
from pathlib import Path

from gold import load_gold
from metric import is_empty, score_article, ws
from ollama_client import SEED_PROMPT, extract, model_info, prompt_hash

OUT = Path(__file__).resolve().parent / "out"


def load_prompt(p):
    if p == "seed":
        return SEED_PROMPT
    run = OUT / p / "best_prompt.txt"
    if run.exists():
        return run.read_text(encoding="utf-8")
    return Path(p).read_text(encoding="utf-8")


def summarise(rows):
    n = len(rows)
    preds = sum(r["n_pred"] for r in rows)
    golds = sum(r["n_gold"] for r in rows)
    matched = sum(r["matched_sum"] for r in rows)
    p = matched / preds if preds else 0.0
    r_ = matched / golds if golds else 0.0
    return {
        "articles": n,
        "mean_article_score": sum(r["score"] for r in rows) / n,  # what GEPA optimises
        "micro_soft_p": p, "micro_soft_r": r_, "micro_soft_f1": 2 * p * r_ / (p + r_) if p + r_ else 0.0,
        "gold_claims": golds, "pred_claims": preds, "claims_per_article": preds / n,
        "verbatim_fail_rate": sum(r["n_invalid"] for r in rows) / preds if preds else 0.0,
        "span_outside_quote_rate": sum(r["n_outside_quote"] for r in rows) / preds if preds else 0.0,
        "parse_failures": sum(not r["parsed"] for r in rows),
        "truncated": sum(r["done_reason"] == "length" for r in rows),
        "empty_on_claim_articles": sum(r["n_pred"] == 0 and r["n_gold"] > 0 for r in rows),
        "mean_secs_uncached": (lambda s: sum(s) / len(s) if s else None)([r["secs"] for r in rows if not r["cached"]]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--prompts", default="seed")
    ap.add_argument("--models", default="qwen,gemma,ministral")
    ap.add_argument("--splits", default="train,val,test")
    args = ap.parse_args()
    prompts = {p: load_prompt(p) for p in args.prompts.split(",")}
    splits = args.splits.split(",")
    articles = [a for s in splits for a in load_gold(s)]
    out = OUT / "eval" / args.name
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    for model in args.models.split(","):
        info = model_info(model)
        for pname, prompt in prompts.items():
            print(f"== {model} ({info['digest'][:12]}) × prompt {pname} ({prompt_hash(prompt)})", flush=True)
            for a in articles:
                rec = extract(model, prompt, a)
                s = score_article(a["text"], a["claims"], rec["claims"], a["no_claim_reasoning"])
                pred = [c for c in rec["claims"] if not is_empty(c)]
                outside = sum(1 for c in pred if ws(c.get("cause")) not in ws(c.get("quote"))
                              or ws(c.get("effect")) not in ws(c.get("quote")))
                rows.append({"model": model, "tag": info["tag"], "digest": info["digest"], "prompt": pname,
                             "prompt_hash": prompt_hash(prompt), "split": a["split"], "sheet": a["sheet"],
                             "article_id": a["article_id"], "score": s["score"], "p": s["p"], "r": s["r"],
                             "matched_sum": sum(x[2] for x in s["matches"]), "n_gold": s["n_gold"], "n_pred": s["n_pred"],
                             "n_invalid": s["n_invalid"], "n_outside_quote": outside, "parsed": rec["parsed"],
                             "done_reason": rec.get("done_reason"), "secs": rec["secs"], "cached": rec["cached"],
                             "feedback": s["feedback"]})
                timing = "cached" if rec["cached"] else f"{rec['secs']}s"
                print(f"  {a['split']:5s} {a['sheet'][:2]}: {s['score']:.2f} "
                      f"({s['n_pred']} pred / {s['n_gold']} gold, {s['n_invalid']} invalid, {timing})", flush=True)

    with open(out / "rows.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = []
    for model in args.models.split(","):
        for pname in prompts:
            for split in splits:
                cell = [r for r in rows if r["model"] == model and r["prompt"] == pname and r["split"] == split]
                summary.append({"model": model, "prompt": pname, "split": split, **summarise(cell)})
    (out / "summary.json").write_text(json.dumps({"written": time.strftime("%Y-%m-%d %H:%M:%S"), "args": vars(args),
                                                  "digests": {m: model_info(m)["digest"] for m in args.models.split(",")},
                                                  "cells": summary}, indent=1), encoding="utf-8")
    cols = [("mean_article_score", "art. score"), ("micro_soft_p", "soft P"), ("micro_soft_r", "soft R"),
            ("micro_soft_f1", "soft F1"), ("pred_claims", "pred"), ("gold_claims", "gold"),
            ("verbatim_fail_rate", "verbatim fail"), ("span_outside_quote_rate", "span ∉ quote"),
            ("empty_on_claim_articles", "empty on claim art."), ("parse_failures", "parse fail"),
            ("mean_secs_uncached", "s/article")]
    lines = ["| model | prompt | split | " + " | ".join(c[1] for c in cols) + " |",
             "| :-- | :-- | :-- | " + " | ".join("--:" for _ in cols) + " |"]
    for c in summary:
        vals = [("—" if c[k] is None else f"{c[k]:.2f}" if isinstance(c[k], float) else str(c[k])) for k, _ in cols]
        lines.append(f"| {c['model']} | {c['prompt']} | {c['split']} | " + " | ".join(vals) + " |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
