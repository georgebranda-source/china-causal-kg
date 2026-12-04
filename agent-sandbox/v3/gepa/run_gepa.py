"""Run GEPA on the v3 seed prompt for one model, with that model as its own teacher (v3/GEPA_PLAN.md §5).

    python run_gepa.py --model qwen                       # full run: train minibatches of 3, val Pareto set, 500 calls
    python run_gepa.py --model qwen --name smoke_teacher --train-limit 3 --val-limit 3 --budget 15

Writes out/<name>/: run/ (gepa run_dir; re-running the same command resumes from it), teacher_calls.jsonl, evals.jsonl,
best_prompt.txt, candidates.json, leaks.json, manifest.json. The test split is never loaded here.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

if not sys.flags.utf8_mode:  # gepa opens run_log.txt in the locale encoding (cp1252 here): crashes on any non-Latin-1 text
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)

import gepa  # noqa: E402

from adapter import ExtractionAdapter
from gold import load_gold
from leak_check import leaks
from ollama_client import SEED_PROMPT, STUDENT_OPTS, TEACHER_OPTS, TEACHER_PROMPT, make_teacher, model_info, prompt_hash

OUT = Path(__file__).resolve().parent / "out"


class ProgressLog:
    """gepa callback: appends one JSON line per event to out/<name>/progress.jsonl, read by plot_progress.py.

    kind "val": a candidate scored on the full val set (the seed at iteration 0, then each accepted candidate).
    kind "proposal": a teacher proposal judged on its train minibatch (accepted or rejected; scores are minibatch sums).
    `calls` = student metric calls used so far, including this event's evaluations.
    """

    def __init__(self, path, model):
        self.path, self.model, self.calls = path, model, 0

    def write(self, **row):
        row = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "model": self.model, "calls": self.calls, **row}
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def on_budget_updated(self, e):
        self.calls = e["metric_calls_used"]

    def on_valset_evaluated(self, e):
        if e["iteration"] == 0:  # seed: fired before the budget hook exists
            self.calls = max(self.calls, e["num_examples_evaluated"])
        self.write(kind="val", iteration=e["iteration"], candidate=e["candidate_idx"], score=e["average_score"],
                   parents=list(e["parent_ids"]), words=len(e["candidate"]["system_prompt"].split()),
                   scores_by_article={str(k): v for k, v in e["scores_by_val_id"].items()})

    def on_candidate_accepted(self, e):
        self.write(kind="proposal", iteration=e["iteration"], accepted=True, candidate=e["new_candidate_idx"],
                   new_score=e["new_score"])

    def on_candidate_rejected(self, e):
        self.write(kind="proposal", iteration=e["iteration"], accepted=False, old_score=e["old_score"],
                   new_score=e["new_score"], reason=e["reason"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="alias (qwen, gemma, ministral) or Ollama tag")
    ap.add_argument("--name", help="output folder under out/ (default: the model alias)")
    ap.add_argument("--budget", type=int, default=500, help="max_metric_calls (student article evaluations)")
    ap.add_argument("--minibatch", type=int, default=3)
    ap.add_argument("--train-limit", type=int, help="smoke runs: use only the first N train articles")
    ap.add_argument("--val-limit", type=int, help="smoke runs: use only the first N val articles")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    out = OUT / (args.name or args.model.replace(":", "_"))
    out.mkdir(parents=True, exist_ok=True)
    info = model_info(args.model)
    train = load_gold("train")[:args.train_limit]
    val = load_gold("val")[:args.val_limit]
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if manifest and manifest.get("digest") != info["digest"]:
        raise SystemExit(f"{out} was started with digest {manifest.get('digest')}, server has {info['digest']}")
    teacher = make_teacher(args.model, out / "teacher_calls.jsonl")
    manifest.update({
        "model": info["tag"], "digest": info["digest"], "capabilities": info["capabilities"],
        "teacher": "same model", "teacher_think": teacher.think, "teacher_opts": TEACHER_OPTS,
        "student_opts": STUDENT_OPTS, "budget": args.budget, "minibatch": args.minibatch, "gepa_seed": args.seed,
        "gepa_version": getattr(gepa, "__version__", "0.1.4"),
        "train": [a["sheet"] for a in train], "val": [a["sheet"] for a in val],
        "seed_prompt_hash": prompt_hash(SEED_PROMPT),
    })
    manifest.setdefault("started", []).append(time.strftime("%Y-%m-%d %H:%M:%S"))
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    evals = open(out / "evals.jsonl", "a", encoding="utf-8")

    def on_eval(prompt, a, rec, s):
        evals.write(json.dumps({"time": time.strftime("%H:%M:%S"), "sheet": a["sheet"], "split": a["split"],
                                "prompt_hash": prompt_hash(prompt), "score": round(s["score"], 4), "n_pred": s["n_pred"],
                                "n_gold": s["n_gold"], "n_invalid": s["n_invalid"], "parsed": rec["parsed"],
                                "cached": rec["cached"], "secs": rec["secs"]}) + "\n")
        evals.flush()
        timing = "cached" if rec["cached"] else f"{rec['secs']}s"
        print(f"  {a['split']} {a['sheet'][:2]}: {s['score']:.2f} ({s['n_pred']} pred / {s['n_gold']} gold, {timing})",
              flush=True)

    t0 = time.time()
    res = gepa.optimize(
        seed_candidate={"system_prompt": SEED_PROMPT}, trainset=train, valset=val,
        adapter=ExtractionAdapter(args.model, on_eval), reflection_lm=teacher,
        reflection_prompt_template=TEACHER_PROMPT, reflection_minibatch_size=args.minibatch,
        max_metric_calls=args.budget, use_merge=False, seed=args.seed, run_dir=str(out / "run"),
        display_progress_bar=False, track_best_outputs=True,
        callbacks=[ProgressLog(out / "progress.jsonl", args.name or args.model)])
    evals.close()

    scores = list(res.val_aggregate_scores)
    best_i = max(range(len(scores)), key=lambda i: (scores[i], -i))  # ties go to the earlier candidate (the seed first)
    best = res.candidates[best_i]["system_prompt"]
    (out / "best_prompt.txt").write_text(best, encoding="utf-8")
    (out / "candidates.json").write_text(json.dumps([
        {"idx": i, "val_score": scores[i], "parents": res.parents[i], "discovery_eval_count": res.discovery_eval_counts[i],
         "words": len(c["system_prompt"].split()), "prompt": c["system_prompt"]}
        for i, c in enumerate(res.candidates)], indent=1, ensure_ascii=False), encoding="utf-8")
    leak_hits = leaks(best)
    (out / "leaks.json").write_text(json.dumps(leak_hits, indent=1, ensure_ascii=False), encoding="utf-8")
    manifest.update({"finished": time.strftime("%Y-%m-%d %H:%M:%S"), "last_session_secs": round(time.time() - t0),
                     "total_metric_calls": res.total_metric_calls, "n_candidates": len(res.candidates),
                     "seed_val_score": scores[0], "best_idx": best_i, "best_val_score": scores[best_i],
                     "best_prompt_words": len(best.split()), "best_prompt_leaks": len(leak_hits)})
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("model", "n_candidates", "seed_val_score", "best_idx", "best_val_score",
                                               "best_prompt_words", "best_prompt_leaks", "total_metric_calls")}))


if __name__ == "__main__":
    main()
