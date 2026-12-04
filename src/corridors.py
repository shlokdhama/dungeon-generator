from map import Map, Room
import random

EMPTY, CORRIDOR, ROOM = 0, 1, 2


def manhattan(a: Room, b: Room) -> int:
    (ax, ay), (bx, by) = a.centre, b.centre
    return abs(ax - bx) + abs(ay - by)


class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]  # path halving
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> bool:
        """Merge the sets of a and b. Returns False if they were already connected."""
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def kruskal(rooms: list[Room]) -> tuple[list[tuple[int, int, int]], list[tuple[int, int, int]]]:
    """Minimum spanning tree over all room pairs, weighted by Manhattan distance between centres.

    Edges are (distance, i, j) with i < j as indices into `rooms`. Sorting by the full tuple
    breaks distance ties by index, so the result is deterministic.
    Returns (tree_edges, rejected_edges), both sorted shortest first.
    """
    edges = sorted(
        (manhattan(rooms[i], rooms[j]), i, j)
        for i in range(len(rooms))
        for j in range(i + 1, len(rooms))
    )
    uf = UnionFind(len(rooms))
    tree, rejected = [], []
    for e in edges:
        (tree if uf.union(e[1], e[2]) else rejected).append(e)
    return tree, rejected


def _inside(room: Room, x: int, y: int) -> bool:
    return room.x <= x < room.x + room.width and room.y <= y < room.y + room.height


def _line(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Cells of an axis-aligned segment, both ends included."""
    if x0 == x1:
        step = 1 if y1 >= y0 else -1
        return [(x0, y) for y in range(y0, y1 + step, step)]
    step = 1 if x1 >= x0 else -1
    return [(x, y0) for x in range(x0, x1 + step, step)]


def _path(a: Room, b: Room, rng: random.Random) -> list[tuple[int, int]]:
    """Corridor cells from room a to room b.

    Straight if the rooms share columns or rows, otherwise an L-shape whose bend direction is
    chosen with rng. The path runs between the rooms' centres; cells inside the rooms are not
    carved later, so only the part between them becomes corridor.
    """
    (ax, ay), (bx, by) = a.centre, b.centre

    # rooms overlap horizontally -> one vertical corridor in a shared column
    lo, hi = max(a.x, b.x), min(a.x + a.width, b.x + b.width) - 1
    if lo <= hi:
        c = rng.randint(lo, hi)
        return _line(c, ay, c, by)

    # rooms overlap vertically -> one horizontal corridor in a shared row
    lo, hi = max(a.y, b.y), min(a.y + a.height, b.y + b.height) - 1
    if lo <= hi:
        r = rng.randint(lo, hi)
        return _line(ax, r, bx, r)

    horizontal_first = _line(ax, ay, bx, ay) + _line(bx, ay, bx, by)[1:]
    vertical_first = _line(ax, ay, ax, by) + _line(ax, by, bx, by)[1:]
    return horizontal_first if rng.random() < 0.5 else vertical_first


def _thicken(path: list[tuple[int, int]], width: int, n: int, m: int) -> list[tuple[int, int]]:
    """Widen a 1-cell path to `width` cells by stamping a width x width square on each cell,
    clipped to the grid. width=1 returns the path unchanged."""
    if width <= 1:
        return path
    offs = range(-(width // 2), width - width // 2)
    seen, out = set(), []
    for x, y in path:
        for dy in offs:
            for dx in offs:
                c = (x + dx, y + dy)
                if 0 <= c[0] < n and 0 <= c[1] < m and c not in seen:
                    seen.add(c)
                    out.append(c)
    return out


def _hits_other_room(path: list[tuple[int, int]], grid: list[list[int]], a: Room, b: Room) -> bool:
    return any(grid[y][x] == ROOM and not _inside(a, x, y) and not _inside(b, x, y) for x, y in path)


def _carve(a: Room, b: Room, grid: list[list[int]], rng: random.Random, width: int = 1) -> int:
    """Carve a corridor between a and b, avoiding third rooms if the other L-bend can.
    Only EMPTY cells are written, so rooms are never overwritten. Returns cells carved."""
    n, m = len(grid[0]), len(grid)
    path = _thicken(_path(a, b, rng), width, n, m)
    if _hits_other_room(path, grid, a, b):
        # try the opposite bend; for straight corridors this is just another L
        (ax, ay), (bx, by) = a.centre, b.centre
        options = [
            _line(ax, ay, bx, ay) + _line(bx, ay, bx, by)[1:],
            _line(ax, ay, ax, by) + _line(ax, by, bx, by)[1:],
        ]
        for alt in options:
            alt = _thicken(alt, width, n, m)
            if alt != path and not _hits_other_room(alt, grid, a, b):
                path = alt
                break
        # if every option crosses a room, keep the original and let it merge through

    carved = 0
    for x, y in path:
        if grid[y][x] == EMPTY:
            grid[y][x] = CORRIDOR
            carved += 1
    return carved


def connect(map: Map, rng: random.Random | int | None = None,
            extra_ratio: float = 0.15, width: int = 1) -> tuple[Map, list[tuple[int, int]], list[tuple[int, int]]]:
    """Connect all rooms with corridors (cells set to 1).

    1. Kruskal's MST over Manhattan distances between room centres.
    2. Add back the shortest rejected edges as loops: round(extra_ratio * tree size) of them.
    3. Carve each edge as a straight or L-shaped corridor.

    rng: random.Random instance or int seed (same seed -> same corridors), None = unseeded.
    width: corridor thickness in cells.
    Returns (map, tree_edges, extra_edges) with edges as (room_id, room_id) pairs.
    """
    if not isinstance(rng, random.Random):
        rng = random.Random(rng)

    rooms = map.rooms
    if len(rooms) < 2:
        return map, [], []

    tree, rejected = kruskal(rooms)
    extra = rejected[:round(extra_ratio * len(tree))]

    for _, i, j in tree + extra:
        _carve(rooms[i], rooms[j], map.grid, rng, width)

    ids = lambda es: [(rooms[i].id, rooms[j].id) for _, i, j in es]
    return map, ids(tree), ids(extra)


if __name__ == "__main__":
    from bsp import bsp

    seed = 42
    rng = random.Random(seed)
    dungeon, _ = bsp(Map(), rng=rng)
    dungeon, tree, extra = connect(dungeon, rng=rng)

    for row in dungeon.grid:
        print(" ".join(str(cell) for cell in row))

    corridor_cells = sum(row.count(CORRIDOR) for row in dungeon.grid)
    print(f"\nseed: {seed}")
    print(f"rooms: {len(dungeon.rooms)}, tree edges: {len(tree)}, extra loops: {len(extra)}")
    print(f"corridor cells: {corridor_cells}")
