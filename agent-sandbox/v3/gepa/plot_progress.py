"""Line chart of GEPA progress per model, from out/<run>/progress.jsonl (written by run_gepa.py's ProgressLog).

    python plot_progress.py                     # all runs with a progress log -> out/progress.html
    python plot_progress.py --runs qwen,gemma   # chosen runs only
    python plot_progress.py --watch 60          # rewrite every 60 s while runs are going (the page reloads itself)

x = student metric calls used (the shared GEPA budget), y = best val score so far (step line);
dots = each candidate's own val score. Open the HTML in a browser; it has a hover readout and a table view.
"""
import argparse
import json
import time
from pathlib import Path

from ollama_client import MODELS

OUT = Path(__file__).resolve().parent / "out"
ORDER = ["qwen", "gemma", "ministral"]  # fixed colour slots: colour follows the model, not its rank
TAG_TO_ALIAS = {tag: alias for alias, tag in MODELS.items()}


def load_runs(names):
    runs = []
    dirs = [OUT / n for n in names] if names else sorted(
        (d for d in OUT.iterdir() if (d / "progress.jsonl").exists()),
        key=lambda d: (ORDER.index(d.name) if d.name in ORDER else len(ORDER), d.name))
    for d in dirs:
        p = d / "progress.jsonl"
        if not p.exists():
            print(f"skip {d.name}: no progress.jsonl")
            continue
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8")) if (d / "manifest.json").exists() else {}
        seen, vals = set(), []
        for r in rows:  # a resumed run re-announces the seed; keep each candidate's first val score
            if r["kind"] == "val" and r["candidate"] not in seen:
                seen.add(r["candidate"])
                vals.append({k: r[k] for k in ("time", "calls", "iteration", "candidate", "score", "words", "parents")})
        props = [r for r in rows if r["kind"] == "proposal"]
        runs.append({
            "name": d.name, "tag": man.get("model", ""), "budget": man.get("budget"),
            "teacher_think": man.get("teacher_think"), "finished": man.get("finished"),
            "n_val": len(man.get("val", [])), "vals": vals, "proposals": len(props), "accepted": sum(p["accepted"] for p in props),
            "last_calls": max(r["calls"] for r in rows), "first_time": rows[0]["time"], "last_time": rows[-1]["time"],
        })
    return runs


def render(runs, refresh):
    data = json.dumps(runs).replace("</", "<\\/")
    slots, used = {}, set()
    for r in runs:  # the model's fixed slot; a second run of the same model takes the next free slot
        alias = TAG_TO_ALIAS.get(r["tag"], r["name"])
        s = ORDER.index(alias) + 1 if alias in ORDER and ORDER.index(alias) + 1 not in used else None
        s = s or next(i for i in range(len(ORDER) + 1, 9) if i not in used)
        slots[r["name"]] = s
        used.add(s)
    return (TEMPLATE.replace("__DATA__", data).replace("__SLOTS__", json.dumps(slots))
            .replace("__REFRESH__", f'<meta http-equiv="refresh" content="{refresh}">' if refresh else "")
            .replace("__WRITTEN__", time.strftime("%Y-%m-%d %H:%M:%S")))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">__REFRESH__
