from dataclasses import dataclass, field

@dataclass
class Room:
    id: int
    x: int
    y: int
    width: int
    height: int

@dataclass
class Map:
    m: int = 80
    n: int = 80
    minw: int = 6
    maxw: int = 15
    minh: int = 6
    maxh: int = 15

    rooms: list[Room] = field(default_factory=list)
    grid: list[list[int]] = field(init=False)

    def __post_init__(self):
        self.grid = [[0 for _ in range(self.n)] for _ in range(self.m)]