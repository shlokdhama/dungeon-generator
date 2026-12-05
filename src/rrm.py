from map import Map,Room,pick_room_size
import random


def rrm(map: Map, rng: random.Random | int | None = None, gap: int = 1,
        max_rooms: int = 25, max_attempts: int = 100) -> tuple[Map, int, int]:
    """Random room placement.

    rng: a random.Random instance, or an int seed (same seed -> same map), or None for a fresh unseeded generator.
    gap: minimum number of empty cells required between any two rooms.
    max_rooms: stop once this many rooms are placed.
    max_attempts: stop after this many placement attempts.
    Room areas are drawn between map.min_area and map.max_area.
    Returns (map, attempts, rejected).
    """
    if not isinstance(rng, random.Random):
        rng = random.Random(rng)

    room_id=1
    attempts=0
    rejected=0
    while(room_id<=max_rooms and attempts<max_attempts):
        size=pick_room_size(rng,map.min_area,map.max_area,map.n,map.m)
        if size is None: break  # no room of the allowed area fits on the board
        w,h=size
        x=rng.randint(0,map.n-w)
        y=rng.randint(0,map.m-h)

        # check the room plus a `gap`-wide border around it, clamped to the grid
        x0=max(0,x-gap); x1=min(map.n,x+w+gap)
        y0=max(0,y-gap); y1=min(map.m,y+h+gap)
        valid=True
        for j in range(y0,y1):
            for i in range(x0,x1):
                if(map.grid[j][i]!=0):
                    valid=False
                    break
            if(valid==False): break

        if(valid==True):
            for i in range(w):
                    for j in range(h):
                        map.grid[y+j][x+i]=2
            map.rooms.append(Room(room_id,x,y,w,h))
            room_id+=1
        else: rejected+=1
        attempts+=1
    return map, attempts, rejected

if __name__ == "__main__":
    seed=42
    dungeon=Map()
    dungeon,attempts,rejected=rrm(dungeon, rng=random.Random(seed), gap=1)

    for row in dungeon.grid:
        print(" ".join(str(cell) for cell in row))

    print(f"\nseed: {seed}")
    print(f"rooms generated: {len(dungeon.rooms)}")
    print(f"attempts: {attempts}, rejected: {rejected}")
    for room in dungeon.rooms: print(room)
