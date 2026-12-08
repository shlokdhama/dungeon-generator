"""Run both dungeon generators (RRM and BSP) and log each run to runs.csv.

There are exactly four inputs:
    --board-area      area of the square board, in cells (side = sqrt of this)
    --min-room-area   smallest room area, in cells
    --max-room-area   largest room area, in cells
    --max-depth       BSP recursion depth; also sets RRM's room cap (2 ** max_depth)

Every other setting is a fixed constant below. Each run uses a fresh random seed, which is
written to the CSV so the run can be reproduced.

Each CSV row is one run of one algorithm: the inputs first, then the measured outputs.

Examples:
    python src/app.py
    python src/app.py --board-area 2560000 --min-room-area 100 --max-room-area 250000 --max-depth 7
    python src/app.py --runs 20             # 20 seeds, each run with both algorithms
    python src/app.py --image               # also save a PNG per run (off by default)
"""
import argparse
import csv
import heapq
import math
import os
import random
import statistics
import time
from dataclasses import dataclass, asdict, fields
from datetime import datetime

from map import Map, MAX_ROOM_ASPECT, min_room_side, _size_options
from rrm import rrm
from bsp import bsp
from corridors import connect, CORRIDOR, ROOM

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(PROJECT_ROOT, "runs.csv")

ALGOS = ("rrm", "bsp")

# ---- fixed settings (not inputs) -------------------------------------------------------
RRM_GAP = 1                    # empty cells between any two RRM rooms
RRM_ATTEMPTS_PER_ROOM = 20     # RRM placement attempts = this x room cap
BSP_PADDING = 1                # empty cells between a BSP room and its region's border
BSP_SPLIT_RATIO = 1.25         # aspect ratio above which a region is cut across its long side
BSP_SPLIT_SPREAD = 0.15        # std-dev of cut position, as a fraction of the valid interval
EXTRA_RATIO = 0.15             # loops added back = this x tree edges
CORRIDOR_WIDTH = 1
# -----------------------------------------------------------------------------------------


@dataclass
class Inputs:
    board_area: int = 6400
    min_room_area: int = 36
    max_room_area: int = 225
    max_depth: int = 5

    @property
    def board_side(self) -> int:
        return math.isqrt(self.board_area)

    @property
    def rrm_max_rooms(self) -> int:
        return 2 ** self.max_depth

    def validate(self) -> None:
        if self.board_area < 1:
            raise ValueError("board_area must be positive")
        if not 1 <= self.min_room_area <= self.max_room_area:
            raise ValueError("need 1 <= min_room_area <= max_room_area")
        if self.max_depth < 0:
            raise ValueError("max_depth must be >= 0")
        if min_room_side(self.min_room_area) > self.board_side:
            raise ValueError(f"a room of area {self.min_room_area} cannot fit on a "
                             f"{self.board_side}x{self.board_side} board")


@dataclass
class Result:
    inputs: Inputs
    algo: str
    seed: int
    map: Map
    leaves: list
    tree: list
    extra: list
    attempts: int | None
    rejected: int | None
    gen_seconds: float
    corridor_seconds: float


OUTPUT_FIELDS = [
    "board_side",
    # room count
    "rooms", "room_cap", "room_fill", "attempts", "rejected", "rejection_rate", "leaves",
    # walkable ratio
    "room_cells", "corridor_cells", "room_pct", "corridor_pct", "walkable_pct",
    # path length (room graph: corridors weighted by Manhattan distance between room centres)
    "avg_path_len", "avg_path_len_norm", "max_path_len", "mean_corridor_edge_len",
    # runtime
    "gen_seconds", "corridor_seconds", "total_seconds",
    # layout
    "tree_edges", "loops", "dead_ends",
    "mean_room_area", "median_room_area", "min_room_area_seen", "max_room_area_seen",
    "mean_room_aspect", "room_spread_cv",
]
CSV_FIELDS = (["timestamp", "experiment", "varied_input", "algo", "seed"]
              + [f.name for f in fields(Inputs)] + OUTPUT_FIELDS)

EVENNESS_BLOCKS = 4   # room_spread_cv splits the board into this many x this many blocks


