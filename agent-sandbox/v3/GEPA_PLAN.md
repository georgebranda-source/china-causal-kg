# v3 GEPA prompt optimisation: plan (2026-12-03; code written and smoke-tested, baseline run, GEPA runs not started)

Goal: optimise `v3/seed_prompt.txt` with GEPA separately for the top 3 models of `v3/model_shortlist_rtx5070.md`,
scoring against the hand gold in `v3/gold/articles/`, and compare seed vs. optimised prompts on the held-out test split.

## 0. Facts checked before planning

- **GPU is an RTX 5080 (16 GB)**, not the RTX 5070 (12 GB) the shortlist was written for (`nvidia-smi`, 2026-12-03).
  Every shortlist model fits with room to spare, so quants can go up a tier (see §2).
- Gold: 30 sheets, 10/10/10 train/val/test (from `sample.json`). 68 filled claims; **all 68 quote/cause/effect spans
  are verbatim substrings of the article text** after whitespace collapse. Empty claim blocks = no claims;
  `gold.py` keeps their `reasoning` as the article's `no_claim_reasoning` for the teacher feedback.
  **To do (user):** that reasoning is still empty in the 5 no-claim sheets (02, 06, 08, 14, 18), so false positives on
  them currently get no explanation.

  | split | articles | gold claims | no-claim articles |
  | :-- | --: | --: | --: |
  | train | 10 | 23 | 2 |
  | val | 10 | 22 | 2 |
  | test | 10 | 23 | 1 |

  Rebalanced by hand on 2026-12-03 (sheet 20, 7 claims, test→train; sheet 10, 1 claim, train→test): the drawn split
  gave train 17 / test 29 claims and left train without a dense article, so GEPA would never see one in feedback.
  Re-running `draw_sample.py` would undo this.

- The gold also has `hk_canton` / `place_evidence`, and there is a 150-claim `place_only.md` sample. The seed prompt
  and this plan cover **extraction only**; place classification is out of scope for this run.
- Installed: Ollama 0.40.9 with all three models (§2); `gepa` 0.1.4, `dspy` 3.5.0 (smoke comparison only) and `scipy`
  in `agent-sandbox/.venv-kg`. The Ollama tray app still fails to start ("Unable to init instance"), so runs use
  headless `ollama serve`.

## 1. Task definition

Input: headline + article text. Output (Ollama JSON-schema-enforced, `think: false`, temperature 0, seed 1,
`num_ctx` 32768, `num_predict` 4000): `{"claims": [{"reasoning", "quote", "cause", "effect"}, ...]}`, field order as in the seed prompt.
A single claim with empty quote/cause/effect means "no claims" and is dropped before scoring.

`num_ctx` is 32768 for student and teacher calls alike (changed from 12288 on 2026-12-03): the teacher needs the room
(3 articles + feedback + thinking), and a different `num_ctx` per call makes Ollama reload the model on every switch.

## 2. Models (top 3 of the shortlist)

| # | Model | Ollama tag (pulled 2026-12-03) | Digest | Quant / size | Teacher thinking | Notes |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| 1 | Gemma 4 12B IT | `gemma4:12b-it-qat` | `38044be4f923` | QAT, 7.2 GB | yes | plain `gemma4:12b` (`312246b09fab`) is a different, non-QAT build |
| 2 | Qwen3.5 9B | `qwen3.5:9b-q8_0` | `a8ee95bc3592` | Q8_0, 10 GB | yes | same weights as v1/v2, gives continuity |
| 3 | Ministral 3 14B Instruct 2512 | `ministral-3:14b-instruct-2512-q4_K_M` | `4760c35aeb9d` | Q4_K_M, 9.1 GB | **no** (model has no thinking mode) | no Q6_K is published; Q8_0 is 15 GB, too big with a KV cache. The Ollama build includes the vision projector |

Aliases `gemma`, `qwen`, `ministral` map to these tags in `gepa/ollama_client.py`. Ministral's teacher runs without
thinking, since the model has none; that is part of what "its own teacher" means for it.

Models run one at a time (no concurrent GPU jobs, not alongside PaddleOCR-VL). Record each model's digest in the run manifest.

## 3. Metric (per article, used as GEPA's score)

`v3/gepa/metric.py`, stdlib only (+ `scipy.optimize.linear_sum_assignment`, or a small brute-force/greedy matcher since
articles have ≤10 claims).

1. **Verbatim gate.** For each predicted claim, check `quote`, `cause`, `effect` against the article text after
   whitespace collapse only (no case or punctuation folding, since OCR errors must be kept). If any span fails, the
   claim is *invalid*: it stays in the prediction count (it is a false positive) but scores 0 against every gold claim.
