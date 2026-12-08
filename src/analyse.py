"""Analyse results/data/sweeps.csv: distributions, averages, variability, and a failure audit.

    python src/analyse.py              # tables + charts into results/figures/
    python src/analyse.py --no-audit   # skip regenerating maps for the audit

The audit regenerates a sample of the logged runs and checks the invariants the CSV
cannot show on its own (every room reachable, rooms inside the area bounds, room cap
respected), so "no failures" is a measured claim rather than an assumption.
"""
import argparse
import csv
import math
import os
import statistics as st
from collections import defaultdict, deque

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(PROJECT_ROOT, "results", "data", "sweeps.csv")
FIG_DIR = os.path.join(PROJECT_ROOT, "results", "figures")

# two series only: categorical slots 1 and 2, light surface
C = {"rrm": "#257de0", "bsp": "#f47230"}
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
LABEL = {"rrm": "RRM", "bsp": "BSP"}
ALGOS = ("rrm", "bsp")

SWEEPS = ["board_area", "min_room_area", "max_room_area", "max_depth"]
SWEEP_TITLE = {"board_area": "Board area (side, cells)", "min_room_area": "Min room area (cells)",
               "max_room_area": "Max room area (cells)", "max_depth": "Max depth"}
METRICS = [("rooms", "Room count", 1.0),
           ("walkable_pct", "Walkable (% of board)", 1.0),
           ("avg_path_len_norm", "Avg path length / board side", 1.0),
           ("total_seconds", "Runtime (ms)", 1000.0)]

BASELINE = {"board_area": 6400, "min_room_area": 36, "max_room_area": 225, "max_depth": 6}
INPUT_KEYS = ("board_area", "min_room_area", "max_room_area", "max_depth")


def num(r, k, scale=1.0):
    v = r[k]
    return None if v == "" else float(v) * scale


def load(path=CSV_PATH):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def key(r):
    return (r["algo"], int(r["seed"])) + tuple(int(r[k]) for k in INPUT_KEYS)


def dedupe(rows):
    """One row per (algo, seed, inputs). The baseline setting appears in all four
    sweeps with the same seeds, so those rows are the same deterministic run repeated."""
    seen, out = set(), []
    for r in rows:
        k = key(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def style(ax, title="", xlabel="", ylabel=""):
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
        ax.spines[s].set_linewidth(1)
    ax.tick_params(colors=INK2, labelsize=8, length=0)
    if title:
        ax.set_title(title, color=INK, fontsize=10, pad=8)
    ax.set_xlabel(xlabel, color=INK2, fontsize=8)
    ax.set_ylabel(ylabel, color=INK2, fontsize=8)


def legend(fig, extra=()):
    handles = [Line2D([], [], color=C[a], lw=2, marker="o", ms=5, label=LABEL[a]) for a in ALGOS]
    handles += list(extra)
    fig.legend(handles=handles, loc="lower center", ncol=len(handles), frameon=False,
               fontsize=9, labelcolor=INK2, bbox_to_anchor=(0.5, 0.0))


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    path = os.path.join(FIG_DIR, name)
    fig.savefig(path, dpi=140, facecolor=SURFACE)
    plt.close(fig)
    print(f"  wrote {os.path.relpath(path, PROJECT_ROOT)}")
    return path


# ---------------------------------------------------------------- grouping helpers
def by_setting(rows):
    """{(sweep, value, algo): [rows]} for sweep rows only."""
    g = defaultdict(list)
    for r in rows:
        if r["experiment"].startswith("sweep_"):
            g[(r["varied_input"], int(r[r["varied_input"]]), r["algo"])].append(r)
    return g


def values_of(g, sweep):
    return sorted({k[1] for k in g if k[0] == sweep})


def series(g, sweep, algo, col, scale=1.0):
    """(xs, means, sds) across a sweep, skipping settings with no data."""
    xs, means, sds = [], [], []
    for v in values_of(g, sweep):
        vals = [num(r, col, scale) for r in g[(sweep, v, algo)]]
        vals = [x for x in vals if x is not None and not math.isnan(x)]
        if vals:
            xs.append(v)
            means.append(st.mean(vals))
            sds.append(st.pstdev(vals) if len(vals) > 1 else 0.0)
    return xs, means, sds


def median_iqr(g, sweep, algo, col, scale=1.0):
    """(xs, medians, q1s, q3s): for timings, where a few slow outliers distort mean and sd."""
    out = []
    for v in values_of(g, sweep):
        vals = [x for x in (num(r, col, scale) for r in g[(sweep, v, algo)]) if x is not None]
        q1, med, q3 = st.quantiles(vals, n=4)
        out.append((v, med, q1, q3))
    return tuple(zip(*out))


def xticks_for(sweep, xs):
    if sweep == "board_area":
        return [math.isqrt(v) for v in xs]
    return xs


# ---------------------------------------------------------------- figures
def fig_distributions(rows):
    """Per-seed values at the baseline setting: shape, spread and overlap, not just means."""
    base = [r for r in rows if all(int(r[k]) == v for k, v in BASELINE.items())]
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.6))
    rng = __import__("random").Random(0)
    for ax, (col, label, scale) in zip(axes, METRICS):
        for i, algo in enumerate(ALGOS):
            vals = [num(r, col, scale) for r in base if r["algo"] == algo]
            vals = [v for v in vals if v is not None]
            ys = [i + rng.uniform(-0.16, 0.16) for _ in vals]
            ax.scatter(vals, ys, s=22, color=C[algo], alpha=0.55, lw=0, zorder=3)
            m, sd = st.mean(vals), st.pstdev(vals)
            ax.plot([m - sd, m + sd], [i + 0.3] * 2, color=C[algo], lw=2, zorder=4)
            ax.plot([m], [i + 0.3], marker="|", ms=12, color=C[algo], mew=2.5, zorder=5)
            ax.text(m, i + 0.44, f"{m:.3g}", color=INK, fontsize=8, ha="center")
        style(ax, label, "", "")
        ax.set_yticks([0, 1], [LABEL[a] for a in ALGOS], fontsize=9)
        ax.set_ylim(-0.5, 1.75)
        ax.grid(axis="y", visible=False)
    fig.suptitle("Distribution over 30 seeds at the baseline setting "
                 "(80x80 board, room area 36-225, depth 6)", color=INK, fontsize=11)
    extra = [Line2D([], [], color=INK2, lw=2, label="mean +/- 1 sd"),
             Line2D([], [], color=INK2, marker="o", lw=0, ms=5, alpha=0.55, label="one seed")]
    legend(fig, extra)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    return save(fig, "01_distributions_baseline.png")


