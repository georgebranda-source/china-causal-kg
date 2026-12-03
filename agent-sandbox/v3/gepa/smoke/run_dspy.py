"""Smoke test B: dspy.GEPA over a dspy.Predict whose signature instructions = the seed prompt (DSPy 3.5, Ollama /v1)."""
import json

import dspy
import pydantic

from common import BUDGET, HERE, SEED_PROMPT, STUDENT, TEACHER, Timer, article, dump
from metric import score_article

OUT = HERE / "out" / "dspy"
API = dict(api_base="http://localhost:11434/v1", api_key="ollama")


class Claim(pydantic.BaseModel):
    reasoning: str
    quote: str
    cause: str
    effect: str


class Extract(dspy.Signature):
    headline: str = dspy.InputField()
    article: str = dspy.InputField()
    claims: list[Claim] = dspy.OutputField()


def as_dicts(pred):
    return [c.model_dump() if hasattr(c, "model_dump") else dict(c) for c in (getattr(pred, "claims", None) or [])]


def metric(gold, pred, trace=None, pred_name=None, pred_trace=None):
    s = score_article(gold.article, gold.gold_claims, as_dicts(pred))
    return dspy.Prediction(score=s["score"], feedback=s["feedback"])


def run(prog, ex):
    try:
        return prog(headline=ex.headline, article=ex.article)
    except Exception as e:  # parse failure -> no claims
        print("student error:", type(e).__name__, str(e)[:200])
        return dspy.Prediction(claims=[])


def main():
    a = article()
    student = dspy.LM(f"openai/{STUDENT}", temperature=0, max_tokens=4000, cache=False, reasoning_effort="none", **API)
    teacher = dspy.LM(f"openai/{TEACHER}", temperature=0.7, max_tokens=16000, cache=False, **API)
    dspy.configure(lm=student)
    ex = dspy.Example(headline=a["headline"], article=a["text"], gold_claims=a["claims"]).with_inputs("headline", "article")
    prog = dspy.Predict(Extract.with_instructions(SEED_PROMPT))

    with Timer() as t0:
        pred = run(prog, ex)
    seed = score_article(a["text"], a["claims"], as_dicts(pred), a["no_claim_reasoning"])
    h = student.history[-1]
    dump(OUT / "seed_call.json", {"adapter": type(dspy.settings.adapter).__name__ if dspy.settings.adapter else "default",
                                  "messages": h.get("messages"), "request_kwargs": h.get("kwargs"),
                                  "response": h.get("outputs"), "secs": t0.s, "score": seed["score"], "feedback": seed["feedback"]})
    n0 = len(student.history)

    gepa = dspy.GEPA(metric=metric, reflection_lm=teacher, max_metric_calls=BUDGET, reflection_minibatch_size=1,
                     use_merge=False, num_threads=1, seed=0, log_dir=str(OUT / "run"), track_stats=True)
    with Timer() as t:
        best = gepa.compile(prog, trainset=[ex], valset=[ex])
    pred = run(best, ex)
    final = score_article(a["text"], a["claims"], as_dicts(pred), a["no_claim_reasoning"])
    stats = best.detailed_results
    dump(OUT / "result.json", {
        "wall_secs": t.s, "seed_score": seed["score"], "final_score": final["score"],
        "val_scores": list(stats.val_aggregate_scores), "n_candidates": len(stats.candidates),
        "student_calls": len(student.history) - n0 - 1, "teacher_calls": len(teacher.history),
        "best_prompt": best.signature.instructions, "final_feedback": final["feedback"],
        "final_messages": student.history[-1].get("messages")})
    dump(OUT / "teacher_calls.json", [{"messages": x.get("messages"), "reply": x.get("outputs"), "usage": x.get("usage")}
                                      for x in teacher.history])
    print(json.dumps({"seed": seed["score"], "final": final["score"], "wall": t.s, "cands": len(stats.candidates)}))


if __name__ == "__main__":
    main()
