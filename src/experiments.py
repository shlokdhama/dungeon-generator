"""Follow-up experiments behind the claims in results/README.md.

    python src/experiments.py > results/followup_output.txt

Logged run by run, with the same columns as the sweep data:
    results/data/variability_300.csv   7 settings, 300 fresh seeds (1000-1299), both algorithms
    results/data/rrm_attempts.csv      RRM with different attempt budgets, 60 seeds

Printed only: room-size bias in RRM, how full BSP regions are, where the runtime goes, and
how well the room-graph path length matches real walking distance on the grid.

Both CSVs are rewritten on every run. Needs scipy for the significance tests.
"""
import functools
import os
import random
import statistics as st
import time
from collections import Counter, deque

import scipy.stats as ss

import app
import map as map_module
from app import ALGOS, Inputs, generate, init_csv, log_run, measure
from sweep import BASELINE

DATA_DIR = os.path.join(app.PROJECT_ROOT, "results", "data")
VARIABILITY_CSV = os.path.join(DATA_DIR, "variability_300.csv")
ATTEMPTS_CSV = os.path.join(DATA_DIR, "rrm_attempts.csv")

SETTINGS = {
    "baseline": BASELINE,
    "depth 5": Inputs(6400, 36, 225, 5),
    "depth 8": Inputs(6400, 36, 225, 8),
    "side 48": Inputs(48 * 48, 36, 225, 6),
    "max area 900": Inputs(6400, 36, 900, 6),
    "min area 100": Inputs(6400, 100, 225, 6),
    "min area 144": Inputs(6400, 144, 225, 6),
}
METRICS = ("rooms", "walkable_pct", "avg_path_len_norm", "room_spread_cv")


def fresh(path):
    if os.path.exists(path):
        os.remove(path)
    init_csv(path)


def variability():
    print("A. 300 fresh seeds per setting. cv = sd/mean. "
          "p(spread): Brown-Forsythe, p(mean): Welch t-test")
    fresh(VARIABILITY_CSV)
    for name, inputs in SETTINGS.items():
        data = {a: [] for a in ALGOS}
        for seed in range(1000, 1300):
            for algo in ALGOS:
                res = generate(inputs, algo, seed)
                out = measure(res)
                log_run(res, out, VARIABILITY_CSV, experiment=f"variability: {name}")
                data[algo].append(out)
        print(f"\n{name}")
        for k in METRICS:
            x, y = ([o[k] for o in data[a]] for a in ALGOS)
            cells = " | ".join(f"{a.upper()} {st.mean(v):7.3f} sd {st.stdev(v):6.3f} cv {100 * st.stdev(v) / st.mean(v):4.1f}%"
                               for a, v in zip(ALGOS, (x, y)))
            # a metric pinned to one value (e.g. by the room cap) has no spread to test
            if min(st.stdev(x), st.stdev(y)) == 0:
                tests = "not tested (no spread)"
            else:
                tests = (f"p(spread) {ss.levene(x, y, center='median').pvalue:.2g}  "
                         f"p(mean) {ss.ttest_ind(x, y, equal_var=False).pvalue:.2g}")
            print(f"  {k:18} {cells} | {tests}")
        ms = [1000 * st.median(o["total_seconds"] for o in data[a]) for a in ALGOS]
        print(f"  median runtime     RRM {ms[0]:.2f} ms | BSP {ms[1]:.2f} ms")
        sizes = [st.mean(o["mean_room_area"] for o in data[a]) for a in ALGOS]
        print(f"  mean room area     RRM {sizes[0]:.0f} | BSP {sizes[1]:.0f}")
        if name.startswith("min area"):
            print("  BSP regions: runs ", sorted(Counter(o["leaves"] for o in data["bsp"]).items()))


def rrm_attempts():
    print("\n\nB. RRM attempt budget at the baseline board, 60 seeds "
          "(attempts = attempts per room x room cap)")
    fresh(ATTEMPTS_CSV)
    original = app.RRM_ATTEMPTS_PER_ROOM
    try:
        for depth, per_room in ((6, 5), (6, 20), (6, 80), (6, 320), (8, 5), (8, 20)):
            app.RRM_ATTEMPTS_PER_ROOM = per_room
            outs = []
            for seed in range(60):
                res = generate(Inputs(6400, 36, 225, depth), "rrm", seed)
                out = measure(res)
                log_run(res, out, ATTEMPTS_CSV, experiment=f"rrm_attempts: {per_room} per room")
                outs.append(out)
            print(f"  cap {2 ** depth:3}  attempts {per_room * 2 ** depth:6}: "
                  f"rooms {st.mean(o['rooms'] for o in outs):.1f}  "
                  f"walkable {st.mean(o['walkable_pct'] for o in outs):.1f}%  "
                  f"median runtime {1000 * st.median(o['total_seconds'] for o in outs):.2f} ms")
    finally:
        app.RRM_ATTEMPTS_PER_ROOM = original