def fig_sweeps(g):
    """Mean +/- 1 sd for each metric across each sweep: 4 metrics x 4 sweeps."""
    fig, axes = plt.subplots(len(METRICS), len(SWEEPS), figsize=(14, 11))
    for row, (col, label, scale) in enumerate(METRICS):
        for j, sweep in enumerate(SWEEPS):
            ax = axes[row][j]
            for algo in ALGOS:
                if col == "total_seconds":
                    xs, means, lo, hi = median_iqr(g, sweep, algo, col, scale)
                else:
                    xs, means, sds = series(g, sweep, algo, col, scale)
                    lo = [m - s for m, s in zip(means, sds)]
                    hi = [m + s for m, s in zip(means, sds)]
                ticks = xticks_for(sweep, xs)
                ax.fill_between(ticks, lo, hi, color=C[algo], alpha=0.16, lw=0)
                ax.plot(ticks, means, color=C[algo], lw=2, marker="o", ms=4, zorder=3)
            style(ax, SWEEP_TITLE[sweep] if row == 0 else "",
                  "", label if j == 0 else "")
            if sweep == "board_area":
                ax.set_xscale("log", base=2)
                ax.set_xticks([32, 64, 128, 256, 512, 1024, 2048])
                ax.set_xticklabels(["32", "64", "128", "256", "512", "1k", "2k"])
            if col == "total_seconds":
                ax.set_yscale("log")
            if row == len(METRICS) - 1:
                ax.set_xlabel(SWEEP_TITLE[sweep], color=INK2, fontsize=8)
    fig.suptitle("One input at a time: mean +/- 1 sd over 30 seeds "
                 "(runtime: median and middle 50%)", color=INK, fontsize=12)
    legend(fig, [Line2D([], [], color=INK2, lw=6, alpha=0.2, label="spread across seeds")])
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    return save(fig, "02_sweeps_mean_sd.png")


