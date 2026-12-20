import sys
from collections import Counter


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    adj = [[] for _ in range(n + 1)]
    idx = 1
    for _ in range(n - 1):
        u = int(data[idx]); v = int(data[idx + 1]); idx += 2
        adj[u].append(v)
        adj[v].append(u)
    color = [0] + [int(x) for x in data[idx:idx + n]]

    def bfs(src, blocked=-1, want_branch=False):
        dist = [-1] * (n + 1)
        par = [0] * (n + 1)
        lab = [0] * (n + 1)
        dist[src] = 0
        order = [src]
        if blocked != -1:
            dist[blocked] = -2  # never enter
        for x in order:
            for y in adj[x]:
                if dist[y] == -1:
                    dist[y] = dist[x] + 1
                    par[y] = x
                    if want_branch:
                        lab[y] = y if x == src else lab[x]
                    order.append(y)
        return dist, par, lab

    d0, _, _ = bfs(1)
    a = max(range(1, n + 1), key=lambda v: d0[v])
    da, pa, _ = bfs(a)
    b = max(range(1, n + 1), key=lambda v: da[v])
    D = da[b]
    # path from b to a
    path = [b]
    while path[-1] != a:
        path.append(pa[path[-1]])

    if D % 2 == 0:
        c = path[D // 2]
        R = D // 2
        dist, _, lab = bfs(c, want_branch=True)
        total = Counter()
        within = Counter()
        for v in range(1, n + 1):
            if dist[v] == R:
                total[color[v]] += 1
                within[(lab[v], color[v])] += 1
        ans = 0
        for cnt in total.values():
            ans += cnt * (cnt - 1) // 2
        for cnt in within.values():
            ans -= cnt * (cnt - 1) // 2
        print(ans)
    else:
        R = (D - 1) // 2
        c1 = path[(D - 1) // 2]
        c2 = path[(D + 1) // 2]
        d1, _, _ = bfs(c1, blocked=c2)
        d2, _, _ = bfs(c2, blocked=c1)
        cntA = Counter()
        cntB = Counter()
        for v in range(1, n + 1):
            if d1[v] == R:
                cntA[color[v]] += 1
            if d2[v] == R:
                cntB[color[v]] += 1
        ans = 0
        for col, cnt in cntA.items():
            ans += cnt * cntB.get(col, 0)
        print(ans)


main()
