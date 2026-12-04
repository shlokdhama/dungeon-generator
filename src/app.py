"""Run the dungeon generators with every parameter adjustable, and log each run to a CSV.

Each CSV row is one run: the parameters first, then the outputs measured for those parameters.

Examples:
    python src/app.py                                   # one BSP run, seed 42, defaults
    python src/app.py --algo both --runs 20             # seeds 42..61 for RRM and BSP
    python src/app.py --algo rrm --width 1600 --height 1600 --min-room-w 10 --max-room-w 500 \
                  --min-room-h 10 --max-room-h 500 --rrm-max-rooms 100 --rrm-max-attempts 2000
    python src/app.py --algo bsp --seed 7 --image       # also save a PNG of the map
"""
import argparse
import csv
import os
import random
import statistics
import time
from dataclasses import dataclass, asdict, fields, replace
from datetime import datetime

from map import Map
from rrm import rrm
from bsp import bsp
from corridors import connect, CORRIDOR, ROOM

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(PROJECT_ROOT, "runs.csv")


@dataclass
class Config:
    algo: str = "bsp"                 # "rrm" or "bsp"
    seed: int = 42

    # map
    width: int = 80
    height: int = 80
    min_room_w: int = 6
    max_room_w: int = 15
    min_room_h: int = 6
    max_room_h: int = 15
    max_aspect: float | None = None   # longest/shortest room side limit, None = no limit

    # RRM
    rrm_gap: int = 1
    rrm_max_rooms: int = 25
    rrm_max_attempts: int = 100

    # BSP
    bsp_max_depth: int = 5
    bsp_padding: int = 1
    bsp_split_ratio: float = 1.25
    bsp_split_spread: float = 0.15

    # corridors
    extra_ratio: float = 0.15
    corridor_width: int = 1


@dataclass
class Result:
    config: Config
    map: Map
    leaves: list
    tree: list
    extra: list
    attempts: int | None
    rejected: int | None
    gen_seconds: float
    corridor_seconds: float


# parameters that only apply to one algorithm; left blank in the CSV for the other
_ALGO_ONLY = {"rrm": ("bsp_",), "bsp": ("rrm_",)}

OUTPUT_FIELDS = [
    "rooms", "attempts", "rejected", "leaves",
    "tree_edges", "loops", "dead_ends",
    "room_cells", "corridor_cells", "room_pct", "walkable_pct",
    "mean_room_area", "median_room_area", "min_room_area", "max_room_area", "mean_room_aspect",
    "mean_corridor_edge_len", "gen_seconds", "corridor_seconds",
]
CSV_FIELDS = ["timestamp"] + [f.name for f in fields(Config)] + OUTPUT_FIELDS


def generate(cfg: Config) -> Result:
    if cfg.algo not in ("rrm", "bsp"):
        raise ValueError(f"unknown algo {cfg.algo!r}")
    rng = random.Random(cfg.seed)
    m = Map(m=cfg.height, n=cfg.width,
            minw=cfg.min_room_w, maxw=cfg.max_room_w,
            minh=cfg.min_room_h, maxh=cfg.max_room_h)

    t0 = time.perf_counter()
    attempts = rejected = None
    leaves = []
    if cfg.algo == "rrm":
        m, attempts, rejected = rrm(m, rng=rng, gap=cfg.rrm_gap, max_rooms=cfg.rrm_max_rooms,
                                    max_attempts=cfg.rrm_max_attempts, max_aspect=cfg.max_aspect)
    else:
        m, leaves = bsp(m, rng=rng, max_depth=cfg.bsp_max_depth, padding=cfg.bsp_padding,
                        ratio=cfg.bsp_split_ratio, spread=cfg.bsp_split_spread,
                        max_aspect=cfg.max_aspect)
    t1 = time.perf_counter()
    m, tree, extra = connect(m, rng=rng, extra_ratio=cfg.extra_ratio, width=cfg.corridor_width)
    t2 = time.perf_counter()

    return Result(cfg, m, leaves, tree, extra, attempts, rejected, t1 - t0, t2 - t1)