2. **Strip.** For valid claims and gold claims: lowercase, remove punctuation, split on whitespace → token lists for
   cause and effect.
3. **Pair score.** `s(p, g) = (F1_tok(p.cause, g.cause) + F1_tok(p.effect, g.effect)) / 2`, token F1 on multisets
   (SQuAD-style). A swapped cause/effect scores low by construction.
4. **Matching.** One-to-one assignment between predicted and gold claims maximising Σs (Hungarian).
   Matched pairs with s < 0.2 are treated as unmatched (an FP and an FN), so near-zero overlaps don't count as matches.
5. **Article score.** soft P = Σs / |pred|, soft R = Σs / |gold|, score = 2PR/(P+R).
   Edge cases: gold empty and pred empty → 1.0; exactly one of them empty → 0.0.
6. **Reported metrics** (not used by GEPA): micro soft-P/R/F1 over a split, verbatim-failure rate,
   claims-per-article, and the share of predicted cause/effect not inside their own quote.

Unit tests (`v3/gepa/test_metric.py`): gold vs. itself = 1.0 on all 30 articles; a one-char OCR "correction" → claim
invalid; swapped cause/effect → low; extra causal verb in effect → partial score with the verb in the delta; empty/empty → 1.

## 4. Feedback text for the GEPA teacher (reflection LM)

Per article, built from the same matching:

```
Score: 0.62 (soft P 0.71, soft R 0.55). Gold claims: 3, extracted: 2 (1 invalid).

MISSED gold claims (false negatives):
  - quote: "..." | cause: "..." | effect: "..."
      annotator's reasoning: ...
EXTRA extracted claims (false positives):
  - [not verbatim: cause not found in article] quote: "..." | cause: "..." | effect: "..."
  - [no matching gold claim] quote: "..." | cause: "..." | effect: "..."
  Annotator's note on what is not a claim here: ...   (only if the sheet has one)
MATCHED claims with span differences:
  - pair score 0.74; gold quote: "..." | cause: "..." | effect: "..."
      annotator's reasoning: ...
      cause  added: 'the'            dropped: -
      effect added: 'is causing'     dropped: 'japanese'
```

The gold `reasoning` gives the teacher the *why* (e.g. which implied link counts, why a sentence is not causal), which
the span deltas alone cannot; it is the main route by which judgement rules (exclusions, chains) reach the prompt.

Deltas use `difflib.SequenceMatcher` over the stripped token lists, so the teacher sees *which end* of a span was wrong
(boundary errors), not just a bag of words. The article text and the model's own `reasoning` fields are included in the
reflective record as inputs/outputs, per GEPA's normal format.

## 5. GEPA setup

Use the standalone **`gepa`** package with a custom `GEPAAdapter`, not `dspy.GEPA`: the seed prompt is a single free-form
system prompt with an exact JSON output, and the existing v1/v2 code already calls Ollama directly with a JSON schema.
DSPy would add its own signature/adapter formatting on top of the prompt being optimised.

- Candidate: `{"system_prompt": <text>}`, seed = `v3/seed_prompt.txt` verbatim.
- `adapter.evaluate(batch, candidate, capture_traces)`: call Ollama per article, parse, score with §3, return scores +
  trajectories. Cache responses by (model digest, prompt hash, article_id) so re-evaluations and restarts are free.
- `adapter.make_reflective_dataset(...)`: one record per article: Inputs = headline + text, Generated Outputs = the
  model's JSON, Feedback = §4 text.
- trainset = train (10 articles, minibatches of 3); valset = val (10 articles, the Pareto set); **test is never shown
  to GEPA** and is scored once at the end.
- Budget: `max_metric_calls` ≈ 500 per model (≈ 25–35 full-val equivalents). At ~5–10 s per article on the 5080 that is
  ~45–90 min per model; check the per-article time in the baseline step and adjust.
- **Each model is its own teacher.** The reflection LM is the same local Ollama model as the student, with the same
  weights and digest: Qwen teaches Qwen, Gemma teaches Gemma, Ministral teaches Ministral. No external or API model
  (no Anthropic/Claude) is used anywhere in the run. Each run is therefore a self-improvement loop for one model,
  and a result belongs to the model as both student and teacher.
  - Teacher call settings: thinking on where the model supports it, temperature 0.7, **no fixed seed** (a seeded
    teacher repeats the same proposal; see the smoke test in `agent_notes.md` §5s), `num_predict` 16000.
  - Student call settings stay as in §1 (thinking off, temperature 0, seed 1).
  - ~30–60 reflection calls per run, on the same GPU, run one after another with the student calls.
