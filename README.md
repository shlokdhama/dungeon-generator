# Procedural Dungeon Generator

A comparison of two ways to generate dungeon maps: random room placement (RRM) and binary space partitioning (BSP).

## Research question

How can recursive spatial partitioning and probabilistic methods be combined to generate diverse, structurally coherent and connected dungeon layouts?

## Sample maps

Both maps use the baseline settings and seed 12. Blue is room, yellow is corridor, and the faint lines on the BSP map show its regions.

| RRM: 34 rooms, 49.4% walkable | BSP: 47 rooms, 45.1% walkable |
|---|---|
| ![RRM sample map](results/figures/samples/baseline_rrm.png) | ![BSP sample map](results/figures/samples/baseline_bsp.png) |

See [more samples at other settings](results/README.md#sample-maps).

## Key results

At the baseline (80×80 board, room area 36–225 cells, max depth 6), averaged over 300 seeds:

| | RRM | BSP |
|---|---|---|
| Room count | 33.0 | **50.4** |
| Walkable ratio | **49.7%** | 45.5% |
| Path length ÷ board side | 1.163 | 1.176 (no significant difference) |
| Median runtime | 9.8 ms | **3.7 ms** |

- **Neither algorithm is better overall.** BSP gives more, smaller rooms; RRM gives fewer, larger rooms and more floor.
- **BSP is not consistently less variable**, contrary to what we expected. Which one is steadier depends on the settings.
- **RRM's results depend on its attempt limit.** With 16 times the attempts it goes from 33 to 44 rooms, but takes about 11 times as long.
- **BSP is faster on small boards and RRM on large ones**, crossing between 192×192 and 256×256.
- **No failures were found.** Every room was reachable in all 290 maps checked.

![Each metric as one input changes at a time](results/figures/02_sweeps_mean_sd.png)

See the [full results](results/README.md) for the method, all charts, unexpected findings and limits.

## Hypotheses

- **H1:** BSP produces more spatially organised layouts than unconstrained random room placement. *Partly supported: true at the baseline, but not at every setting.*
- **H2:** Using probability distributions (particularly normal distributions) for room dimensions introduces controlled variation in generated layouts. *Not tested yet.*
- **H3:** Combining spatial constraints with corridor generation can produce diverse yet fully connected environments. *Connectivity supported; diversity needs a more direct measure.*

## How it works

1. **Rooms**
   - **RRM** tries random positions and keeps each room that doesn't touch another, until it reaches the room cap or runs out of attempts.
   - **BSP** repeatedly splits the board in two, then places one room in each final region.
2. **Corridors:** both use Kruskal's minimum spanning tree on the distances between rooms, plus 15% extra links to create loops.
3. **Measurement:** each run logs its inputs, seed and metrics to a CSV. The same inputs and seed always give the same map.

## Running it

Needs Python 3.10 or later. Generating maps uses only the standard library; charts need matplotlib and the follow-up statistics need scipy.

```
pip install matplotlib scipy
```

Run both algorithms at the baseline and log them to `runs.csv`:

```
python src/app.py --board-area 6400 --min-room-area 36 --max-room-area 225 --max-depth 6
```

| Input | Meaning |
|---|---|
| `--board-area` | Area of the square board, in cells |
| `--min-room-area`, `--max-room-area` | Room area range, in cells |
| `--max-depth` | BSP split depth; also sets RRM's room cap to 2^depth |

Add `--runs 20` for more seeds, or `--image` to save a picture of each map. To draw one specific map:

```
python src/visualize.py bsp 42 --max-depth 6
```

To rebuild the results:

| Command | What it does |
|---|---|
| `python src/analyse.py` | Prints the tables and redraws the charts from the saved sweep data |
| `python src/experiments.py` | Re-runs the follow-up experiments and replaces their CSVs |
| `python src/sweep.py` | Re-runs the sweeps. It appends, so move `results/data/sweeps.csv` aside first |

## Project layout

```
src/
  map.py          board, rooms and room sizes
  rrm.py          random room placement
  bsp.py          binary space partitioning
  corridors.py    corridor generation
  app.py          runs, measures and logs both algorithms
  visualize.py    draws a map
  sweep.py        one-input-at-a-time sweeps
  analyse.py      tables, charts and failure checks
  experiments.py  follow-up experiments
results/          findings, data and charts
```

## Future directions

- Compare RRM and BSP at equal runtime instead of a fixed attempt limit.
- Test H2 by swapping the distributions used for cuts and room sizes.
- Three-dimensional environment generation.
- Agent-based navigation and pathfinding.
- User-guided procedural generation.

**Status:** Ongoing