def measure(res: Result) -> dict:
    m = res.map
    total = m.n * m.m
    room_cells = sum(row.count(ROOM) for row in m.grid)
    corridor_cells = sum(row.count(CORRIDOR) for row in m.grid)

    degree = {r.id: 0 for r in m.rooms}
    for a, b in res.tree + res.extra:
        degree[a] += 1
        degree[b] += 1

    areas = [r.width * r.height for r in m.rooms]
    aspects = [max(r.width, r.height) / min(r.width, r.height) for r in m.rooms]
    by_id = {r.id: r for r in m.rooms}
    edge_lens = [abs(by_id[a].centre[0] - by_id[b].centre[0]) + abs(by_id[a].centre[1] - by_id[b].centre[1])
                 for a, b in res.tree + res.extra]

    def mean(v): return round(statistics.mean(v), 3) if v else ""

    return {
        "rooms": len(m.rooms),
        "attempts": "" if res.attempts is None else res.attempts,
        "rejected": "" if res.rejected is None else res.rejected,
        "leaves": len(res.leaves) if res.config.algo == "bsp" else "",
        "tree_edges": len(res.tree),
        "loops": len(res.extra),
        "dead_ends": sum(1 for d in degree.values() if d == 1),
        "room_cells": room_cells,
        "corridor_cells": corridor_cells,
        "room_pct": round(100 * room_cells / total, 3),
        "walkable_pct": round(100 * (room_cells + corridor_cells) / total, 3),
        "mean_room_area": mean(areas),
        "median_room_area": statistics.median(areas) if areas else "",
        "min_room_area": min(areas) if areas else "",
        "max_room_area": max(areas) if areas else "",
        "mean_room_aspect": mean(aspects),
        "mean_corridor_edge_len": mean(edge_lens),
        "gen_seconds": round(res.gen_seconds, 4),
        "corridor_seconds": round(res.corridor_seconds, 4),
    }


def init_csv(path: str = CSV_PATH) -> None:
    """Create the CSV with its header if it doesn't exist; refuse to append to a mismatched header."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        with open(path, newline="") as f:
            header = next(csv.reader(f), [])
        if header != CSV_FIELDS:
            raise SystemExit(f"{path} has a different header than this version of app.py; "
                             f"move it aside or pass --csv with a new file name.")
        return
    with open(path, "w", newline="") as f:
        csv.writer(f).writerow(CSV_FIELDS)


def log_run(cfg: Config, outputs: dict, path: str = CSV_PATH) -> None:
    params = asdict(cfg)
    for prefix in _ALGO_ONLY[cfg.algo]:
        for k in params:
            if k.startswith(prefix):
                params[k] = ""
    if params["max_aspect"] is None:
        params["max_aspect"] = ""
    row = {"timestamp": datetime.now().isoformat(timespec="seconds"), **params, **outputs}
    with open(path, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=CSV_FIELDS).writerow(row)


def run(cfg: Config, csv_path: str | None = CSV_PATH, image: bool = False) -> dict:
    """Generate one dungeon, append its parameters + outputs to the CSV, optionally save a PNG."""
    res = generate(cfg)
    outputs = measure(res)
    if csv_path:
        init_csv(csv_path)
        log_run(cfg, outputs, csv_path)
    if image:
        import visualize
        out = f"dungeon_{cfg.algo}_{cfg.width}x{cfg.height}_seed{cfg.seed}.png"
        visualize.draw(res, out)
        outputs["image"] = out
    return outputs


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate dungeons and log runs to CSV.")
    defaults = Config()
    for f in fields(Config):
        flag = "--" + f.name.replace("_", "-")
        default = getattr(defaults, f.name)
        if f.name == "algo":
            p.add_argument(flag, default=default, choices=["rrm", "bsp", "both"])
        elif f.name == "max_aspect":
            p.add_argument(flag, type=float, default=None, help="default: no limit")
        else:
            p.add_argument(flag, type=type(default), default=default, help=f"default: {default}")
    p.add_argument("--runs", type=int, default=1, help="number of seeds to run, starting at --seed")
    p.add_argument("--csv", default=CSV_PATH, help="CSV file to append to (default: runs.csv)")
    p.add_argument("--no-csv", action="store_true", help="don't log to the CSV")
    p.add_argument("--image", action="store_true", help="save a PNG for each run")
    return p


if __name__ == "__main__":
    args = _parser().parse_args()
    base = Config(**{f.name: getattr(args, f.name) for f in fields(Config)})
    algos = ["rrm", "bsp"] if args.algo == "both" else [args.algo]
    csv_path = None if args.no_csv else args.csv

    for algo in algos:
        for seed in range(base.seed, base.seed + args.runs):
            out = run(replace(base, algo=algo, seed=seed), csv_path, args.image)
            print(f"{algo} seed={seed}: rooms={out['rooms']} room%={out['room_pct']} "
                  f"walkable%={out['walkable_pct']} corridors={out['corridor_cells']} "
                  f"dead_ends={out['dead_ends']}" + (f" -> {out['image']}" if "image" in out else ""))
    if csv_path:
        print(f"logged {len(algos) * args.runs} run(s) to {csv_path}")