def rrm_size_bias():
    print("\n\nC. RRM: mean area of proposed vs accepted rooms, 60 seeds")
    for mx in (225, 900, 1600):
        proposed = [map_module.pick_room_size(random.Random(i), 36, mx, 80, 80) for i in range(5000)]
        runs = [generate(Inputs(6400, 36, mx, 6), "rrm", s).map.rooms for s in range(60)]
        print(f"  max area {mx:4}: proposed {st.mean(w * h for w, h in proposed):.0f}  "
              f"accepted {st.mean(r.area for q in runs for r in q):.0f}  "
              f"(first five {st.mean(r.area for q in runs for r in q[:5]):.0f}, "
              f"last five {st.mean(r.area for q in runs for r in q[-5:]):.0f})")


def bsp_fill():
    print("\n\nD. BSP: region area vs room area, 60 seeds")
    for mn, mx in ((4, 225), (36, 225), (36, 1600), (100, 225)):
        regions, rooms = [], []
        for seed in range(60):
            res = generate(Inputs(6400, mn, mx, 6), "bsp", seed)
            regions += [r.width * r.height for r in res.leaves]
            rooms += [r.area for r in res.map.rooms]
        print(f"  min {mn:3} max {mx:4}: mean region {st.mean(regions):.0f} (largest {max(regions)})  "
              f"mean room {st.mean(rooms):.0f}  rooms fill {100 * sum(rooms) / sum(regions):.0f}% of regions")


def runtime_split():
    print("\n\nE. Where the time goes, median ms over 20 seeds (instrumented, so slower than the logged runs)")
    original = map_module._size_options
    spent = [0.0]

    def timed(*args):
        t = time.perf_counter()
        out = original.__wrapped__(*args)
        spent[0] += time.perf_counter() - t
        return out

    cached = functools.lru_cache(maxsize=None)(timed)
    map_module._size_options = app._size_options = cached
    try:
        for side in (80, 256, 1024, 2048):
            for algo in ALGOS:
                parts = []
                for seed in range(20):
                    spent[0] = 0.0
                    res = generate(Inputs(side * side, 36, 225, 6), algo, seed)
                    parts.append((spent[0], res.gen_seconds - spent[0], res.corridor_seconds))
                a, b, c = (1000 * st.median(p) for p in zip(*parts))
                print(f"  side {side:4} {algo.upper()}: listing room shapes {a:5.2f}  "
                      f"rest of room generation {b:5.2f}  corridors {c:5.2f}")
    finally:
        map_module._size_options = app._size_options = original


def walking_distance(m):
    """Mean shortest walk between every pair of room centres, over walkable grid cells."""
    centres = [r.centre for r in m.rooms]
    total = []
    for i, c in enumerate(centres):
        dist, q = {c: 0}, deque([c])
        while q:
            x, y = q.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < m.size and 0 <= ny < m.size and m.grid[ny][nx] and (nx, ny) not in dist:
                    dist[nx, ny] = dist[x, y] + 1
                    q.append((nx, ny))
        total += [dist[k] for k in centres[i + 1:]]
    return st.mean(total)


def path_metric_check():
    print("\n\nF. Room-graph path length vs walking distance on the grid, baseline, 30 seeds")
    for algo in ALGOS:
        graph, grid = [], []
        for seed in range(30):
            res = generate(BASELINE, algo, seed)
            graph.append(measure(res)["avg_path_len"])
            grid.append(walking_distance(res.map))
        print(f"  {algo.upper()}: graph {st.mean(graph):.1f}  grid {st.mean(grid):.1f}  "
              f"mean ratio {st.mean(a / b for a, b in zip(graph, grid)):.3f}  "
              f"correlation {st.correlation(graph, grid):.3f}")


if __name__ == "__main__":
    for algo in ALGOS:          # warm-up, so start-up costs don't land in the first timing
        generate(BASELINE, algo, 0)
    variability()
    rrm_attempts()
    rrm_size_bias()
    bsp_fill()
    runtime_split()
    path_metric_check()
