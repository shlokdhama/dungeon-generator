from map import Map,Room
import random


def rrm(map: Map) -> Map:
    room_id=1
    it=0
    rejected=0
    while(room_id<=25 and it<100):
        w=random.randint(map.minw,map.maxw)
        h=random.randint(map.minh,map.maxh)
        x=random.randint(0,map.n-w)
        y=random.randint(0,map.m-h)
        valid=True
        for i in range(w):
            for j in range(h):
                if(map.grid[y+j][x+i]!=0):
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
        it+=1
    return map  

if __name__ == "__main__":
    dungeon=Map()
    dungeon=rrm(dungeon)

    for row in dungeon.grid:
        print(" ".join(str(cell) for cell in row))

    print(f"\nrooms generated: {len(dungeon.rooms)}")
    for room in dungeon.rooms: print(room)