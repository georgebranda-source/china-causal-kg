# Local Open-Source Model Shortlist for `v3/gold` Causal Extraction + GEPA (RTX 5070)

**Date:** 2026-12-03  
**Target Task:** `agent-sandbox/v3/gold` (Sample 1: joint causal span extraction + `hk_canton` place classification; Sample 2: `place_only.md` regional effect classification)  
**Optimizer:** GEPA (`dspy.GEPA` / reflective Pareto prompt evolution)  
**Target Hardware:** NVIDIA GeForce RTX 5070 Desktop (12 GB GDDR7, Blackwell SM120, 672 GB/s bandwidth, 5th-Gen FP8/NVFP4 Tensor Cores)

---

## 1. Task & Hardware Constraints Driving Selection

### 1.1 Why `v3/gold` Is Harder Than `v1`/`v2`
Reviewing `v3/seed_prompt.txt`, `v3/gold/annotation_guide.md`, `v3/gold/draw_sample.py`, and the `train` split annotations reveals five tight requirements that determine which models will actually respond to GEPA optimization:

1. **Three-Span Verbatim Substring Fidelity (OCR Errors Included):** Unlike `v1`/`v2` (where `cause` and `effect` were cleaned-up rephrasings), `v3` requires `quote`, `cause`, **and** `effect` to be copied verbatim from noisy 1925–1926 *China Mail* OCR text (preserving artifacts like `"con-swains"`, `"and' liquid fuel"`, and duplicated column-splice words `"chiefly affects the ally partial, chiefly affects"`). **Implication:** Aggressive sub-4-bit quantizations (`IQ2`/`IQ3`) are disqualified—token-probability smoothing causes models to "autocorrect" OCR typos and fail exact span matching.
2. **Nuanced Syntactic Span-Boundary Rules (High GEPA Sensitivity):**
   - Never include the causal verb in `cause`.
   - Include the causal verb in `effect` **if and only if** semantically informative (`"destroyed about fifty houses"`, `"affects the Japanese cotton mills"`), omitting bare causal linkers (`"is causing"` -> `effect: "a crisis in German industry"`).
   - **Pronoun Antecedent Expansion:** When `"it"` or `"This"` is the direct syntactic argument of the causal phrase (`"at the bottom of it"`, `"This explains..."`), expand `quote` across prior sentences and extract the descriptive antecedent span (`"the present situation there"`, `"Ten million tons lying in the Ruhr must be sold"`), not the pronoun.
   - **Implication for GEPA:** GEPA evolves explicit natural-language boundary instructions from error traces. A student model's GEPA ceiling is bounded by its **multi-constraint instruction adherence (`IFEval` / `IFBench`)**. Models below ~88% `IFEval` routinely ignore conditional negative constraints once prompts grow past 1,500 tokens.
