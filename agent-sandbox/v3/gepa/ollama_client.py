"""Ollama calls for v3 GEPA (see v3/GEPA_PLAN.md §1, §5): schema-enforced student extraction with a disk cache, and the
self-teacher (the same model, thinking on where supported, unseeded).

Student cache key = (model digest, sha256 of system prompt + call settings, article_id): re-evaluating a prompt, resuming
a run, or re-running evaluate.py costs nothing. The digest is read from the server, so a re-pulled model misses the cache.
"""
import hashlib
import http.client
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "http://localhost:11434"
HERE = Path(__file__).resolve().parent
V3 = HERE.parent
CACHE = HERE / "cache"
SEED_PROMPT = (V3 / "seed_prompt.txt").read_text(encoding="utf-8")
TEACHER_PROMPT = (V3 / "teacher_prompt.txt").read_text(encoding="utf-8")

# alias -> Ollama tag (tags verified on ollama.com 2026-12-03)
MODELS = {
    "qwen": "qwen3.5:9b-q8_0",
    "gemma": "gemma4:12b-it-qat",  # QAT Q4_0; plain `gemma4:12b` is a different (non-QAT) build
    "ministral": "ministral-3:14b-instruct-2512-q4_K_M",  # no Q6_K published; Q8_0 (15 GB) leaves no room for KV
}

# One num_ctx for student and teacher calls: a different num_ctx makes Ollama reload the model on every switch.
NUM_CTX = 32768
STUDENT_OPTS = {"temperature": 0.0, "seed": 1, "num_ctx": NUM_CTX, "num_predict": 4000}
TEACHER_OPTS = {"temperature": 0.7, "num_ctx": NUM_CTX, "num_predict": 16000}  # no seed: a seeded teacher repeats itself

FIELDS = ("reasoning", "quote", "cause", "effect")
ITEM = {"type": "object", "properties": {k: {"type": "string"} for k in FIELDS}, "required": list(FIELDS)}
SCHEMA = {"type": "object", "properties": {"claims": {"type": "array", "items": ITEM}}, "required": ["claims"]}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def resolve(model):
    return MODELS.get(model, model)


# Transient failures (server down or restarting, dropped connection, timeout, HTTP 5xx) are retried with backoff,
# ~20 min in all, so the supervisor has time to restart Ollama. HTTP 4xx (a bad request) is raised at once.
RETRY_DELAYS = (5, 15, 30, 60, 120, 240, 300, 300, 300)
STUDENT_TIMEOUT, TEACHER_TIMEOUT = 600, 1800  # seconds; normal calls take 2-15 s (student) and 10-60 s (teacher)


def _with_retry(fn, what):
    for attempt, delay in enumerate(RETRY_DELAYS + (None,)):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
            err = e
        except (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout, http.client.HTTPException) as e:
            err = e
        if delay is None:
            raise err
        print(f"  [retry {attempt + 1}/{len(RETRY_DELAYS)}] {what}: {type(err).__name__}: {err}; waiting {delay}s",
              flush=True)
        time.sleep(delay)


def _post(path, body, timeout=STUDENT_TIMEOUT):
    def call():
        req = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    return _with_retry(call, f"POST {path}")


def _get(path):
    def call():
        with urllib.request.urlopen(URL + path, timeout=60) as r:
            return json.loads(r.read())
    return _with_retry(call, f"GET {path}")


_info = {}


def model_info(model):
    """Tag, full digest and capabilities, from the running server."""
    tag = resolve(model)
    if tag not in _info:
        tags = {m["name"]: m["digest"] for m in _get("/api/tags")["models"]}
        if tag not in tags:
            raise SystemExit(f"model {tag} is not pulled (ollama pull {tag})")
        caps = _post("/api/show", {"model": tag}).get("capabilities") or []
        _info[tag] = {"tag": tag, "digest": tags[tag], "capabilities": caps}
    return _info[tag]


def chat(model, messages, *, options, fmt=None, think=False, timeout=STUDENT_TIMEOUT):
    body = {"model": resolve(model), "messages": messages, "stream": False, "think": think, "options": options}
    if fmt:
        body["format"] = fmt
    t = time.time()
    r = _post("/api/chat", body, timeout)
    r["_secs"] = round(time.time() - t, 2)
    return r


def user_msg(a):
    return f"Headline: {a['headline']}\n\nText:\n{a['text']}"


def prompt_hash(system_prompt):
    key = json.dumps({"prompt": system_prompt, "opts": STUDENT_OPTS, "schema": SCHEMA}, sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def extract(model, system_prompt, a):
    """Student call for one gold article; returns a dict with content, parsed claims and timing. Cached on disk."""
    info = model_info(model)
    path = CACHE / info["tag"].replace(":", "_") / info["digest"][:12] / prompt_hash(system_prompt) / f"{a['article_id']}.json"
    if path.exists():
        rec = json.loads(path.read_text(encoding="utf-8"))
        rec["cached"] = True
        return rec
    msgs = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_msg(a)}]
    r = chat(model, msgs, options=STUDENT_OPTS, fmt=SCHEMA, think=False)
    content = r["message"]["content"]
    try:
        claims, parsed = json.loads(content)["claims"], True
        if not isinstance(claims, list):
            claims, parsed = [], False
        claims = [c for c in claims if isinstance(c, dict)]
    except Exception:
        claims, parsed = [], False
    rec = {"model": info["tag"], "digest": info["digest"], "article_id": a["article_id"], "content": content,
           "claims": claims, "parsed": parsed, "done_reason": r.get("done_reason"), "secs": r["_secs"],
           "prompt_tokens": r.get("prompt_eval_count"), "eval_tokens": r.get("eval_count")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    rec["cached"] = False
    return rec


def make_teacher(model, log_path=None):
    """Reflection LM for gepa: the student model itself, thinking on if the model supports it. Logs every call."""
    think = "thinking" in model_info(model)["capabilities"]

    def teacher(prompt):
        msgs = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
        r = chat(model, msgs, options=TEACHER_OPTS, think=think, timeout=TEACHER_TIMEOUT)
        reply = r["message"]["content"]
        if log_path:
            rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "secs": r["_secs"], "think": think,
                   "prompt_tokens": r.get("prompt_eval_count"), "eval_tokens": r.get("eval_count"),
                   "done_reason": r.get("done_reason"), "prompt": msgs[-1]["content"],
                   "thinking": r["message"].get("thinking") or "", "reply": reply}
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"  teacher: {r['_secs']}s, {r.get('prompt_eval_count')} prompt tok, {r.get('eval_count')} out tok, "
              f"{r.get('done_reason')}", flush=True)
        return reply

    teacher.think = think
    return teacher
