from dataclasses import dataclass
from map import Map, Room, pick_room_size
import random


@dataclass
class Region:
    x: int
    y: int
    width: int
    height: int
    depth: int


def _split_pos(lo: int, hi: int, rng: random.Random, spread: float) -> int:
    """Pick a cut in [lo, hi] from a normal distribution centred on the midpoint."""
    if lo == hi:
        return lo
    mid = (lo + hi) / 2
    sigma = max((hi - lo) * spread, 0.5)
    return min(hi, max(lo, round(rng.gauss(mid, sigma))))


def _partition(region: Region, leaves: list[Region], rng: random.Random,
               min_w: int, min_h: int, max_depth: int, ratio: float, spread: float) -> None:
    can_v = region.width >= 2 * min_w    # vertical cut -> left/right halves
    can_h = region.height >= 2 * min_h   # horizontal cut -> top/bottom halves

    # 1.1: leaf if depth limit reached or no valid split exists
    if region.depth >= max_depth or not (can_v or can_h):
        leaves.append(region)
        return

    # 1.2: choose direction from aspect ratio
    if can_v and region.width >= ratio * region.height:
        vertical = True
    elif can_h and region.height >= ratio * region.width:
        vertical = False
    elif can_v and can_h:
        vertical = rng.random() < 0.5
    else:
        vertical = can_v

    # 1.3: choose position, keeping both children >= minimum size
    d = region.depth + 1
    if vertical:
        cut = _split_pos(region.x + min_w, region.x + region.width - min_w, rng, spread)
        a = Region(region.x, region.y, cut - region.x, region.height, d)
        b = Region(cut, region.y, region.x + region.width - cut, region.height, d)
    else:
        cut = _split_pos(region.y + min_h, region.y + region.height - min_h, rng, spread)
        a = Region(region.x, region.y, region.width, cut - region.y, d)
        b = Region(region.x, cut, region.width, region.y + region.height - cut, d)

    _partition(a, leaves, rng, min_w, min_h, max_depth, ratio, spread)
    _partition(b, leaves, rng, min_w, min_h, max_depth, ratio, spread)


def bsp(map: Map, rng: random.Random | int | None = None, max_depth: int = 5,
        padding: int = 1, ratio: float = 1.25, spread: float = 0.15,
        max_aspect: float | None = None) -> tuple[Map, list[Region]]:
    """Binary space partitioning room generation.

    rng:       random.Random instance or int seed (same seed -> same map), None = unseeded.
    max_depth: maximum recursion depth (at most 2**max_depth leaves).
    padding:   empty cells kept between a room and its leaf's border (space for corridors).
               Rooms in neighbouring leaves are therefore at least 2*padding apart.
    ratio:     a region whose width/height (or height/width) is >= ratio is split across its long side.
    spread:    std-dev of the cut position as a fraction of the valid cut interval.
    max_aspect: longest room side / shortest side limit (None = no limit).
    Returns (map, leaves).
    """
    if not isinstance(rng, random.Random):
        rng = random.Random(rng)

    # smallest region that can still hold a minimum-size room plus padding
    min_w = map.minw + 2 * padding
    min_h = map.minh + 2 * padding

    leaves: list[Region] = []
    _partition(Region(0, 0, map.n, map.m, 0), leaves, rng, min_w, min_h, max_depth, ratio, spread)

    # 1.4: one room per leaf, if it fits
    room_id = 1
    for leaf in leaves:
        avail_w = leaf.width - 2 * padding
        avail_h = leaf.height - 2 * padding
        if avail_w < map.minw or avail_h < map.minh:
            continue  # too small, stays empty
        w, h = pick_room_size(rng, map.minw, min(map.maxw, avail_w),
                              map.minh, min(map.maxh, avail_h), max_aspect)
        x = rng.randint(leaf.x + padding, leaf.x + leaf.width - padding - w)
        y = rng.randint(leaf.y + padding, leaf.y + leaf.height - padding - h)
        for j in range(h):
            for i in range(w):
                map.grid[y + j][x + i] = 2
        map.rooms.append(Room(room_id, x, y, w, h))
        room_id += 1

    return map, leaves


if __name__ == "__main__":
    seed = 42
    dungeon = Map()
    dungeon, leaves = bsp(dungeon, rng=random.Random(seed))

    for row in dungeon.grid:
        print(" ".join(str(cell) for cell in row))

    print(f"\nseed: {seed}")
    print(f"leaves: {len(leaves)}, rooms generated: {len(dungeon.rooms)}")
    for room in dungeon.rooms: print(room, "centre:", room.centre)
