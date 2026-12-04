"""Smoke test A: standalone `gepa` package, custom adapter, native Ollama /api/chat with a JSON schema."""
import json

import gepa
from gepa.core.adapter import EvaluationBatch

from common import BUDGET, HERE, SCHEMA, SEED_PROMPT, Timer, article, dump, ollama, user_msg
from metric import score_article

OUT = HERE / "out" / "standalone"
CALLS = {"student": [], "teacher": []}


def extract(system, a):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user_msg(a)}]
    with Timer() as t:
        r = ollama(msgs, fmt=SCHEMA)
    content = r["message"]["content"]
    try:
        claims = json.loads(content)["claims"]
    except Exception:
        claims = []
    CALLS["student"].append({"secs": t.s, "eval_tokens": r.get("eval_count"), "prompt_tokens": r.get("prompt_eval_count")})
    return msgs, content, claims


class Adapter:
    propose_new_texts = None

    def evaluate(self, batch, candidate, capture_traces=False):
        outs, scores, trajs = [], [], []
        for a in batch:
            msgs, content, claims = extract(candidate["system_prompt"], a)
            s = score_article(a["text"], a["claims"], claims, a["no_claim_reasoning"])
            outs.append(content)
            scores.append(s["score"])
            trajs.append({"user": msgs[1]["content"], "response": content, "feedback": s["feedback"]})
        return EvaluationBatch(outputs=outs, scores=scores, trajectories=trajs if capture_traces else None)

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        recs = [{"Inputs": t["user"], "Generated Outputs": t["response"], "Feedback": t["feedback"]}
                for t in eval_batch.trajectories]
        return {c: recs for c in components_to_update}


def teacher(prompt):
    msgs = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
    with Timer() as t:
        r = ollama(msgs, think=True, temperature=0.7, num_predict=16000)
    CALLS["teacher"].append({"secs": t.s, "eval_tokens": r.get("eval_count"), "prompt": msgs,
                             "thinking_chars": len(r["message"].get("thinking") or ""), "reply": r["message"]["content"]})
    return r["message"]["content"]


def main():
    a = article()
    # what the student sees for the seed prompt
    msgs, content, claims = extract(SEED_PROMPT, a)
    seed = score_article(a["text"], a["claims"], claims, a["no_claim_reasoning"])
    dump(OUT / "seed_call.json", {"messages": msgs, "response": content, "score": seed["score"], "feedback": seed["feedback"]})
    CALLS["student"].clear()

    with Timer() as t:
        res = gepa.optimize(seed_candidate={"system_prompt": SEED_PROMPT}, trainset=[a], valset=[a], adapter=Adapter(),
                            reflection_lm=teacher, reflection_minibatch_size=1, max_metric_calls=BUDGET,
                            use_merge=False, seed=0, run_dir=str(OUT / "run"), display_progress_bar=False)
    best = res.best_candidate["system_prompt"]
    msgs, content, claims = extract(best, a)
    final = score_article(a["text"], a["claims"], claims, a["no_claim_reasoning"])
    dump(OUT / "result.json", {
        "wall_secs": t.s, "seed_score": seed["score"], "final_score": final["score"],
        "val_scores": list(res.val_aggregate_scores), "n_candidates": len(res.candidates),
        "student_calls": len(CALLS["student"]), "teacher_calls": len(CALLS["teacher"]),
        "student_secs": sum(c["secs"] for c in CALLS["student"]), "teacher_secs": sum(c["secs"] for c in CALLS["teacher"]),
        "best_prompt": best, "final_feedback": final["feedback"], "final_response": content})
    dump(OUT / "teacher_calls.json", CALLS["teacher"])
    print(json.dumps({"seed": seed["score"], "final": final["score"], "wall": t.s, "cands": len(res.candidates)}))


if __name__ == "__main__":
    main()