def fig_variability(g):
    """Relative spread (sd / mean) of room count and walkable %: tests the 'BSP varies
    less' expectation from the BSP spec."""
    fig, axes = plt.subplots(2, len(SWEEPS), figsize=(14, 6))
    for row, (col, label) in enumerate([("rooms", "Room count"), ("walkable_pct", "Walkable %")]):
        for j, sweep in enumerate(SWEEPS):
            ax = axes[row][j]
            for algo in ALGOS:
                xs, means, sds = series(g, sweep, algo, col)
                pts = [(x, 100 * s / m) for x, m, s in zip(xs, means, sds) if m]
                if not pts:
                    continue
                ticks = xticks_for(sweep, [p[0] for p in pts])
                ax.plot(ticks, [p[1] for p in pts], color=C[algo], lw=2, marker="o", ms=4, zorder=3)
            style(ax, SWEEP_TITLE[sweep] if row == 0 else "", "",
                  f"{label}\nspread (sd/mean, %)" if j == 0 else "")
            if sweep == "board_area":
                ax.set_xscale("log", base=2)
                ax.set_xticks([32, 64, 128, 256, 512, 1024, 2048])
                ax.set_xticklabels(["32", "64", "128", "256", "512", "1k", "2k"])
            if row == 1:
                ax.set_xlabel(SWEEP_TITLE[sweep], color=INK2, fontsize=8)
    fig.suptitle("Variability: lower means more repeatable across seeds", color=INK, fontsize=12)
    legend(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return save(fig, "03_variability.png")


def fig_anomalies(g):
    """The three results that need explaining."""
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))

    # 1. BSP ignores max_room_area: mean room area vs the cap it is given
    ax = axes[0]
    for algo in ALGOS:
        xs, means, sds = series(g, "max_room_area", algo, "mean_room_area")
        ax.fill_between(xs, [m - s for m, s in zip(means, sds)],
                        [m + s for m, s in zip(means, sds)], color=C[algo], alpha=0.16, lw=0)
        ax.plot(xs, means, color=C[algo], lw=2, marker="o", ms=4, zorder=3)
    xs = values_of(g, "max_room_area")
    ax.plot(xs, xs, color=INK2, lw=1.5, ls=":", zorder=2)
    ax.text(xs[-2] * 0.8, xs[-2], "room = max", color=INK2, fontsize=8, ha="right")
    ax.set_xscale("log")
    ax.set_yscale("log")
    style(ax, "BSP room size stops responding to the max", "Max room area (cells)", "Mean room area (cells)")

    # 2. runtime crossover with board size
    ax = axes[1]
    for algo in ALGOS:
        xs, means, _, _ = median_iqr(g, "board_area", algo, "total_seconds", 1000.0)
        ax.plot([math.isqrt(x) for x in xs], means, color=C[algo], lw=2, marker="o", ms=4, zorder=3)
    ax.set_xscale("log", base=2)
    ax.set_xticks([32, 64, 128, 256, 512, 1024, 2048])
    ax.set_xticklabels(["32", "64", "128", "256", "512", "1k", "2k"])
    ax.set_yscale("log")
    style(ax, "RRM is slower on small boards, BSP on large", "Board side (cells)", "Median runtime (ms)")

    # 3. RRM rejection rate drives its room count
    ax = axes[2]
    xs, rej, _ = series(g, "board_area", "rrm", "rejection_rate", 100.0)
    _, fill, _ = series(g, "board_area", "rrm", "room_fill", 100.0)
    sides = [math.isqrt(x) for x in xs]
    ax.plot(sides, rej, color=C["rrm"], lw=2, marker="o", ms=4, zorder=3)
    ax.plot(sides, fill, color=C["rrm"], lw=2, ls="--", marker="s", ms=4, zorder=3)
    ax.text(sides[-4], rej[-4] + 8, "attempts rejected", color=INK, fontsize=8)
    ax.text(sides[-4], fill[-4] - 8, "rooms placed, % of cap", color=INK, fontsize=8)
    ax.set_xscale("log", base=2)
    ax.set_xticks([32, 64, 128, 256, 512, 1024, 2048])
    ax.set_xticklabels(["32", "64", "128", "256", "512", "1k", "2k"])
    style(ax, "RRM runs out of attempts on small boards", "Board side (cells)", "Percent")

    fig.suptitle("Unexpected results", color=INK, fontsize=12)
    legend(fig)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    return save(fig, "04_anomalies.png")


