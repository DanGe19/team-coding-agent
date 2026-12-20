import sys
from collections import deque


def main():
    data = sys.stdin.read().split()
    H = int(data[0])
    W = int(data[1])
    grid = data[2:2 + H]
    # Key fact: a set F of initially non-# cells can be flooded exactly when F is closed under
    # moves left, right and down through non-# cells. The answer is
    #   (#plus) - (max flow) in the network: S -> '-' cells (cap 1), '+' cells -> T (cap 1),
    #   cell -> left/right/down non-# neighbour (infinite cap).
    N = H * W
    S = N
    T = N + 1
    V = N + 2
    INF = 10 ** 9
    to = []
    cap = []
    g = [[] for _ in range(V)]

    def add(u, v, c):
        g[u].append(len(to))
        to.append(v)
        cap.append(c)
        g[v].append(len(to))
        to.append(u)
        cap.append(0)

    plus = 0
    for i in range(H):
        row = grid[i]
        for j in range(W):
            ch = row[j]
            if ch == '#':
                continue
            x = i * W + j
            if ch == '+':
                plus += 1
                add(x, T, 1)
            else:
                add(S, x, 1)
            if j > 0 and grid[i][j - 1] != '#':
                add(x, x - 1, INF)
            if j + 1 < W and grid[i][j + 1] != '#':
                add(x, x + 1, INF)
            if i + 1 < H and grid[i + 1][j] != '#':
                add(x, x + W, INF)

    flow = 0
    while True:
        pe = [-1] * V
        seen = [False] * V
        seen[S] = True
        dq = deque([S])
        while dq and not seen[T]:
            u = dq.popleft()
            for e in g[u]:
                if cap[e] > 0:
                    v = to[e]
                    if not seen[v]:
                        seen[v] = True
                        pe[v] = e
                        dq.append(v)
        if not seen[T]:
            break
        # every augmenting path starts with a unit-capacity source edge
        v = T
        bott = INF
        while v != S:
            e = pe[v]
            if cap[e] < bott:
                bott = cap[e]
            v = to[e ^ 1]
        v = T
        while v != S:
            e = pe[v]
            cap[e] -= bott
            cap[e ^ 1] += bott
            v = to[e ^ 1]
        flow += bott
    sys.stdout.write(str(plus - flow) + "\n")


main()