def generate(inputs: Inputs, algo: str, seed: int) -> Result:
    if algo not in ALGOS:
        raise ValueError(f"unknown algo {algo!r}")
    inputs.validate()
    rng = random.Random(seed)
    m = Map(size=inputs.board_side, min_area=inputs.min_room_area, max_area=inputs.max_room_area)

    # start every run with an empty room-size cache, so runtime doesn't depend on earlier runs
    _size_options.cache_clear()
    t0 = time.perf_counter()
    attempts = rejected = None
    leaves = []
    if algo == "rrm":
        cap = inputs.rrm_max_rooms
        m, attempts, rejected = rrm(m, rng=rng, gap=RRM_GAP, max_rooms=cap,
                                    max_attempts=RRM_ATTEMPTS_PER_ROOM * cap)
    else:
        m, leaves = bsp(m, rng=rng, max_depth=inputs.max_depth, padding=BSP_PADDING,
                        ratio=BSP_SPLIT_RATIO, spread=BSP_SPLIT_SPREAD)
    t1 = time.perf_counter()
    m, tree, extra = connect(m, rng=rng, extra_ratio=EXTRA_RATIO, width=CORRIDOR_WIDTH)
    t2 = time.perf_counter()

    return Result(inputs, algo, seed, m, leaves, tree, extra, attempts, rejected, t1 - t0, t2 - t1)