# ---------------------------------------------------------------- tables & audit
def table_overview(rows, uniq):
    print(f"rows in CSV: {len(rows)}   unique (algo, seed, inputs) runs: {len(uniq)}")
    dupes = len(rows) - len(uniq)
    if dupes:
        print(f"  note: {dupes} rows repeat the baseline setting, which appears in all four "
              f"sweeps with the same seeds (deterministic, so identical). Deduped for distributions.")
    base = [r for r in uniq if all(int(r[k]) == v for k, v in BASELINE.items())]
    print(f"\nbaseline setting, {len(base)//2} seeds per algorithm:")
    print(f"  {'metric':<28} {'RRM mean':>10} {'sd':>7} {'BSP mean':>10} {'sd':>7}  {'overlap':>8}")
    for col, label, scale in METRICS:
        cells = []
        vals = {}
        for algo in ALGOS:
            v = [num(r, col, scale) for r in base if r["algo"] == algo]
            v = [x for x in v if x is not None]
            vals[algo] = v
            cells += [st.mean(v), st.pstdev(v)]
        lo = max(min(vals["rrm"]), min(vals["bsp"]))
        hi = min(max(vals["rrm"]), max(vals["bsp"]))
        overlap = "yes" if hi >= lo else "none"
        print(f"  {label:<28} {cells[0]:10.3g} {cells[1]:7.3g} {cells[2]:10.3g} {cells[3]:7.3g}  {overlap:>8}")


def table_failures(rows):
    print("\nfailure / edge-case audit from the CSV")
    bad_cap = [r for r in rows if int(r["rooms"]) > int(r["room_cap"])]
    no_rooms = [r for r in rows if int(r["rooms"]) == 0]
    no_path = [r for r in rows if r["avg_path_len"] == ""]
    tree_wrong = [r for r in rows if int(r["rooms"]) and int(r["tree_edges"]) != int(r["rooms"]) - 1]
    empty_leaves = [r for r in rows if r["algo"] == "bsp" and r["leaves"] and
                    int(r["leaves"]) > int(r["rooms"])]
    area_out = [r for r in rows if r["min_room_area_seen"] and
                (int(r["min_room_area_seen"]) < int(r["min_room_area"]) or
                 int(r["max_room_area_seen"]) > int(r["max_room_area"]))]
    print(f"  rooms over the cap:                 {len(bad_cap)}")
    print(f"  runs with no rooms:                 {len(no_rooms)}")
    print(f"  room area outside the input range:  {len(area_out)}")
    print(f"  spanning tree not rooms-1 edges:    {len(tree_wrong)}")
    print(f"  runs with no path metric:           {len(no_path)}"
          + (f"  (all at max_depth=0: {all(r['max_depth'] == '0' for r in no_path)})" if no_path else ""))
    print(f"  BSP runs with empty leaves:         {len(empty_leaves)}"
          f"  (of {sum(1 for r in rows if r['algo'] == 'bsp')} BSP runs)")
    if empty_leaves:
        worst = max(empty_leaves, key=lambda r: int(r["leaves"]) - int(r["rooms"]))
        counts = defaultdict(int)
        for r in empty_leaves:
            counts[(int(r["board_side"]), int(r["min_room_area"]), int(r["max_depth"]))] += 1
        print(f"    most empty leaves in one run: {int(worst['leaves']) - int(worst['rooms'])} "
              f"(side {worst['board_side']}, min area {worst['min_room_area']}, depth {worst['max_depth']})")
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
        print("    most affected settings (side, min area, depth): "
              + ", ".join(f"{k} x{v}" for k, v in top))
    return len(bad_cap) + len(no_rooms) + len(area_out) + len(tree_wrong)


