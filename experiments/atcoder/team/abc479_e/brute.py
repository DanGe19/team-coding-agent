import sys
from collections import deque


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    edges = []
    adj = [[] for _ in range(n + 1)]
    for i in range(n - 1):
        a = int(data[1 + 2 * i])
        b = int(data[2 + 2 * i])
        edges.append((a, b))
        adj[a].append((b, i))
        adj[b].append((a, i))
    x = [0] * (n + 1)
    for i in range(n - 1):
        a, _ = edges[i]
        # component containing a after removing edge i (edge index i, 0-based)
        seen = [False] * (n + 1)
        seen[a] = True
        comp = [a]
        dq = deque([a])
        while dq:
            u = dq.popleft()
            for v, e in adj[u]:
                if e == i or seen[v]:
                    continue
                seen[v] = True
                comp.append(v)
                dq.append(v)
        if 2 * len(comp) > n:
            target = comp
        else:
            target = [v for v in range(1, n + 1) if not seen[v]]
        for v in target:
            x[v] += i + 1
    print(' '.join(str(x[v]) for v in range(1, n + 1)))


main()