<title>GEPA progress</title>
<style>
.viz-root { color-scheme: light;
  --surface-1:#ffffff; --grid:#e6e6e6; --axis:#bdbdbd; --text-primary:#191919; --text-secondary:#666666;
  --s1:#257de0; --s2:#f47230; --s3:#00b894; --s4:#f2a600; --s5:#ee7fac; --s6:#008a17; --s7:#6a4ce2; --s8:#ec4647; }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) .viz-root { color-scheme: dark;
  --surface-1:#191919; --grid:#2e2e2e; --axis:#4a4a4a; --text-primary:#efefef; --text-secondary:#9c9c9c;
  --s1:#338ced; --s2:#e76624; --s3:#00a888; --s4:#d28e05; --s5:#e24d8b; --s6:#0aac23; --s7:#9887ef; --s8:#eb6263; } }
:root[data-theme="dark"] .viz-root { color-scheme: dark;
  --surface-1:#191919; --grid:#2e2e2e; --axis:#4a4a4a; --text-primary:#efefef; --text-secondary:#9c9c9c;
  --s1:#338ced; --s2:#e76624; --s3:#00a888; --s4:#d28e05; --s5:#e24d8b; --s6:#0aac23; --s7:#9887ef; --s8:#eb6263; }
body { margin:0; }
.viz-root { background:var(--surface-1); color:var(--text-primary); font:14px/1.4 system-ui,-apple-system,"Segoe UI",sans-serif;
  padding:24px 28px; min-height:100vh; box-sizing:border-box; }
h1 { font-size:18px; font-weight:600; margin:0 0 4px; }
.sub { color:var(--text-secondary); margin:0 0 16px; max-width:820px; }
.legend { display:flex; gap:18px; flex-wrap:wrap; margin-bottom:8px; }
.legend span { display:inline-flex; align-items:center; gap:6px; }
.legend i { width:14px; height:2px; border-radius:1px; display:inline-block; }
.wrap { position:relative; max-width:980px; }
svg { display:block; width:100%; height:auto; overflow:visible; }
.tick { fill:var(--text-secondary); font-size:12px; }
.lbl { fill:var(--text-primary); font-size:12px; }
.tip { position:absolute; pointer-events:none; background:var(--surface-1); border:1px solid var(--axis); border-radius:6px;
  padding:8px 10px; font-size:12px; box-shadow:0 2px 8px rgba(0,0,0,.12); display:none; white-space:nowrap; }
.tip .row { display:flex; gap:8px; align-items:center; }
.tip i { width:8px; height:8px; border-radius:50%; display:inline-block; }
.tip .h { color:var(--text-secondary); margin-bottom:4px; }
table { border-collapse:collapse; margin-top:20px; font-size:13px; }
th, td { padding:5px 12px 5px 0; text-align:right; border-bottom:1px solid var(--grid); }
th { color:var(--text-secondary); font-weight:500; }
th.l, td.l { text-align:left; }
.note { color:var(--text-secondary); font-size:12px; margin-top:10px; max-width:820px; }
.empty { color:var(--text-secondary); padding:40px 0; }
</style></head>
<body><div class="viz-root">
<h1>GEPA: best validation score by model</h1>
<p class="sub">Step line = best mean article score on the val split so far (the prompt GEPA would return now); dots = each
candidate prompt's own val score. x = student calls used, the budget all runs share. Each model is its own teacher.</p>
<div class="legend" id="legend"></div>
<div class="wrap"><svg id="chart" role="img" aria-label="Line chart of best validation score against student calls, one line per model"></svg>
<div class="tip" id="tip"></div></div>
<table id="table"><thead><tr><th class="l">model</th><th class="l">Ollama tag</th><th>seed val</th><th>best val</th><th>change</th>
<th>best cand.</th><th>accepted / proposals</th><th>calls / budget</th><th>best prompt words</th><th>status</th></tr></thead><tbody></tbody></table>
<p class="note" id="note"></p>
</div>
<script>
const RUNS = __DATA__, SLOTS = __SLOTS__;
const col = n => `var(--s${SLOTS[n]})`;
const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };

const legend = document.getElementById("legend");
for (const r of RUNS) { const s = document.createElement("span"); const i = document.createElement("i");
  i.style.background = col(r.name); s.appendChild(i); s.appendChild(document.createTextNode(r.name)); legend.appendChild(s); }

// best-so-far step series, extended flat to the run's latest call count
for (const r of RUNS) { let best = -1; r.steps = [];
  for (const v of r.vals) { if (v.score > best) { best = v.score; r.steps.push({calls: v.calls, score: best, cand: v.candidate}); } }
  r.best = r.steps.length ? r.steps[r.steps.length - 1] : null; r.endCalls = Math.max(r.last_calls, r.vals.length ? r.vals[r.vals.length-1].calls : 0); }
const bestAt = (r, x) => { let b = null; for (const s of r.steps) if (s.calls <= x) b = s; return x > r.endCalls ? undefined : b; };

const svg = document.getElementById("chart");
if (!RUNS.length) { svg.remove(); const p = document.createElement("p"); p.className = "empty";
  p.textContent = "No runs with a progress log yet."; document.querySelector(".wrap").appendChild(p); }
else draw();

function draw() {
  const W = 980, H = 440, m = {l: 48, r: 150, t: 12, b: 40}, iw = W - m.l - m.r, ih = H - m.t - m.b;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const xmax = Math.max(...RUNS.map(r => Math.max(r.budget || 0, r.endCalls))) || 1;
  const allScores = RUNS.flatMap(r => r.vals.map(v => v.score));
  const ymin = Math.max(0, Math.floor((Math.min(...allScores) - 0.05) * 10) / 10), ymax = Math.min(1, Math.ceil((Math.max(...allScores) + 0.05) * 10) / 10);
  const X = c => m.l + c / xmax * iw, Y = s => m.t + (1 - (s - ymin) / (ymax - ymin || 1)) * ih;
  const g = el("g", {}, svg);
  const ystep = (ymax - ymin) > 0.5 ? 0.1 : 0.05;
  for (let y = ymin; y <= ymax + 1e-9; y += ystep) { el("line", {x1: m.l, x2: m.l + iw, y1: Y(y), y2: Y(y), stroke: "var(--grid)", "stroke-width": 1}, g);
    el("text", {x: m.l - 8, y: Y(y) + 4, "text-anchor": "end", class: "tick"}, g).textContent = y.toFixed(2); }
  const xstep = [1, 2, 5, 10, 25, 50, 100, 200, 500, 1000].find(s => xmax / s <= 10) || 1000;
  for (let x = 0; x <= xmax; x += xstep) el("text", {x: X(x), y: m.t + ih + 18, "text-anchor": "middle", class: "tick"}, g).textContent = x;
  el("line", {x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih, stroke: "var(--axis)", "stroke-width": 1}, g);
  el("text", {x: m.l + iw / 2, y: H - 4, "text-anchor": "middle", class: "tick"}, g).textContent = "student calls used";

  const labels = [];
  for (const r of RUNS) { if (!r.steps.length) continue;
    let d = "", prev = null;
    for (const s of r.steps) { d += prev === null ? `M${X(s.calls)},${Y(s.score)}` : `H${X(s.calls)}V${Y(s.score)}`; prev = s; }
    d += `H${X(r.endCalls)}`;
    el("path", {d, fill: "none", stroke: col(r.name), "stroke-width": 2, "stroke-linejoin": "round"}, g);
    for (const v of r.vals) el("circle", {cx: X(v.calls), cy: Y(v.score), r: 4, fill: col(r.name), stroke: "var(--surface-1)", "stroke-width": 2}, g);
    labels.push({r, y: Y(r.best.score)}); }
  labels.sort((a, b) => a.y - b.y);  // nudge end labels apart (min 16px)
  for (let i = 1; i < labels.length; i++) labels[i].y = Math.max(labels[i].y, labels[i - 1].y + 16);
  for (const L of labels) el("text", {x: m.l + iw + 10, y: L.y + 4, class: "lbl"}, g).textContent = `${L.r.name} ${L.r.best.score.toFixed(3)}`;

  // crosshair + one tooltip listing every model at that x
  const xs = [...new Set(RUNS.flatMap(r => r.vals.map(v => v.calls).concat([r.endCalls])))].sort((a, b) => a - b);
  const hair = el("line", {y1: m.t, y2: m.t + ih, stroke: "var(--axis)", "stroke-width": 1, visibility: "hidden"}, g);
  const hit = el("rect", {x: m.l, y: m.t, width: iw, height: ih, fill: "transparent", tabindex: 0}, svg);
  const tip = document.getElementById("tip"), wrap = document.querySelector(".wrap");
  const show = cx => { const x = xs.reduce((a, b) => Math.abs(b - cx) < Math.abs(a - cx) ? b : a);
    hair.setAttribute("x1", X(x)); hair.setAttribute("x2", X(x)); hair.setAttribute("visibility", "visible");
    tip.replaceChildren(); const h = document.createElement("div"); h.className = "h"; h.textContent = `${x} student calls`; tip.appendChild(h);
    for (const r of RUNS) { const b = bestAt(r, x), row = document.createElement("div"); row.className = "row";
      const i = document.createElement("i"); i.style.background = col(r.name); row.appendChild(i);
      row.appendChild(document.createTextNode(b === undefined ? `${r.name}: not reached yet` : b === null ? `${r.name}: —`
        : `${r.name}: ${b.score.toFixed(3)} (candidate ${b.cand})`)); tip.appendChild(row); }
    const box = svg.getBoundingClientRect(), px = X(x) / 980 * box.width;
    tip.style.display = "block"; tip.style.top = "12px";
    tip.style.left = (px + tip.offsetWidth + 16 > box.width ? px - tip.offsetWidth - 12 : px + 12) + "px"; };
  hit.addEventListener("pointermove", e => { const b = svg.getBoundingClientRect(); show(((e.clientX - b.left) / b.width * 980 - m.l) / iw * xmax); });
  hit.addEventListener("pointerleave", () => { tip.style.display = "none"; hair.setAttribute("visibility", "hidden"); });
  let kx = xs[xs.length - 1]; hit.addEventListener("focus", () => show(kx));
  hit.addEventListener("keydown", e => { const i = xs.indexOf(kx); if (e.key === "ArrowRight" && i < xs.length - 1) kx = xs[i + 1];
    if (e.key === "ArrowLeft" && i > 0) kx = xs[i - 1]; show(kx); });
  hit.addEventListener("blur", () => { tip.style.display = "none"; hair.setAttribute("visibility", "hidden"); });
}

const nv = [...new Set(RUNS.map(r => r.n_val))].join(" / ");
document.getElementById("note").textContent = `Val score = mean over ${nv || "?"} val articles, so each article moves it by `
  + `${nv && !nv.includes("/") ? (1 / +nv).toFixed(2) : "a lot"}; small gaps between lines are noise. Lines at the same score overlap `
  + `(the hover readout and the table list every model). Test is never shown to GEPA; use evaluate.py for test scores. `
  + `Written __WRITTEN__.`;
const tb = document.querySelector("#table tbody");
for (const r of RUNS) { const tr = document.createElement("tr"), seed = r.vals[0], best = r.best;
  const bestVal = best ? r.vals.find(v => v.candidate === best.cand) : null;
  const cells = [r.name, r.tag, seed ? seed.score.toFixed(3) : "—", best ? best.score.toFixed(3) : "—",
    seed && best ? (best.score - seed.score >= 0 ? "+" : "") + (best.score - seed.score).toFixed(3) : "—",
    best ? best.cand : "—", `${r.accepted} / ${r.proposals}`, `${r.endCalls} / ${r.budget ?? "?"}`,
    bestVal ? bestVal.words : "—", r.finished && r.finished >= r.last_time.slice(0, 19) ? "finished" : `last event ${r.last_time.slice(11)}`];
  cells.forEach((c, i) => { const td = document.createElement("td"); td.textContent = c; if (i < 2) td.className = "l"; tr.appendChild(td); });
  tb.appendChild(tr); }
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", help="comma-separated run folders under out/ (default: all with a progress log)")
    ap.add_argument("--out", default=str(OUT / "progress.html"))
    ap.add_argument("--watch", type=int, help="rewrite every N seconds until interrupted")
    args = ap.parse_args()
    names = args.runs.split(",") if args.runs else None
    while True:
        runs = load_runs(names)
        Path(args.out).write_text(render(runs, args.watch), encoding="utf-8")
        print(f"{time.strftime('%H:%M:%S')} wrote {args.out}: " +
              ", ".join(f"{r['name']} {len(r['vals'])} val evals, {r['last_calls']} calls" for r in runs))
        if not args.watch:
            break
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