def audit_regenerate(rows, sample_sides=256):
    """Regenerate a sample of logged runs and check connectivity on the grid itself."""
    from app import Inputs, generate
    print("\nregeneration audit (checks the CSV cannot do: reachability, reproducibility)")
    seen, checked, failures = set(), 0, []
    for r in rows:
        if int(r["board_side"]) > sample_sides or int(r["seed"]) > 4:
            continue
        k = key(r)
        if k in seen:
            continue
        seen.add(k)
        inputs = Inputs(*(int(r[c]) for c in INPUT_KEYS))
        res = generate(inputs, r["algo"], int(r["seed"]))
        m = res.map
        if len(m.rooms) != int(r["rooms"]):
            failures.append(("not reproducible", k))
            continue
        g = m.grid
        start = (m.rooms[0].x, m.rooms[0].y)
        seen_cells, q = {start}, deque([start])
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < m.size and 0 <= ny < m.size and g[ny][nx] and (nx, ny) not in seen_cells:
                    seen_cells.add((nx, ny))
                    q.append((nx, ny))
        if not all((rm.x, rm.y) in seen_cells for rm in m.rooms):
            failures.append(("unreachable room", k))
        checked += 1
    print(f"  regenerated {checked} runs (board side <= {sample_sides}, seeds 0-4)")
    print(f"  not reproducible from its seed: {sum(1 for f in failures if f[0] == 'not reproducible')}")
    print(f"  runs with an unreachable room:  {sum(1 for f in failures if f[0] == 'unreachable room')}")
    for kind, k in failures[:5]:
        print(f"    {kind}: {k}")
    return len(failures)


def table_sweep(g, sweep):
    print(f"\n== {sweep} (mean +/- sd over 30 seeds; ms = median; uneven = room_spread_cv, lower is more even)")
    head = (f"{'value':>9} | {'rooms RRM':>12} {'rooms BSP':>12} | {'walk% RRM':>11} {'walk% BSP':>11} | "
            f"{'path RRM':>8} {'path BSP':>8} | {'ms RRM':>7} {'ms BSP':>7} | {'uneven RRM':>10} {'BSP':>6}")
    print(head)
    for v in values_of(g, sweep):
        cells = []
        for col, scale in (("rooms", 1), ("walkable_pct", 1), ("avg_path_len_norm", 1),
                           ("total_seconds", 1000), ("room_spread_cv", 1)):
            for algo in ALGOS:
                vals = [num(r, col, scale) for r in g[(sweep, v, algo)]]
                vals = [x for x in vals if x is not None]
                centre = st.median if col == "total_seconds" else st.mean
                cells.append((centre(vals), st.pstdev(vals)) if vals else (float("nan"), 0))
        print(f"{v:>9} | {cells[0][0]:6.1f}+-{cells[0][1]:<4.1f} {cells[1][0]:6.1f}+-{cells[1][1]:<4.1f} | "
              f"{cells[2][0]:5.1f}+-{cells[2][1]:<4.1f} {cells[3][0]:5.1f}+-{cells[3][1]:<4.1f} | "
              f"{cells[4][0]:8.3f} {cells[5][0]:8.3f} | {cells[6][0]:7.2f} {cells[7][0]:7.2f} | "
              f"{cells[8][0]:10.3f} {cells[9][0]:6.3f}")


def table_variability(uniq):
    """How often BSP has the lower relative spread, leaving out settings where either
    algorithm averages over 95% of the room cap (the cap itself hides variation there)."""
    groups = defaultdict(lambda: defaultdict(list))
    for r in uniq:
        groups[tuple(int(r[k]) for k in INPUT_KEYS)][r["algo"]].append(r)
    kept = [d for d in groups.values()
            if all(st.mean(float(r["room_fill"]) for r in d[a]) <= 0.95 for a in ALGOS)]
    print(f"\nrelative spread (sd/mean): {len(kept)} of {len(groups)} settings are not near the room cap")
    for col in ("rooms", "walkable_pct"):
        def cv(rows):
            v = [num(r, col) for r in rows]
            return st.pstdev(v) / st.mean(v)
        print(f"  {col:<14} BSP steadier than RRM in {sum(cv(d['bsp']) < cv(d['rrm']) for d in kept)} of {len(kept)}")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--csv", default=CSV_PATH)
    p.add_argument("--no-audit", action="store_true", help="skip regenerating maps")
    args = p.parse_args()

    rows = load(args.csv)
    uniq = dedupe(rows)
    g = by_setting(rows)

    table_overview(rows, uniq)
    for sweep in SWEEPS:
        table_sweep(g, sweep)
    table_variability(uniq)
    problems = table_failures(uniq)
    if not args.no_audit:
        problems += audit_regenerate(uniq)
    print(f"\ntotal problems found: {problems}")

    print("\ncharts:")
    fig_distributions(uniq)
    fig_sweeps(g)
    fig_variability(g)
    fig_anomalies(g)


if __name__ == "__main__":
    main()
