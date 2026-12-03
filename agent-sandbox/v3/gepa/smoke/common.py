"""Shared settings for the one-article smoke test: standalone gepa vs dspy.GEPA (2026-12-03)."""
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from gold import load_gold  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
SEED_PROMPT = (HERE.parents[1] / "seed_prompt.txt").read_text(encoding="utf-8")
STUDENT = "qwen3.5:9b-q8_0"
TEACHER = "qwen3.5:9b-q8_0"  # smoke only: no API key on this machine; thinking on for reflection
SHEET = "07_"
BUDGET = 8
NATIVE = "http://localhost:11434/api/chat"
FIELDS = ("reasoning", "quote", "cause", "effect")
ITEM = {"type": "object", "properties": {k: {"type": "string"} for k in FIELDS}, "required": list(FIELDS)}
SCHEMA = {"type": "object", "properties": {"claims": {"type": "array", "items": ITEM}}, "required": ["claims"]}


def article():
    return next(a for a in load_gold() if a["sheet"].startswith(SHEET))


def user_msg(a):
    return f"Headline: {a['headline']}\n\nText:\n{a['text']}"


def ollama(messages, think=False, fmt=None, temperature=0.0, num_predict=4000):
    body = {"model": STUDENT if not think else TEACHER, "messages": messages, "stream": False, "think": think,
            "options": {"temperature": temperature, "num_ctx": 12288, "num_predict": num_predict}}
    if not think:  # fixed seed for the student only; a seeded teacher repeats the same proposal every time
        body["options"]["seed"] = 1
    if fmt:
        body["format"] = fmt
    req = urllib.request.Request(NATIVE, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(r.read())


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


class Timer:
    def __enter__(self):
        self.t = time.time()
        return self

    def __exit__(self, *a):
        self.s = round(time.time() - self.t, 1)