3. **Pragmatic & Discourse Reasoning on 1920s Colonial Prose:** Models must separate genuine implicit adjacent-sentence causality (`shortage of kerosine -> attempts to smuggle`) from mere sequence (`squall -> collision`), skip rebutted/denied claims (`1925-07-28` European residents protesting Home papers' claims), and avoid false safety refusals on historical strike/riot/colonial text.
4. **1920s Treaty-Port & Pearl River Delta Geography (`hk_canton`):** Classifying `hk_canton` across Sample 1 and Sample 2 (`place_only.md`) requires connecting datelines, *Reuter's* headers, colonial terms (`"the Colony"`, `"Shameen"`), and regional Guangdong towns (`Kongmoon`, `Pakkai`) to the HK/Canton strike orbit while excluding Shanghai (`Chapei`, `Yangtzepoo`, `International Settlement`) and Peking.
5. **Latency Budget Across GEPA Rollouts + Corpus Inference:**
   - Articles in `v3/gold` are capped at `MAX_WORDS = 1000` (~1,400 tokens). With a GEPA-evolved prompt + few-shot examples (~2,000–4,000 tokens) and output (~300–800 tokens), `num_ctx = 8192` to `12288` is ideal.
   - A GEPA run typically executes **400–1,000+ rollouts**, followed by corpus extraction over **1,403+ articles**.
   - At **4–7 s/article** (non-thinking, using the `reasoning`-first JSON field already in `v3/seed_prompt.txt`), 600 GEPA rollouts take **~40–70 minutes**. Unbounded `<think>` models generating 5,000–8,000 reasoning tokens (~60–90 s/article, as seen in `agent_notes.md` §5d) would take **10–15 hours per GEPA run** and risk JSON cutoff. Models must therefore perform strongly in **non-thinking** or **strictly capped low-effort thinking** modes.

### 1.2 Exact VRAM Math for Desktop RTX 5070 (12 GB GDDR7)
- **Total VRAM:** 12,288 MiB (~12.0 GB)
- **Windows 11 DWM / Display / CUDA Context Overhead:** ~0.7–1.0 GB
- **KV Cache + Compute Buffers (`8K–12K` context, FlashAttention + FP16/`Q8_0` KV):** ~0.6–1.4 GB (smaller on hybrid Gated DeltaNet / Mamba-2 architectures)
- **Hard Model-Weight Ceiling for 100% Pure-VRAM Execution:** **~9.5–10.0 GB**
  - **8B–9B Dense Models:** Fit at **`Q8_0` (8.5–9.8 GB)** or **`Q6_K` (6.5–7.6 GB)** — near-lossless precision, 60–100 tok/s.
  - **12B–15B Dense Models:** Fit at **QAT `Q4_0` / `Q4_K_M` (7.5–9.0 GB)** — maximum dense capacity without spilling over PCIe, 40–65 tok/s.

*(Note: If your RTX 5070 is a **Laptop 8 GB GDDR7** variant rather than Desktop 12 GB, see §5.4 for the adjusted quantization table.)*

---

## 2. Core 5-Model Shortlist (100% Pure-VRAM, OSI Open-Source Licenses)

All five primary recommendations use **OSI-approved open-source licenses (`Apache-2.0` or `MIT`)**, represent **five independent model families/tokenizers** (maximizing scientific validity when comparing GEPA-optimized prompts), and run **100% in 12 GB VRAM**.

| Rank | Model | License | Params & Arch | Recommended Quant (VRAM Weights) | IFEval / IFBench | MMLU-Pro / GPQA-D | Est. RTX 5070 Speed | Primary Role in Study |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Google Gemma 4 12B IT (QAT)** | Apache 2.0 | 11.95B Unified Dense | Official QAT `Q4_0` / `Q4_K_M` (~7.8–8.5 GB) | **97.2%** IFEval | 77.2% / 78.8% | ~50–65 tok/s *(~80+ w/ MTP)* | **Overall Frontrunner:** Highest rule-following ceiling for GEPA + native 4-bit QAT preserves verbatim OCR fidelity |
| **2** | **Alibaba Qwen3.5 9B** | Apache 2.0 | ~9.5B Hybrid (Gated DeltaNet + Attn) | `Q6_K` (~7.6 GB) or `Q8_0` (~9.8 GB w/ `q8_0` KV) | **91.5%** IFEval / **68%** IFBench | **82.5%** / **81.7%** | ~60–85 tok/s | **Incumbent & Reasoning Leader:** Direct `v1`/`v2` baseline; crushes older 14B models; best Chinese place/name priors |
| **3** | **Mistral Ministral 3 14B Instruct (2512)** | Apache 2.0 | 13.5B Dense (Cascade Distilled) | `Q4_K_M` (~8.24 GB, text-only GGUF) | ~96.9% norm. retention | ~79.4% MMLU / 71.2% GPQA* | ~42–55 tok/s | **Max-Dense Non-Thinking Pick:** Largest pure-VRAM dense LLM; excels on archaic British journalistic/diplomatic English |
| **4** | **IBM Granite 4.2 8B** | Apache 2.0 | ~8B–9B Dense Reasoning | `Q8_0` (~8.8 GB), `Q6_K` (~6.6 GB), or `NVFP4` (~5.0 GB) | RLVR IFEval + Grounding | 74.0% / 64.1% | ~75–105 tok/s | **Extractive Grounding & Speed Specialist:** Enterprise IE/faithfulness alignment + native `off`/`low`/`full` thinking modes |
| **5** | **ServiceNow Apriel 1.6 15B Thinker** | MIT | 15B Dense Reasoning | `Q4_K_M` (~8.79 GB, skip `mmproj`) | **69.0%** IFBench | 79.0% / 73.0% | ~38–48 tok/s *(CoT overhead)* | **High-Capacity Reasoning Benchmark:** Tests whether a 15B RLVR thinker beats non-thinking models on implicit links & `hk_canton` |

*\*GPQA Diamond 71.2% reported on the sibling `Ministral-3-14B-Reasoning-2512` checkpoint.*

---

### Detailed Profiles & Setup Notes

#### 1. Google Gemma 4 12B IT (QAT) — *Top Overall Recommendation for GEPA*
- **Identifiers:**
  - Hugging Face: `google/gemma-4-12B-it-qat-q4_0-unquantized`, `unsloth/gemma-4-12B-it-qat-GGUF`
  - Ollama: `ollama pull gemma4:12b`
- **Why it belongs on the shortlist:**
  - **97.2% strict `IFEval`** is near-frontier for a local model fitting in 12 GB VRAM. When GEPA synthesizes multi-clause span boundary rules (e.g., verb inclusion exceptions + antecedent pronoun expansion), Gemma 4 12B has the highest probability of obeying all rules simultaneously without regressions.
  - **Quantization-Aware Training (QAT):** Standard post-training 4-bit quantization degrades exact character reproduction on noisy text. Google trained the QAT checkpoint specifically for 4-bit execution, retaining near-`BF16` token fidelity inside an ~8 GB weight footprint.
  - **Low Verbosity & Speculative MTP:** Artificial Analysis highlights Gemma 4's exceptional token efficiency compared to verbose reasoners. If run via `llama.cpp`, pairing `unsloth/gemma-4-12B-it-qat-GGUF` with its bundled Multi-Token Prediction drafter (`mtp-gemma-4-12B-it.gguf`) yields up to ~60% faster lossless generation.
  - **License Upgrade:** Unlike Gemma 3's custom terms, Gemma 4 is licensed under **Apache 2.0**.

#### 2. Alibaba Qwen3.5 9B — *Incumbent Baseline & Highest Intelligence-Per-Parameter*
- **Identifiers:**
  - Hugging Face: `Qwen/Qwen3.5-9B` (GGUF: `unsloth/Qwen3.5-9B-GGUF` / `bartowski/Qwen_Qwen3.5-9B-GGUF`)
  - Ollama: `ollama pull qwen3.5:9b-q8_0` (or `qwen3.5:9b` / `q6_K` for safer 12 GB VRAM margin)
- **Why it belongs on the shortlist:**
  - **Continuity with `v1`/`v2`:** Since `v1` and `v2` used `qwen3.5:9b-q8_0`, including `Qwen3.5-9B` isolates the exact gain from GEPA optimization + `v3` prompt structure.
  - **Generational Leap Over `Qwen3-14B`:** Alibaba did **not** release an official `Qwen3.5-14B` (the lineup steps `4B -> 9B -> 27B -> 35B-A3B`). Despite being smaller, `Qwen3.5-9B` (Gated DeltaNet + sparse/gated attention) beats 2025's `Qwen3-14B` massively: **82.5% vs ~66% on MMLU-Pro**, **81.7% vs ~30% on GPQA Diamond**, and **91.5% vs ~80–87% on IFEval**.
  - **Near-Lossless Quantization on 12 GB:** On an RTX 5070 (12 GB), `q8_0` (10 GB) is tight on Windows once DWM takes ~0.8 GB; **`Q6_K` (~7.6 GB)** gives virtually identical `BF16` perplexity while leaving >3.5 GB free for `12K` context and parallel batching.
  - **Critical GEPA Setting:** Keep **`think=False`** (relying on the JSON `reasoning` field first, as proven in `agent_notes.md` §5d–5e). Enabling unbounded `<think>` on Qwen3.5-9B causes 7,000+ token monologues and schema cutoff loops.

#### 3. Mistral AI Ministral 3 14B Instruct (2512) — *Largest Pure-VRAM Dense Contender*
- **Identifiers:**
  - Hugging Face: `mistralai/Ministral-3-14B-Instruct-2512` (sibling CoT checkpoint: `mistralai/Ministral-3-14B-Reasoning-2512`)
  - Ollama: `ollama pull ministral-3:14b`
- **Why it belongs on the shortlist:**
  - **13.5B Language Backbone in 8.24 GB (`Q4_K_M`):** Using text-only GGUF (omitting the 0.4B vision projector), it fits cleanly inside 12 GB VRAM with ~3 GB KV headroom.
  - **1920s British Journalistic Register & Low Refusal Bias:** Mistral's pre-training mix and tokenizer have historically excelled at formal British/European syntax, diplomatic cables, and archival prose while exhibiting minimal false-positive safety refusals on historical conflict/colonial vocabulary.
  - **Clean Non-Thinking vs. Reasoning Split:** Because `Instruct-2512` is a dedicated fast instruction model (rather than a hybrid thinker that accidentally leaks `<think>` tags into JSON), it integrates cleanly with `dspy.JSONAdapter` and Ollama constrained schemas. *(Optional ablation: test `Ministral-3-14B-Reasoning-2512` on the 10-article validation set after GEPA).*

#### 4. IBM Granite 4.2 8B — *Extractive Faithfulness, Blackwell NVFP4 & Low-Effort Thinking*
- **Identifiers:**
  - Hugging Face: `ibm-granite/granite-4.2-8b`, `ibm-granite/granite-4.2-8b-GGUF`, `ibm-granite/granite-4.2-8b-nvfp4`
  - Ollama: `ollama pull granite4.2:8b`
- **Why it belongs on the shortlist:**
  - **Purpose-Built for Grounded Enterprise Extraction:** Released August 2026 under Apache 2.0, Granite 4.2 8B was post-trained with RLVR specifically on verifiable instruction constraints (`IFEval`/`IFBench`), structured JSON/tool schemas (`BFCL`), and strict source-text faithfulness—directly targeting the `quote_not_found` and hallucinated-inference failure modes.
  - **Three-Tier Thinking Control (`non-thinking`, `low-effort`, `full`):** Unlike models where thinking is all-or-nothing (0 tokens vs. 7,000 tokens), Granite 4.2 natively supports **low-effort thinking**, letting you test brief pre-JSON chain-of-thought during GEPA without blowing up rollout runtime.
  - **High Precision & Native Blackwell Support:** Small enough to run at **`Q8_0` (~8.8 GB)** in Ollama/llama.cpp for maximum OCR character fidelity, OR via IBM's official **`granite-4.2-8b-nvfp4`** checkpoint on `vLLM` (WSL2) using the RTX 5070's native Blackwell FP4 Tensor Cores.

#### 5. ServiceNow Apriel 1.6 15B Thinker — *Max-Parameter MIT Reasoning Contender*
- **Identifiers:**
  - Hugging Face: `ServiceNow-AI/Apriel-1.6-15b-Thinker` (GGUF: `bartowski/ServiceNow-AI_Apriel-1.6-15b-Thinker-GGUF`)
  - License: **MIT**
- **Why it belongs on the shortlist:**
  - **Pushes the Absolute 12 GB Dense Ceiling (15B Parameters):** Excluding the multimodal `mmproj` file (not needed for OCR text), the `Q4_K_M` GGUF is **8.79 GB**, fitting 100% inside 12 GB VRAM at `8K` context with `Q8_0` KV cache.
  - **Tied for Top `IFBench` (69.0%) + High Reasoning (79.0% MMLU-Pro, 73.0% GPQA-D):** `IFBench` tests complex, out-of-distribution multi-constraint instructions—much closer to an evolved GEPA prompt than basic `IFEval`.
  - **Scientific Role in Your Comparison:** Acts as your dedicated "Thinker" stress-test against the four fast models above, testing whether explicit test-time reasoning unlocks higher recall on subtle multi-sentence implicit causality (e.g., Gold Article 29 *"Rimful of interest..."* or Sample 2 `place_only.md` regional inference). *Run with `<think>` stripping before JSON parsing in DSPy.*

---

## 3. Two High-Value Specialist / Stretch Contenders (Optional)

If you want to test (A) **hardware-capped thinking budgets** or (B) **partial-RAM Mixture-of-Experts (MoE)** on the RTX 5070:

1. **NVIDIA Nemotron-Nano-9B-v2 (`nvidia/NVIDIA-Nemotron-Nano-9B-v2`) — *Explicit Token-Budget Control***
   - **License:** NVIDIA Open Model License *(permissive commercial/research open-weights, but custom non-OSI license—hence placed outside the strict OSI Core 5)*.
   - **Why notable:** Hybrid **Mamba-2 + Attention** architecture (`IFEval: 90.3%`, `GPQA: 64.0%`, `Q8_0` ~9.5 GB) with a unique **`max_thinking_budget`** control allowing you to cap `<think>` traces at e.g. exactly **256 or 512 tokens** before forcing JSON output—a clean middle ground for GEPA speed vs. deliberation.
2. **Google Gemma 4 26B-A4B IT QAT (`google/gemma-4-26B-A4B-it`, `ollama run gemma4:26b`) — *Hybrid MoE Ceiling Check***
   - **License:** Apache 2.0 | **Specs:** 25.2B total / **3.8B active** MoE (`IFEval: 98.5%`, `MMLU-Pro: 82.6%`, `GPQA: 82.3%`).
   - **RTX 5070 Reality (`~15.8 GB` Q4 QAT):** Exceeds 12 GB VRAM by ~5–6 GB, **but** because only 3.8B parameters activate per token, offloading a subset of MoE expert tensors to DDR5 system RAM via `llama.cpp --n-cpu-moe` (keeping attention + KV cache + hot layers on the RTX 5070) still achieves **~20–35 tok/s**—vastly preferable to `Qwen3.5-35B-A3B` (~21 GB, ~11 GB spillover) if you want to test whether a 26B-class MoE beats pure-VRAM 9B–14B dense models.

---

## 4. Models Investigated & Deliberately Ruled Out

To ensure no strong candidate was overlooked, the following 2025–2026 models were evaluated and excluded for specific technical reasons:

| Model / Family | Why Excluded from the RTX 5070 GEPA Shortlist |
| :--- | :--- |
| **`Qwen3-14B` (2025) & Fake `Qwen3.5-14B` Tags** | Strictly dominated by `Qwen3.5-9B` (+16 pts MMLU-Pro, +52 pts GPQA-D, +4–11 pts IFEval, smaller VRAM footprint). Note: Alibaba never released an official `Qwen3.5-14B`; third-party `14B` tags are community merges/upscales. |
| **`Qwen3.8-27B`, `Qwen3.5-27B`, `Gemma 4 31B`, `Mistral Small / Magistral 24B`, `OLMo 3.1 32B`** | At `Q4_K_M` (14.3–19.0 GB), they overflow 12 GB VRAM onto PCIe RAM (~6–10 tok/s dense). Squeezing 24B–27B into 12 GB via `IQ2`/`IQ3` / `EXL3 3.0bpw` degrades character-level verbatim OCR span copying. *(Note: Qwen4-Max launched Nov 2026 as closed API; open-weight Qwen4-27B is >12 GB and not yet released.)* |
| **`OpenAI gpt-oss-20b` (Apache 2.0)** | ~12.5–14 GB MXFP4 weights overflow 12 GB VRAM once OS + `8K–12K` KV cache are added; rigid Harmony chat template interacts poorly with custom DSPy/GEPA adapters, and community benchmarks show weaker verbatim extractive fidelity than Gemma 4 / Qwen3.5. |
| **`Microsoft Phi-4` / `Phi-4-reasoning-plus` (14B, MIT)** | Honorable mention (`MMLU-Pro: 76.0%`, `GPQA: 68.9%`), but lower `IFEval` (`~85.0%` vs `97.2%` on Gemma 4 12B) limits GEPA multi-rule responsiveness, and synthetic textbook pre-training is slightly more prone to silently "fixing" OCR typos in quotes. |
| **`Nous Hermes-4-14B` & `DeepSeek-R1-Distill-14B / 0528-8B`** | Built on older 2025 `Qwen3`/`Qwen2.5` backbones outperformed by native `Qwen3.5-9B`; `Hermes-4-14B` scores ~74.8% loose `IFEval`, and `R1-Distill` models suffer frequent JSON schema / loop failures without heavy wrapper retries. |
| **`AllenAI OLMo 3 7B Instruct / Think` (Apache 2.0)** | Best choice *only* if a reviewer requires fully open **pre-training data** (Dolma), as raw reasoning/IFEval trails `Qwen3.5-9B`, `Gemma 4 12B`, and `Granite 4.2 8B` by 15–20+ points. |
| **`NuMind NuExtract 2.0 8B` (MIT)** | Fine-tuned on `Qwen2.5-VL-7B` for fixed JSON-template extraction without reasoning traces; rigid template training makes it poorly suited to `v3`'s `reasoning`-first schema and GEPA's long natural-language rule evolution. |
| **`Meta Llama 3.1 8B` & `Llama 4 Scout`** | `Llama 3.1 8B` is two generations behind on reasoning and JSON compliance; `Llama 4 Scout` (109B-A17B MoE) requires ~60+ GB at 4-bit (no compact ≤16B Llama 4 exists), plus non-OSI Llama license. |
| **`Gemma 4 E4B` / `Qwen3.5-4B` / `Nemotron 3.5 Bolt E4B`** | Impressive ultra-light models (~4.5–5 GB VRAM), but unnecessary compromise on a 12 GB desktop RTX 5070 where `Gemma 4 12B QAT` and `Qwen3.5-9B` already fit 100% in VRAM. *(Use these only on an 8 GB Laptop RTX 5070; see §5.4).* |

---

## 5. Practical GEPA + RTX 5070 Optimization Recommendations for `v3`

### 5.1 Reflection LM vs. Student (Task) LM in `dspy.GEPA`
GEPA decouples the **Task LM** (the local RTX 5070 model being evaluated and compared) from the **Reflection LM** (which reads failure traces on minibatches and proposes mutated instructions; called only a few dozen times per run):
- **For a fair cross-model comparison:** Hold the **Reflection LM constant** across all 5 shortlisted Task LMs (either a strong frontier API model or a single strong local model swapped in between evaluation batches, or `Qwen3.5-9B` / `Gemma 4 12B` with thinking *enabled* at `temperature=0.7` for reflection calls only, while keeping the Task LM at `temperature=0.0`).
- **Write Diagnostic Textual Feedback in the Metric:** `dspy.GEPA` learns from `dspy.Prediction(score=..., feedback="...")`. Have your `v3` evaluation metric emit exact error reasons:
  - *"Quote not found verbatim in article text (did you alter OCR spelling/punctuation?)"*
  - *"Cause/Effect span is not a verbatim substring of Quote"*
  - *"Uninformative causal linker ('is causing' / 'due to') included in Effect span"*
  - *"Bare pronoun ('it' / 'this') extracted instead of resolving antecedent span"*
  - *"Missed gold claim around sentence X / False positive on non-causal sequence"*

### 5.2 Adapter & Schema Reliability
- Keep `v3/seed_prompt.txt`'s field order (`reasoning` -> `quote` -> `cause` -> `effect` [-> `hk_canton`]). Putting `reasoning` first inside the JSON object gives non-thinking models (`Gemma 4 12B`, `Qwen3.5-9B` w/ `think=False`, `Ministral 3 14B Instruct`, `Granite 4.2 8B`) local chain-of-thought without 7,000-token `<think>` stalls.
- Use **`dspy.JSONAdapter()`** (or native `llama-server` / Ollama JSON schema enforcement) rather than delimiter-based `ChatAdapter`, and strip `<think>...</think>` blocks in a lightweight wrapper when benchmarking `Apriel-1.6-15B-Thinker` or `Granite 4.2` low-effort thinking.

### 5.3 Maximizing Throughput on RTX 5070 (Blackwell)
- **Ollama Settings:** Set environment variables before `ollama serve`:
  ```powershell
  $env:OLLAMA_FLASH_ATTENTION="1"
  $env:OLLAMA_KV_CACHE_TYPE="q8_0"
  $env:OLLAMA_NUM_PARALLEL="2"
  ```
  `q8_0` KV cache halves context memory with negligible quality loss, comfortably allowing `num_ctx=12288` with `NUM_PARALLEL=2` even on 12B–14B `Q4_K_M` models so `dspy.GEPA(..., num_threads=2)` runs ~1.7x faster.
- **Even Faster Option (`llama-server` or WSL2 `vLLM`):** Running `llama-server` (`-fa on -ctk q8_0 -ctv q8_0 -np 4 -c 32768`) or `vLLM` (with `NVFP4` / `w4a16` compressed-tensors on Blackwell) unlocks continuous batching across GEPA validation minibatches, cutting per-model GEPA optimization wall-clock time to **~20–35 minutes**.

### 5.4 Hardware Variant Check (Desktop 12 GB vs. Laptop 8 GB vs. 5070 Ti 16 GB)
- **Desktop RTX 5070 (12 GB GDDR7 — Primary Target Above):** Run the Core 5 exactly as listed (`Gemma 4 12B QAT`, `Qwen3.5 9B Q6_K`, `Ministral 3 14B Q4_K_M`, `Granite 4.2 8B Q8_0`, `Apriel 1.6 15B Q4_K_M`).
- **If Laptop RTX 5070 (8 GB GDDR7):** 12B–15B `Q4_K_M` models (~8.2–8.8 GB) will spill into system RAM. Shift down one size tier within the same families: **`Qwen3.5-9B` (`Q4_K_M`, ~5.8 GB)**, **`Gemma 4 E4B IT QAT` (`~4.8 GB`)**, **`Granite 4.2 8B` (`Q4_K_M`, ~5.3 GB)**, and **`Ministral 3 8B Instruct (2512)` (`Q4_K_M`, ~5.1 GB)**.
- **If RTX 5070 Ti (16 GB GDDR7):** Upgrade `Qwen3.5-9B` and `Granite 4.2 8B` to `Q8_0`, and upgrade `Ministral 3 14B` and `Apriel 1.6 15B` from `Q4_K_M` to **`Q6_K` (~11.5–12.0 GB)** for even cleaner verbatim OCR span reproduction.
