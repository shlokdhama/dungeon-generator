"""One-input-at-a-time sweeps over the four inputs, logged to results/data/sweeps.csv.

For each sweep, one input takes each of its test values while the other three stay at
BASELINE. Every setting runs SEEDS seeds, and every seed runs both RRM and BSP, so the two
algorithms are always compared on the same seeds. Rows are tagged with the sweep name
(`experiment`) and the input being changed (`varied_input`).

    python src/sweep.py                     # all sweeps, 30 seeds
    python src/sweep.py --only max_depth    # one sweep
    python src/sweep.py --seeds 5           # quick check

Rows are appended, so move the existing CSV aside before a full re-run.
"""
import argparse
import os
import time
from dataclasses import replace

from app import Inputs, generate, run, PROJECT_ROOT

CSV_PATH = os.path.join(PROJECT_ROOT, "results", "data", "sweeps.csv")

# Every sweep holds the other inputs at these values.
# Depth 6 (room cap 64) so neither algorithm is pinned to its room cap at 80x80.
BASELINE = Inputs(board_area=80 * 80, min_room_area=36, max_room_area=225, max_depth=6)

SWEEPS = {
    # sides 32..512 for behaviour, 1024 and 2048 for runtime scaling
    "board_area": [s * s for s in (32, 48, 64, 80, 128, 192, 256, 384, 512, 1024, 2048)],
    # 4 = 2x2 rooms; 225 = equal to the max, so every room is 15x15
    "min_room_area": [4, 9, 16, 25, 36, 64, 100, 144, 225],
    # 36 = equal to the min; 1600 = a quarter of the 80x80 board
    "max_room_area": [36, 64, 100, 225, 400, 900, 1600],
    # 0 = a single room
    "max_depth": [0, 1, 2, 3, 4, 5, 6, 7, 8],
}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seeds", type=int, default=30, help="seeds per setting (0..N-1)")
    p.add_argument("--only", choices=list(SWEEPS), help="run just one sweep")
    args = p.parse_args()

    # warm-up so the first logged run's timing isn't inflated by start-up costs
    for algo in ("rrm", "bsp"):
        generate(BASELINE, algo, 0)

    sweeps = {args.only: SWEEPS[args.only]} if args.only else SWEEPS
    total = sum(len(v) for v in sweeps.values()) * args.seeds * 2
    done = 0
    start = time.perf_counter()
    for name, values in sweeps.items():
        for value in values:
            inputs = replace(BASELINE, **{name: value})
            inputs.validate()
            t = time.perf_counter()
            for seed in range(args.seeds):
                run(inputs, seed=seed, csv_path=CSV_PATH, experiment=f"sweep_{name}", varied_input=name)
            done += args.seeds * 2
            print(f"{name}={value}: {args.seeds} seeds x 2 algos in {time.perf_counter() - t:.1f}s "
                  f"({done}/{total} rows)", flush=True)
    print(f"done: {done} rows appended to {CSV_PATH} in {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
