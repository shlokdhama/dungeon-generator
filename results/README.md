# Results: RRM vs BSP

We compared random room placement (RRM) with binary space partitioning (BSP) on room count, walkable ratio, path length and runtime.

**Neither algorithm is better overall.** At our baseline, BSP produces more, smaller rooms and runs faster, while RRM produces fewer, larger rooms and covers more of the board. Average path length is about the same. Several of these results change with the settings, as described below.

## Setup

- **Baseline:** 80×80 board, room area 36–225 cells, max depth 6.
- **Sweeps:** one input changes at a time while the others stay at the baseline. There are 33 distinct settings with 30 seeds each, and both algorithms use the same seeds (1,980 distinct runs).
- **Follow-up:** 7 settings were repeated with 300 new seeds each (4,200 runs), because 30 seeds were too few to judge spread.
- **Attempt limit:** RRM was run with different numbers of placement attempts (360 runs).
- **Shared corridor step:** both algorithms use the same corridor code, a minimum spanning tree plus 15% extra links.

Walkable ratio counts room and corridor cells. Path length is the average shortest route between all pairs of rooms along the corridors, divided by the board side.

## Baseline comparison

Mean (standard deviation) over 300 seeds. Runtime is the median.

| Metric | RRM | BSP | Difference in means |
|---|---|---|---|
| Room count | 33.0 (2.7) | 50.4 (5.5) | p < 0.001 |
| Walkable ratio | 49.7% (2.5) | 45.5% (2.4) | p < 0.001 |
| Path length ÷ board side | 1.163 (0.150) | 1.176 (0.140) | not significant (p = 0.29) |
| Runtime | 9.8 ms | 3.7 ms | not tested |
| Mean room area | 94 cells | 55 cells | not tested |

Runtimes vary between sessions on the same machine: the earlier 30-seed sweep measured about 5.6 and 2.4 ms. Compare the algorithms within a session, not across sessions.

![Distribution of each metric at the baseline, 30 seeds](figures/01_distributions_baseline.png)

## Sample maps

All samples use seed 12. Of the 30 sweep seeds, it is the one whose baseline room count, walkable ratio and path length are closest to the 300-seed averages for both algorithms. These are single maps, so use the tables for conclusions.

Blue is room, yellow is corridor, and the faint lines on the BSP maps show its regions. Each group after the first changes one input from the baseline.

### Baseline

80×80 board, room area 36–225, max depth 6.

| RRM: 34 rooms, 49.4% walkable | BSP: 47 rooms, 45.1% walkable |
|---|---|
| ![RRM, baseline](figures/samples/baseline_rrm.png) | ![BSP, baseline](figures/samples/baseline_bsp.png) |

### Max room area 900

RRM places some much larger rooms. BSP barely changes, because its regions limit room size.

| RRM: 23 rooms, 56.6% walkable | BSP: 47 rooms, 45.4% walkable |
|---|---|
| ![RRM, max room area 900](figures/samples/max_area_900_rrm.png) | ![BSP, max room area 900](figures/samples/max_area_900_bsp.png) |

### Min room area 4

Both reach the 64-room cap, but BSP leaves much more of the board empty.

| RRM: 64 rooms, 51.9% walkable | BSP: 64 rooms, 27.1% walkable |
|---|---|
| ![RRM, min room area 4](figures/samples/min_area_4_rrm.png) | ![BSP, min room area 4](figures/samples/min_area_4_bsp.png) |

### 128×128 board

With more space, both reach the 64-room cap.

| RRM: 64 rooms, 41.9% walkable | BSP: 64 rooms, 34.3% walkable |
|---|---|
| ![RRM, 128×128 board](figures/samples/board_128_rrm.png) | ![BSP, 128×128 board](figures/samples/board_128_bsp.png) |

To redraw one, for example the RRM map at max room area 900:

```
python src/visualize.py rrm 12 --max-depth 6 --max-room-area 900
```

## How each input changes the result

![Each metric across the four sweeps](figures/02_sweeps_mean_sd.png)

- **Room count:** BSP's lead is not universal. RRM places more rooms when the max room area is 64 or less, and both reach the 64-room cap on large boards.
- **Walkable ratio:** RRM's lead disappears as the minimum room area grows. At a minimum of 100 the two are not significantly different (p = 0.18).
- **Path length:** the algorithms match at the baseline but not everywhere. With 300 seeds, RRM's paths are 5% longer at depth 5, and BSP's are 9% longer at max room area 900.
- **Runtime:** BSP is faster on small boards and RRM on large ones. They cross between 192×192 and 256×256.

