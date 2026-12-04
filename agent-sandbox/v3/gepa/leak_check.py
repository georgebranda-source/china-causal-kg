"""Flag word 8-grams shared between a prompt and any gold article text (v3/GEPA_PLAN.md §5).

Tokens are lowercased with punctuation removed (metric.toks). n-grams already in the seed or teacher prompt are not leaks.

    python leak_check.py PROMPT_FILE [--n 8]
"""
import argparse
import json
import sys

from gold import load_gold
from metric import toks
from ollama_client import SEED_PROMPT, TEACHER_PROMPT


def ngrams(text, n):
    t = toks(text)
    return {tuple(t[i:i + n]) for i in range(len(t) - n + 1)}


def leaks(prompt, n=8):
    allowed = ngrams(SEED_PROMPT, n) | ngrams(TEACHER_PROMPT, n)
    p = ngrams(prompt, n) - allowed
    hits = []
    for a in load_gold():
        shared = p & ngrams(a["headline"] + " " + a["text"], n)
        if shared:
            hits.append({"sheet": a["sheet"], "split": a["split"], "n_shared": len(shared),
                         "ngrams": sorted(" ".join(g) for g in shared)[:20]})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt_file")
    ap.add_argument("--n", type=int, default=8)
    args = ap.parse_args()
    hits = leaks(open(args.prompt_file, encoding="utf-8").read(), args.n)
    print(json.dumps(hits, indent=1, ensure_ascii=False) if hits else "no leaks")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
