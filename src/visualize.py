import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

from corridors import CORRIDOR

COLORS = {"empty": "#1b1b22", "corridor": "#c9a227", "room": "#6f8fb3"}


def draw(res, out: str) -> str:
    """Render an app.Result (rooms, corridors, BSP leaves) to a PNG. Returns the summary line."""
    m, leaves, cfg = res.map, res.leaves, res.config
    corr = sum(row.count(CORRIDOR) for row in m.grid)
    info = (f"attempts={res.attempts}  rejected={res.rejected}" if cfg.algo == "rrm"
            else f"leaves={len(leaves)}")

    fig, ax = plt.subplots(figsize=(9, 9.6))
    ax.imshow(m.grid, cmap=ListedColormap([COLORS["empty"], COLORS["corridor"], COLORS["room"]]),
              vmin=0, vmax=2, interpolation="nearest")

    # BSP leaf boundaries
    for l in leaves:
        ax.add_patch(plt.Rectangle((l.x - 0.5, l.y - 0.5), l.width, l.height,
                                   fill=False, ec="#ffffff", lw=0.5, alpha=0.25))
    # room ids at centres
    for r in m.rooms:
        cx, cy = r.centre
        ax.text(cx, cy, str(r.id), ha="center", va="center", fontsize=7, color="white", weight="bold")

    summary = (f"rooms={len(m.rooms)}  {info}  tree edges={len(res.tree)}  "
               f"loops={len(res.extra)}  corridor cells={corr}")
    ax.set_title(f"{cfg.algo.upper()} + Kruskal corridors   {m.n}x{m.m}   seed={cfg.seed}\n{summary}",
                 fontsize=10)

    handles = [Patch(color=COLORS["room"], label="room (2)"),
               Patch(color=COLORS["corridor"], label="corridor (1)"),
               Patch(color=COLORS["empty"], label="empty (0)")]
    if leaves:
        handles.append(Patch(fill=False, ec="gray", label="BSP leaf"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.02),
              ncol=len(handles), frameon=False, fontsize=9)
    ax.set_xticks([]); ax.set_yticks([])
    plt.tight_layout()
    plt.savefig(out, dpi=130)
    plt.close(fig)
    return summary


if __name__ == "__main__":
    from app import Config, generate

    p = argparse.ArgumentParser(description="Render a generated dungeon (default parameters) to PNG. "
                                            "Use app.py --image to render with custom parameters.")
    p.add_argument("algo", nargs="?", default="bsp", choices=["bsp", "rrm"])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("-o", "--out", help="output PNG (default: dungeon_<algo>_seed<seed>.png)")
    args = p.parse_args()

    out = args.out or f"dungeon_{args.algo}_seed{args.seed}.png"
    print(draw(generate(Config(algo=args.algo, seed=args.seed)), out))
    print(f"saved {out}")
