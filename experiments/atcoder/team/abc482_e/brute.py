import sys
from collections import deque


def main():
    data = sys.stdin.read().split()
    idx = 0
    n = int(data[idx]); idx += 1
    adj = [[] for _ in range(n + 1)]
    for _ in range(n - 1):
        u = int(data[idx]); v = int(data[idx + 1]); idx += 2
        adj[u].append(v)
        adj[v].append(u)
    C = [0] + [int(data[idx + i]) for i in range(n)]

    def bfs(s):
        d = [-1] * (n + 1)
        d[s] = 0
        q = deque([s])
        while q:
            x = q.popleft()
            for y in adj[x]:
                if d[y] < 0:
                    d[y] = d[x] + 1
                    q.append(y)
        return d

    dist = [None] * (n + 1)
    for s in range(1, n + 1):
        dist[s] = bfs(s)
    D = max(dist[s][t] for s in range(1, n + 1) for t in range(1, n + 1))
    ans = 0
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if C[u] == C[v] and dist[u][v] == D:
                ans += 1
    print(ans)


main()
