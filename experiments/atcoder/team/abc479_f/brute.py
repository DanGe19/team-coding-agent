import sys
from collections import deque

# Plain BFS over configurations. State = tuple pos[i] (coordinate of person i).
# Coordinates are restricted to [min(S+T)-margin, max(S+T)+margin]; margin is
# argv[1] (default 2). N == 1 is just the distance |S-T|.


def main():
    margin = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    d = sys.stdin.read().split()
    n = int(d[0])
    S = list(map(int, d[1:1 + n]))
    T = list(map(int, d[1 + n:1 + 2 * n]))
    if n == 1:
        print(abs(S[0] - T[0]))
        return
    lo = min(S + T) - margin
    hi = max(S + T) + margin
    start = tuple(S)
    goal = tuple(T)
    dist = {start: 0}
    dq = deque([start])
    while dq:
        st = dq.popleft()
        if st == goal:
            print(dist[st])
            return
        occ = {p: i for i, p in enumerate(st)}
        for i in range(n):
            x = st[i]
            for y in (x - 1, x + 1):
                if y < lo or y > hi:
                    continue
                nst = list(st)
                if y in occ:
                    nst[occ[y]] = x
                nst[i] = y
                t = tuple(nst)
                if t not in dist:
                    dist[t] = dist[st] + 1
                    dq.append(t)
    print(-1)


main()
