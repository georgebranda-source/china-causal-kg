"""GEPA adapter for v3 claim extraction (v3/GEPA_PLAN.md §4-5). Candidate = {"system_prompt": text}."""
from gepa.core.adapter import EvaluationBatch

from metric import is_empty, score_article
from ollama_client import extract


def render_claims(rec):
    """The student's output as the teacher sees it: every claim with its reasoning, in the order produced."""
    if not rec["parsed"]:
        why = "output was cut off at the token limit" if rec.get("done_reason") == "length" else "output was not valid JSON"
        return f"[{why}; scored as no claims]\n{rec['content'][:3000]}"
    claims = [c for c in rec["claims"] if not is_empty(c)]
    if not claims:
        reasons = [c.get("reasoning", "").strip() for c in rec["claims"] if c.get("reasoning", "").strip()]
        return "No claims extracted." + (f" Model's reasoning: {reasons[0]}" if reasons else "")
    out = []
    for i, c in enumerate(claims, 1):
        out.append(f"Claim {i}\n  reasoning: {c.get('reasoning', '')}\n  quote: {c.get('quote', '')}\n"
                   f"  cause: {c.get('cause', '')}\n  effect: {c.get('effect', '')}")
    return "\n".join(out)


class ExtractionAdapter:
    propose_new_texts = None  # use gepa's reflective proposer with our reflection_prompt_template

    def __init__(self, model, on_eval=None):
        self.model = model
        self.on_eval = on_eval  # optional callback(system_prompt, article, rec, score_dict) for logging

    def evaluate(self, batch, candidate, capture_traces=False):
        outputs, scores, trajs = [], [], []
        for a in batch:
            rec = extract(self.model, candidate["system_prompt"], a)
            s = score_article(a["text"], a["claims"], rec["claims"], a["no_claim_reasoning"])
            if self.on_eval:
                self.on_eval(candidate["system_prompt"], a, rec, s)
            outputs.append(rec["content"])
            scores.append(s["score"])
            trajs.append({"article": a, "rec": rec, "score": s})
        return EvaluationBatch(outputs=outputs, scores=scores, trajectories=trajs if capture_traces else None)

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        recs = []
        for t in eval_batch.trajectories:
            a = t["article"]
            recs.append({
                "Inputs": f"Headline: {a['headline']}\n\nArticle text:\n{a['text']}",
                "Generated Outputs": render_claims(t["rec"]),
                "Feedback": t["score"]["feedback"],
            })
        return {c: recs for c in components_to_update}
