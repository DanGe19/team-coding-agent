import sys
from collections import deque

MOD = 998244353


def main():
    data = sys.stdin.buffer.read().split()
    n, m = int(data[0]), int(data[1])
    out_adj = [[] for _ in range(n + 1)]
    pos = 2
    for _ in range(m):
        a = int(data[pos])
        b = int(data[pos + 1])
        c = int(data[pos + 2])
        pos += 3
        out_adj[a].append((b, c))

    # The shortest walk to v is the one with fewest edges (fewer digits = smaller number),
    # so only shortest paths matter. Among them, choose the lexicographically smallest
    # digit string, processed layer by layer with ranks.
    dist = [-1] * (n + 1)
    dist[1] = 0
    layers = [[1]]
    dq = deque([1])
    while dq:
        u = dq.popleft()
        for v, _ in out_adj[u]:
            if dist[v] < 0:
                dist[v] = dist[u] + 1
                dq.append(v)
    maxd = max(d for d in dist[1:] if d >= 0)
    layers = [[] for _ in range(maxd + 1)]
    for v in range(1, n + 1):
        if dist[v] >= 0:
            layers[dist[v]].append(v)

    INF = 1 << 62
    rank = [0] * (n + 1)
    val = [0] * (n + 1)  # value of the minimal string, mod MOD
    rank[1] = 0
    val[1] = 0
    for k in range(maxd):
        best = {}
        arg = {}
        for u in layers[k]:
            ru = rank[u]
            vu = val[u]
            for v, c in out_adj[u]:
                if dist[v] == k + 1:
                    key = ru * 10 + c
                    cur = best.get(v)
                    if cur is None or key < cur:
                        best[v] = key
                        arg[v] = (u, c)
        nxt = layers[k + 1]
        nxt_sorted = sorted(nxt, key=lambda v: best[v])
        r = -1
        prev = None
        for v in nxt_sorted:
            key = best[v]
            if key != prev:
                r += 1
                prev = key
            rank[v] = r
            u, c = arg[v]
            val[v] = (val[u] * 10 + c) % MOD

    sys.stdout.write("\n".join(str(val[v]) for v in range(2, n + 1)) + "\n")


main()