def _shortest_paths(n: int, edges: list[tuple[int, int, int]]) -> list[list[float]]:
    """All-pairs shortest path lengths (Dijkstra from every node) on an undirected weighted graph."""
    adj = [[] for _ in range(n)]
    for a, b, w in edges:
        adj[a].append((b, w))
        adj[b].append((a, w))
    out = []
    for src in range(n):
        dist = [math.inf] * n
        dist[src] = 0
        heap = [(0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for v, w in adj[u]:
                if d + w < dist[v]:
                    dist[v] = d + w
                    heapq.heappush(heap, (d + w, v))
        out.append(dist)
    return out


def _room_spread_cv(m: Map, k: int = EVENNESS_BLOCKS) -> float | str:
    """Coefficient of variation of room cells across a k x k grid of blocks.
    0 = room area spread perfectly evenly over the board; higher = more clustered."""
    blocks = [0] * (k * k)
    xs = [m.size * i // k for i in range(k + 1)]
    for y, row in enumerate(m.grid):
        by = y * k // m.size
        for bx in range(k):
            blocks[by * k + bx] += row[xs[bx]:xs[bx + 1]].count(ROOM)
    mean = statistics.mean(blocks)
    return round(statistics.pstdev(blocks) / mean, 4) if mean else ""


def measure(res: Result) -> dict:
    m = res.map
    total = m.size * m.size
    room_cells = sum(row.count(ROOM) for row in m.grid)
    corridor_cells = sum(row.count(CORRIDOR) for row in m.grid)

    degree = {r.id: 0 for r in m.rooms}
    for a, b in res.tree + res.extra:
        degree[a] += 1
        degree[b] += 1

    areas = [r.area for r in m.rooms]
    aspects = [max(r.width, r.height) / min(r.width, r.height) for r in m.rooms]
    by_id = {r.id: r for r in m.rooms}
    edges = res.tree + res.extra
    edge_lens = [abs(by_id[a].centre[0] - by_id[b].centre[0]) + abs(by_id[a].centre[1] - by_id[b].centre[1])
                 for a, b in edges]

    # path length between every pair of rooms, walking along corridors
    index = {r.id: i for i, r in enumerate(m.rooms)}
    dist = _shortest_paths(len(m.rooms), [(index[a], index[b], w) for (a, b), w in zip(edges, edge_lens)])
    pair_lens = [dist[i][j] for i in range(len(m.rooms)) for j in range(i + 1, len(m.rooms))]

    cap = 2 ** res.inputs.max_depth

    def mean(v): return round(statistics.mean(v), 3) if v else ""

    return {
        "board_side": m.size,
        "rooms": len(m.rooms),
        "room_cap": cap,
        "room_fill": round(len(m.rooms) / cap, 4),
        "attempts": "" if res.attempts is None else res.attempts,
        "rejected": "" if res.rejected is None else res.rejected,
        "rejection_rate": round(res.rejected / res.attempts, 4) if res.attempts else "",
        "leaves": len(res.leaves) if res.algo == "bsp" else "",
        "room_cells": room_cells,
        "corridor_cells": corridor_cells,
        "room_pct": round(100 * room_cells / total, 3),
        "corridor_pct": round(100 * corridor_cells / total, 3),
        "walkable_pct": round(100 * (room_cells + corridor_cells) / total, 3),
        "avg_path_len": mean(pair_lens),
        "avg_path_len_norm": round(statistics.mean(pair_lens) / m.size, 4) if pair_lens else "",
        "max_path_len": max(pair_lens) if pair_lens else "",
        "mean_corridor_edge_len": mean(edge_lens),
        "gen_seconds": round(res.gen_seconds, 5),
        "corridor_seconds": round(res.corridor_seconds, 5),
        "total_seconds": round(res.gen_seconds + res.corridor_seconds, 5),
        "tree_edges": len(res.tree),
        "loops": len(res.extra),
        "dead_ends": sum(1 for d in degree.values() if d == 1),
        "mean_room_area": mean(areas),
        "median_room_area": statistics.median(areas) if areas else "",
        "min_room_area_seen": min(areas) if areas else "",
        "max_room_area_seen": max(areas) if areas else "",
        "mean_room_aspect": mean(aspects),
        "room_spread_cv": _room_spread_cv(m),
    }


def init_csv(path: str = CSV_PATH) -> None:
    """Create the CSV with its header if it doesn't exist; refuse to append to a mismatched header."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        with open(path, newline="") as f:
            header = next(csv.reader(f), [])
        if header != CSV_FIELDS:
            raise SystemExit(f"{path} has a different header than this version of app.py; "
                             f"rename or move it aside, then run again.")
        return
    with open(path, "w", newline="") as f:
        csv.writer(f).writerow(CSV_FIELDS)


def log_run(res: Result, outputs: dict, path: str = CSV_PATH,
            experiment: str = "manual", varied_input: str = "") -> None:
    row = {"timestamp": datetime.now().isoformat(timespec="seconds"),
           "experiment": experiment, "varied_input": varied_input,
           "algo": res.algo, "seed": res.seed, **asdict(res.inputs), **outputs}
    with open(path, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=CSV_FIELDS).writerow(row)


def run(inputs: Inputs, seed: int | None = None, csv_path: str | None = CSV_PATH,
        image: bool = False, experiment: str = "manual", varied_input: str = "") -> list[dict]:
    """Run RRM and BSP once each with the same inputs and seed; log both to the CSV."""
    if seed is None:
        seed = random.SystemRandom().randrange(2 ** 32)
    results = []
    for algo in ALGOS:
        res = generate(inputs, algo, seed)
        outputs = measure(res)
        if csv_path:
            init_csv(csv_path)
            log_run(res, outputs, csv_path, experiment, varied_input)
        if image:
            import visualize
            out = f"dungeon_{algo}_{inputs.board_side}x{inputs.board_side}_seed{seed}.png"
            visualize.draw(res, out)
            outputs["image"] = out
        results.append({"algo": algo, "seed": seed, **outputs})
    return results


def _parser() -> argparse.ArgumentParser:
    d = Inputs()
    p = argparse.ArgumentParser(description="Generate dungeons with RRM and BSP and log runs to runs.csv.")
    p.add_argument("--board-area", type=int, default=d.board_area,
                   help=f"area of the square board in cells (default {d.board_area})")
    p.add_argument("--min-room-area", type=int, default=d.min_room_area,
                   help=f"smallest room area in cells (default {d.min_room_area})")
    p.add_argument("--max-room-area", type=int, default=d.max_room_area,
                   help=f"largest room area in cells (default {d.max_room_area})")
    p.add_argument("--max-depth", type=int, default=d.max_depth,
                   help=f"BSP max depth; RRM room cap is 2**max_depth (default {d.max_depth})")
    p.add_argument("--runs", type=int, default=1, help="how many times to run (new seed each time)")
    p.add_argument("--image", action="store_true", help="also save a PNG per run (off by default)")
    return p


if __name__ == "__main__":
    args = _parser().parse_args()
    inputs = Inputs(args.board_area, args.min_room_area, args.max_room_area, args.max_depth)
    try:
        inputs.validate()
    except ValueError as e:
        raise SystemExit(f"invalid inputs: {e}")
    if inputs.board_side ** 2 != inputs.board_area:
        print(f"note: {inputs.board_area} is not a perfect square; using a "
              f"{inputs.board_side}x{inputs.board_side} board ({inputs.board_side ** 2} cells)")

    for _ in range(args.runs):
        for out in run(inputs, image=args.image):
            print(f"{out['algo']} seed={out['seed']}: rooms={out['rooms']} room%={out['room_pct']} "
                  f"walkable%={out['walkable_pct']} corridors={out['corridor_cells']} "
                  f"dead_ends={out['dead_ends']}" + (f" -> {out['image']}" if "image" in out else ""))
    print(f"logged {len(ALGOS) * args.runs} row(s) to {CSV_PATH}")