- **Reflection prompt = `v3/teacher_prompt.txt`** (GEPA's `<curr_param>` / `<side_info>` template), shared by all three models. It holds the full
  task definition (implied-link cues, exclusions, chain rule, pronoun and causal-verb rules) and an explanation of the
  score: only cause/effect scored, quote ungraded, any non-verbatim span zeroes the claim, FP costs as much as FN,
  no-claim articles are all-or-nothing. The seed prompt carries the same task definition word for word (the rules are
  the user's decisions, and 10 train articles are too few for GEPA to rediscover rare ones such as denials or chains);
  the teacher must keep every rule and may only reword, clarify or add examples. It also says: fix general patterns,
  never copy text from the articles, stay under 700 words (the seed is already ~330).
- Leak check after each run: flag any 8-gram shared between the optimised prompt and train/val/test article text.

## 6. Run order

1. Install `gepa` + `scipy` into `.venv-kg` (no `anthropic`: every teacher is local); pull the two missing models.
2. Write `metric.py` + tests; pass the gold-vs-gold check.
3. **Baseline**: seed prompt × 3 models × all 30 articles (train/val/test scored separately). Confirms JSON
   reliability, timing, and gives the starting scores. Stop and review with the user here.
   First run 2026-12-03 (`agent_notes.md` §5t) used the *old* seed prompt and split; **re-run it** with the
   finalised seed prompt and the rebalanced split before any GEPA run.
4. GEPA per model (Qwen first, since it's installed and has v1/v2 history), one model at a time, resumable via
   `run_dir`.
5. Final: each model's best prompt on test; also a 3×3 cross-table (prompt optimised for model A run on model B) on
   test, to see whether gains are model-specific.
6. Write results + the three optimised prompts to `v3/gepa/out/`, and log decisions and numbers in `agent_notes.md`.

## 7. Files (all under `agent-sandbox/v3/gepa/`)

All written 2026-12-03:

- `gold.py`: parses the gold sheets.
- `metric.py`: the §3 metric and §4 feedback.
- `test_metric.py`: 18 unittest cases; run with `python -m unittest test_metric`.
- `ollama_client.py`: model aliases, call settings, the schema call with a disk cache in `cache/`, and the self-teacher.
- `adapter.py`: the GEPA adapter.
- `leak_check.py`: the 8-gram leak check.
- `run_gepa.py --model qwen [--budget 500 --minibatch 3]`: writes `out/<model>/` (`run/`, `best_prompt.txt`,
  `candidates.json`, `evals.jsonl`, `teacher_calls.jsonl`, `progress.jsonl`, `leaks.json`, `manifest.json`).
- `plot_progress.py [--runs ...] [--watch 60]`: line chart of best val score vs. student calls, one line per model,
  from each run's `progress.jsonl` -> `out/progress.html` (hover readout + table). Re-running the same command
  resumes the run.
- `evaluate.py --name ... --prompts seed,qwen,... --models ... --splits ...`: writes `out/eval/<name>/` (`rows.jsonl`,
  `summary.json`, `summary.md`).
- `smoke/`: the earlier framework comparison, kept for reference.

## 8. Risks

- **Tiny data**: 23 train / 22 val claims. Val scores will be noisy (one claim ≈ 5 pts of recall) and GEPA can
  overfit the val Pareto set; the test split is the only honest number, and differences of a few points between
  models should not be read as real.
- Prompt growth: evolved prompts can reach thousands of tokens; watch that `num_ctx` 32768 still covers
  prompt + 1,000-word article + output (it easily should).
- **Self-teaching** confounds two things: a weaker model is also a weaker reflector, so differences between models
  mix student ability with teacher ability. The 3×3 cross-table (§6 step 5) partly separates them (a prompt written by
  model A, run on model B).
- Teacher context: a reflection call holds 3 articles, their outputs and feedback, plus thinking. `num_ctx` is therefore
  32768 (§1), and every teacher call's prompt and output token counts go to `teacher_calls.jsonl`. In the Qwen smoke test
  with the custom teacher prompt, a call took ~2.5k prompt and ~4–4.5k output tokens (thinking included) and ~50 s, so
  teacher calls add ~25–50 min per run.
- Ollama structured output differs slightly by model family; a model that can't hold the schema at temperature 0
  is dropped and replaced by shortlist #4 (Granite 4.2 8B).
