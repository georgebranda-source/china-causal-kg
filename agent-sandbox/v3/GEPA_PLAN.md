# v3 GEPA prompt optimisation: plan (2026-12-03, not started)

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
- Installed: Ollama 0.40.9 with `qwen3.5:9b-q8_0`. Not installed: `dspy`, `gepa`. The Ollama tray app still fails
  to start ("Unable to init instance"), so runs use headless `ollama serve`.

## 1. Task definition

Input: headline + article text. Output (Ollama JSON-schema-enforced, `think: false`, temperature 0, seed 1,
`num_ctx` 12288): `{"claims": [{"reasoning", "quote", "cause", "effect"}, ...]}`, field order as in the seed prompt.
A single claim with empty quote/cause/effect means "no claims" and is dropped before scoring.

## 2. Models (top 3 of the shortlist)

| # | Model | Ollama tag (verify at pull) | Quant on 16 GB | Notes |
| :-- | :-- | :-- | :-- | :-- |
| 1 | Gemma 4 12B IT | `gemma4:12b` (QAT) | QAT Q4_0 (~8 GB) | QAT is the reason it is ranked 1; keep it rather than a PTQ Q8 |
| 2 | Qwen3.5 9B | `qwen3.5:9b-q8_0` | Q8_0 (installed) | same weights as v1/v2, gives continuity |
| 3 | Ministral 3 14B Instruct 2512 | `ministral-3:14b` | Q6_K (~11.5 GB) if available, else Q4_K_M | text-only, no vision projector |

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
- **Teacher held constant across all 3 students** so differences are attributable to the student model.
  Default: a Claude model via the API (e.g. `claude-opus-5-5`), temperature default; ~30–60 reflection calls per run.
- **Reflection prompt = `v3/teacher_prompt.txt`** (GEPA's `<curr_param>` / `<side_info>` template). It holds the full
  task definition (implied-link cues, exclusions, chain rule, pronoun and causal-verb rules) and an explanation of the
  score: only cause/effect scored, quote ungraded, any non-verbatim span zeroes the claim, FP costs as much as FN,
  no-claim articles are all-or-nothing. The seed prompt carries the same task definition word for word (the rules are
  the user's decisions, and 10 train articles are too few for GEPA to rediscover rare ones such as denials or chains);
  the teacher must keep every rule and may only reword, clarify or add examples. It also says: fix general patterns,
  never copy text from the articles, stay under 700 words (the seed is already ~330).
- Leak check after each run: flag any 8-gram shared between the optimised prompt and train/val/test article text.

## 6. Run order

1. Install `gepa` (+ `scipy`, `anthropic` if Claude is the teacher) into `.venv-kg`; pull the two missing models.
2. Write `metric.py` + tests; pass the gold-vs-gold check.
3. **Baseline**: seed prompt × 3 models × all 30 articles (train/val/test scored separately). Confirms JSON
   reliability, timing, and gives the starting scores. Stop and review with the user here.
4. GEPA per model (Qwen first, since it's installed and has v1/v2 history), one model at a time, resumable via
   `run_dir`.
5. Final: each model's best prompt on test; also a 3×3 cross-table (prompt optimised for model A run on model B) on
   test, to see whether gains are model-specific.
6. Write results + the three optimised prompts to `v3/gepa/out/`, and log decisions and numbers in `agent_notes.md`.

## 7. Files (all under `agent-sandbox/v3/gepa/`)

`gold.py` (parse the gold sheets), `metric.py`, `test_metric.py`, `ollama_client.py` (schema call + cache),
`adapter.py`, `run_gepa.py --model ... --budget ...`, `evaluate.py --prompt ... --split ...`,
`out/<model>/` (GEPA run dir, best prompt, scores, manifest).

## 8. Risks

- **Tiny data**: 23 train / 22 val claims. Val scores will be noisy (one claim ≈ 5 pts of recall) and GEPA can
  overfit the val Pareto set; the test split is the only honest number, and differences of a few points between
  models should not be read as real.
- Prompt growth: evolved prompts can reach thousands of tokens; watch that `num_ctx` 12288 still covers
  prompt + 1,000-word article + output.
- Ollama structured output differs slightly by model family; a model that can't hold the schema at temperature 0
  is dropped and replaced by shortlist #4 (Granite 4.2 8B).
