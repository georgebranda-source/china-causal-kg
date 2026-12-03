"""Time the student (seed prompt, no thinking) on the 20 train+val gold articles, to size a full GEPA run."""
import json
from common import SCHEMA, SEED_PROMPT, Timer, dump, HERE, ollama, user_msg
from gold import load_gold
from metric import score_article
rows = []
for a in load_gold("train") + load_gold("val"):
    msgs = [{"role": "system", "content": SEED_PROMPT}, {"role": "user", "content": user_msg(a)}]
    with Timer() as t:
        r = ollama(msgs, fmt=SCHEMA)
    try:
        claims = json.loads(r["message"]["content"])["claims"]
    except Exception:
        claims = None
    s = score_article(a["text"], a["claims"], claims or [], a["no_claim_reasoning"])["score"]
    rows.append({"sheet": a["sheet"][:2], "split": a["split"], "words": len(a["text"].split()), "secs": t.s,
                 "prompt_tok": r.get("prompt_eval_count"), "out_tok": r.get("eval_count"),
                 "tok_per_s": round(r["eval_count"] / (r["eval_duration"] / 1e9), 1), "parsed": claims is not None,
                 "n_pred": len(claims or []), "n_gold": len(a["claims"]), "score": round(s, 2)})
    print(rows[-1], flush=True)
dump(HERE / "out" / "student_timing.json", rows)
secs = [r["secs"] for r in rows]
print("mean", round(sum(secs) / len(secs), 1), "max", max(secs), "total", round(sum(secs), 1),
      "mean score", round(sum(r["score"] for r in rows) / len(rows), 3))
