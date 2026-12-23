"""Slide figure of the v3 GEPA gold-standard run (2026-12-03): one panel of val score over training, one of candidate lineage.

Reads v3/gepa/out/<model>/progress.jsonl and manifest.json; writes slides/v3_gepa_run.png.
Style follows the v2 viewer and graph_style_guide/: white ground, thin dark axes, outlined markers, small italic labels,
dashed lines for the tentative (rejected / lineage) and solid for the kept. Colour only marks the model.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OUT = Path(__file__).resolve().parents[1] / "v3" / "gepa" / "out"
DEST = Path(__file__).resolve().parent / "v3_gepa_run.png"

# Run order (Qwen, Gemma, Ministral); colours are slots 1-3 of the dataviz reference palette, validated all-pairs.
MODELS = [("qwen", "Qwen 3.5 9B", "#257de0"), ("gemma", "Gemma 4 12B", "#f47230"), ("ministral", "Ministral 3 14B", "#00b894")]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({"font.family": "Arial", "font.size": 13, "axes.edgecolor": INK, "axes.linewidth": 0.9,
                     "xtick.color": INK, "ytick.color": INK, "text.color": INK})


def load(m):
    rows = [json.loads(l) for l in open(OUT / m / "progress.jsonl", encoding="utf-8")]
    return [r for r in rows if r["kind"] == "val"], [r for r in rows if r["kind"] == "proposal"], \
        json.load(open(OUT / m / "manifest.json", encoding="utf-8"))


def tree_layout(val):
    """Horizontal tree: x = generation, y = leaf order (DFS), parents centred on their children."""
    kids = {r["candidate"]: [] for r in val}
    for r in val:
        for p in r["parents"]:
            kids[p].append(r["candidate"])
    pos, nxt = {}, [0]

    def walk(n, d):
        if not kids[n]:
            pos[n] = (d, nxt[0]); nxt[0] += 1
        else:
            for k in kids[n]:
                walk(k, d + 1)
            pos[n] = (d, sum(pos[k][1] for k in kids[n]) / len(kids[n]))
    walk(0, 0)
    return pos, kids, nxt[0]


fig = plt.figure(figsize=(16, 9), dpi=240)
gs = fig.add_gridspec(3, 2, width_ratios=[1.55, 1], wspace=0.12, hspace=0.42, left=0.055, right=0.985, top=0.80, bottom=0.11)
fig.text(0.055, 0.945, "GEPA prompt optimisation, v3 gold standard", fontsize=24, weight="bold")
fig.text(0.055, 0.905, "Each model rewrites its own extraction prompt from the seed (budget 500 student calls, 3 Dec 2026). "
         "Score = soft F1 against hand-labelled claims on 10 validation articles.", fontsize=13, color=INK2)

# ---- A: val score over the run --------------------------------------------------------------------------------
ax = fig.add_subplot(gs[:, 0])
fig.text(0.055, 0.855, "A", fontsize=22, weight="bold")
fig.text(0.078, 0.855, "Validation score during training", fontsize=15)
summary = []
for m, name, col in MODELS:
    val, props, man = load(m)
    at = {r["candidate"]: (r["calls"], r["score"]) for r in val}
    ax.scatter([r["calls"] for r in val[1:]], [r["score"] for r in val[1:]], s=34, color=col, alpha=0.75, edgecolor="white",
               linewidth=1.2, zorder=3)
    ax.scatter([val[0]["calls"]], [val[0]["score"]], s=70, marker="s", facecolor="white", edgecolor=col, linewidth=1.8, zorder=4)
    xs, ys, best = [], [], -1
    for r in val:  # best-so-far step line
        if r["score"] > best:
            if xs:
                xs.append(r["calls"]); ys.append(best)
            best = r["score"]; xs.append(r["calls"]); ys.append(best)
    xs.append(man["total_metric_calls"]); ys.append(best)
    ax.plot(xs, ys, color=col, lw=2.6, solid_capstyle="round", zorder=2)
    nudge = {"ministral": 0.0, "gemma": -0.035}.get(m, 0)
    ax.text(man["total_metric_calls"] + 12, best + nudge, f"{name}\n{man['seed_val_score']:.2f} → {best:.2f}",
            fontsize=12.5, style="italic", va="center", ha="left", linespacing=1.15)
    summary.append((m, name, col, val, man, sum(p["accepted"] for p in props), len(props)))
ax.set_xlim(0, 600); ax.set_ylim(0.15, 0.65)
ax.set_xticks(range(0, 501, 100)); ax.set_yticks([0.2, 0.3, 0.4, 0.5, 0.6])
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.set_xlabel("student calls used", color=INK2); ax.set_ylabel("validation score (soft F1)", color=INK2)
ax.legend(handles=[
    Line2D([], [], color=INK, lw=2.6, label="best so far"),
    Line2D([], [], ls="", marker="o", ms=7.5, color=INK2, mec="white", label="candidate prompt"),
    Line2D([], [], ls="", marker="s", ms=8, mfc="white", mec=INK, mew=1.6, label="seed prompt"),
], loc="lower right", frameon=False, fontsize=11.5, bbox_to_anchor=(1.0, 0.0))

# ---- B: candidate lineage trees, one per model ----------------------------------------------------------------
for i, (m, name, col, val, man, acc, nprop) in enumerate(summary):
    bx = fig.add_subplot(gs[i, 1])
    if i == 0:
        fig.text(0.645, 0.855, "B", fontsize=22, weight="bold"); fig.text(0.668, 0.855, "Candidate lineage", fontsize=15)
    pos, kids, nleaf = tree_layout(val)
    score = {r["candidate"]: r["score"] for r in val}
    seed, best_i = score[0], man["best_idx"]
    for p, ks in kids.items():
        for k in ks:
            (x0, y0), (x1, y1) = pos[p], pos[k]
            bx.plot([x0, x0 + 0.5, x0 + 0.5, x1], [y0, y0, y1, y1], color=col, lw=1.3, zorder=1)  # elbow edge
    for n, (x, y) in pos.items():
        up = score[n] > seed
        if n == 0:
            bx.scatter(x, y, s=70, marker="s", facecolor="white", edgecolor=INK, linewidth=1.6, zorder=3)
        else:  # filled = beats the seed on val, open = does not
            bx.scatter(x, y, s=38, facecolor=col if up else "white",
                       edgecolor=col if up else INK2, linewidth=1.3, zorder=3)
        if n == best_i:
            bx.scatter(x, y, s=260, marker="*", facecolor=INK, edgecolor="white", linewidth=0.8, zorder=4)
            bx.annotate(f"best  {score[n]:.2f}", (x, y), xytext=(10, 0), textcoords="offset points", va="center",
                        fontsize=11, style="italic", zorder=5,
                        bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.9))
    depth = max(x for x, _ in pos.values())
    bx.set_xlim(-0.4, 6.4); bx.set_ylim(nleaf - 0.3, -0.7)
    bx.set_xticks(range(0, int(depth) + 1)); bx.tick_params(axis="x", labelsize=10, colors=INK2, length=3)
    bx.set_yticks([]); bx.spines[["top", "right", "left"]].set_visible(False); bx.spines["bottom"].set_color(INK2)
    bx.text(0.0, 1.02, f"{name}", transform=bx.transAxes, ha="left", va="bottom", fontsize=13, weight="bold")
    bx.text(1.0, 1.02, f"{len(val)} candidates · {acc} of {nprop} proposals kept", transform=bx.transAxes, ha="right",
            va="bottom", fontsize=10.5, color=INK2)
    if i == 2:
        bx.set_xlabel("generation (rewrites from the seed)", color=INK2, fontsize=11.5)
        bx.legend(handles=[
            Line2D([], [], ls="", marker="s", ms=8, mfc="white", mec=INK, mew=1.5, label="seed"),
            Line2D([], [], ls="", marker="o", ms=8, mfc=INK2, mec=INK2, label="beats seed"),
            Line2D([], [], ls="", marker="o", ms=8, mfc="white", mec=INK2, label="does not"),
            Line2D([], [], ls="", marker="*", ms=12, mfc=INK, mec="white", label="best on val"),
        ], loc="lower right", frameon=False, fontsize=10, ncol=4, bbox_to_anchor=(1.0, -0.55), handletextpad=0.3,
            columnspacing=1.0)

fig.text(0.055, 0.018, "Rejected proposals (scored only on a 3-article minibatch) "
         "are not drawn. Source: agent-sandbox/v3/gepa/out/*/progress.jsonl", fontsize=10, color=INK2)
fig.savefig(DEST, facecolor="white")
print("wrote", DEST)
