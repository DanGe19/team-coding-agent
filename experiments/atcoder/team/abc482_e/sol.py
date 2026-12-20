import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    adj = [[] for _ in range(n + 1)]
    p = 1
    for _ in range(n - 1):
        u = int(data[p]); v = int(data[p + 1]); p += 2
        adj[u].append(v)
        adj[v].append(u)
    C = [0] + [int(x) for x in data[p:p + n]]
    K = max(max(C), n) + 1  # colour array size (generator may exceed N; be safe)

    def bfs(s, blocked=-1):
        dist = [-1] * (n + 1)
        par = [0] * (n + 1)
        dist[s] = 0
        if blocked > 0:
            dist[blocked] = -2
        order = [s]
        for x in order:
            dx = dist[x] + 1
            for y in adj[x]:
                if dist[y] == -1:
                    dist[y] = dx
                    par[y] = x
                    order.append(y)
        return dist, par, order

    # double BFS for a diameter
    d1, _, o1 = bfs(1)
    x = o1[-1]
    d2, par, o2 = bfs(x)
    y = o2[-1]
    D = d2[y]
    # path P[0] = y ... P[D] = x
    P = [y]
    while P[-1] != x:
        P.append(par[P[-1]])

    if D % 2 == 0:
        r = D // 2
        c = P[r]
        # BFS from c, tracking the branch (neighbour of c) each vertex descends from
        br = [0] * (n + 1)
        dist2 = [-1] * (n + 1)
        dist2[c] = 0
        order2 = [c]
        for z in order2:
            dz = dist2[z] + 1
            for w in adj[z]:
                if dist2[w] == -1:
                    dist2[w] = dz
                    br[w] = w if z == c else br[z]
                    order2.append(w)
        tot = [0] * K
        perbr = {}
        M = K
        for z in order2:
            if dist2[z] == r:
                col = C[z]
                tot[col] += 1
                key = br[z] * M + col
                perbr[key] = perbr.get(key, 0) + 1
        ans = 0
        for k in tot:
            if k >= 2:
                ans += k * (k - 1) // 2
        for k in perbr.values():
            if k >= 2:
                ans -= k * (k - 1) // 2
        print(ans)
    else:
        r = (D - 1) // 2
        a = P[r]
        b = P[r + 1]
        da, _, oa = bfs(a, b)
        cntA = [0] * K
        for z in oa:
            if da[z] == r:
                cntA[C[z]] += 1
        db, _, ob = bfs(b, a)
        cntB = [0] * K
        for z in ob:
            if db[z] == r:
                cntB[C[z]] += 1
        ans = 0
        for col in range(K):
            if cntA[col] and cntB[col]:
                ans += cntA[col] * cntB[col]
        print(ans)


main()