## Variability

We expected BSP to vary less between seeds. **The data does not support that as a general rule.**

The table shows standard deviation as a percentage of the mean, over 300 seeds. Lower is steadier.

| Setting | Rooms, RRM | Rooms, BSP | Walkable, RRM | Walkable, BSP |
|---|---|---|---|---|
| Baseline | **8.2** | 10.9 | 5.1 | 5.4 |
| Depth 5 | 7.2 | **4.9** | **5.6** | 8.1 |
| Max room area 900 | 18.0 | **10.9** | 7.5 | **5.2** |
| Min room area 100 | **7.3** | 13.5 | **5.5** | 7.9 |

In the sweeps, 17 of the 33 settings were not close to the room cap, which hides variation. BSP was relatively steadier in 10 of those 17 for room count and 6 of 17 for walkable ratio.

![Relative spread across the sweeps](figures/03_variability.png)

## Failures

None found. In the sweep data, no run exceeded the room cap, broke the room area limits or produced an empty map. We also regenerated 290 runs on boards up to 256×256: all matched their logged room count, and every room was reachable. Larger boards were not checked for reachability on the grid.

The 60 sweep runs with no path length are all at depth 0, where there is only one room.

## Unexpected results

![Charts of the unexpected results](figures/04_anomalies.png)

### RRM's room count depends on the attempt limit

Our code allows RRM 20 attempts per room of its cap. At the baseline it runs out of attempts long before it reaches the cap:

| Attempts | Rooms | Walkable ratio | Median runtime |
|---|---|---|---|
| 320 | 26.2 | 43.6% | 3.1 ms |
| 1,280 (used in the sweeps) | 33.1 | 49.6% | 8.6 ms |
| 5,120 | 39.3 | 54.4% | 24.5 ms |
| 20,480 | 44.1 | 57.7% | 92.1 ms |

Raising the cap from 64 to 256 with the same number of attempts changed nothing. Every RRM room count, walkable ratio and runtime here therefore depends on this limit.

### RRM favours small rooms

At the baseline, proposed rooms average 140 cells but accepted rooms average 93. The first five rooms placed average 127 cells and the last five 55, because large rooms stop fitting as the board fills.

### Max room area barely affects BSP

BSP's splits use only the minimum room area, so the maximum never changes its room count. Regions average 127 cells, so raising the maximum above 225 has almost no effect on room size either.

### BSP leaves space unused when the minimum room area is small

Rooms fill 42% of their regions at the baseline, but only 25% when the minimum room area is 4.

### BSP's slowdown on large boards is partly our code

At 2048×2048, listing the possible room shapes takes 7.1 ms for BSP and 1.0 ms for RRM, because BSP repeats it for regions of different sizes. That step could be made faster. Corridors also take longer (13.1 ms vs 9.7 ms).

## Hypotheses

| Hypothesis | Result |
|---|---|
| **H1:** BSP layouts are more spatially organised | **Partly supported.** Using how evenly room area is spread over a 4×4 grid of blocks, BSP is more even at the baseline (0.177 vs 0.219, lower is more even). It is less even at depth 5 and on boards of 128×128 and larger. |
| **H2:** Normal distributions give controlled variation | **Not tested.** BSP's cut positions use a normal distribution, but room dimensions do not, and we never varied or replaced the distribution. |
| **H3:** Spatial constraints plus corridors give diverse, fully connected maps | **Connectivity supported** in every map checked. Diversity was only measured as spread in the metrics above. |

## Limits

- All sweeps vary one input around a single baseline, so combined effects are not covered.
- RRM's results depend on the attempt limit, and runtimes depend on this Python implementation and machine.
- Path length is measured on the room graph. At the baseline it is 2% above true walking distance for RRM and 3% below for BSP, so small path differences should not be over-read.
- The metrics describe structure, not how the maps play.

## Files

| File | Contents |
|---|---|
| [data/sweeps.csv](data/sweeps.csv) | All sweep runs: 2,160 rows, including 180 repeats of the baseline, which appears in all four sweeps |
| [data/variability_300.csv](data/variability_300.csv) | 300-seed follow-up |
| [data/rrm_attempts.csv](data/rrm_attempts.csv) | RRM attempt-limit runs |
| [analysis_output.txt](analysis_output.txt) | Full sweep tables and failure checks |
| [followup_output.txt](followup_output.txt) | Follow-up statistics, including the room-size, runtime and path checks |
