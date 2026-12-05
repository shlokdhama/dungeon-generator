from dataclasses import dataclass, field
from functools import lru_cache
import math
import random

# Rooms are sized by area; their longer side is at most this many times the shorter side,
# so an area range doesn't produce 1-cell-wide corridors-as-rooms.
MAX_ROOM_ASPECT = 2.0


@lru_cache(maxsize=None)
def _size_options(min_area: int, max_area: int, max_w: int, max_h: int,
                  max_aspect: float) -> tuple[tuple[int, int, int], ...]:
    """All widths that admit at least one valid height, as (w, h_lo, h_hi)."""
    opts = []
    for w in range(1, max_w + 1):
        lo = max(1, -(-min_area // w), math.ceil(w / max_aspect))
        hi = min(max_h, max_area // w, math.floor(w * max_aspect))
        if lo <= hi:
            opts.append((w, lo, hi))
    return tuple(opts)


def pick_room_size(rng: random.Random, min_area: int, max_area: int, max_w: int, max_h: int,
                   max_aspect: float = MAX_ROOM_ASPECT) -> tuple[int, int] | None:
    """Random (width, height) with min_area <= w*h <= max_area, w <= max_w, h <= max_h and
    longest/shortest side <= max_aspect. Returns None if no such room exists."""
    opts = _size_options(min_area, max_area, max_w, max_h, max_aspect)
    if not opts:
        return None
    w, lo, hi = rng.choice(opts)
    return w, rng.randint(lo, hi)


def min_room_side(min_area: int) -> int:
    """Side of the smallest square room that meets min_area."""
    return math.isqrt(min_area - 1) + 1 if min_area > 0 else 1


@dataclass
class Room:
    id: int
    x: int
    y: int
    width: int
    height: int

    @property
    def centre(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def area(self) -> int:
        return self.width * self.height


@dataclass
class Map:
    size: int = 80          # the board is size x size cells
    min_area: int = 36      # smallest room area, in cells
    max_area: int = 225     # largest room area, in cells

    rooms: list[Room] = field(default_factory=list)
    grid: list[list[int]] = field(init=False)

    def __post_init__(self):
        self.grid = [[0 for _ in range(self.size)] for _ in range(self.size)]

    # width / height of the (square) board
    @property
    def n(self) -> int:
        return self.size

    @property
    def m(self) -> int:
        return self.size
