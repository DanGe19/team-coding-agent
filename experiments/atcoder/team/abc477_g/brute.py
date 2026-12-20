import sys
from collections import Counter, deque


def main():
    data = sys.stdin.read().split()
    n, q = int(data[0]), int(data[1])
    pos = 2
    x = [0] + [int(v) for v in data[pos:pos + n]]
    pos += n
    adj = [[] for _ in range(n + 1)]
    for _ in range(n - 1):
        u, v = int(data[pos]), int(data[pos + 1])
        pos += 2
        adj[u].append(v)
        adj[v].append(u)
    out = []
    for _ in range(q):
        s, t, a, b = (int(v) for v in data[pos:pos + 4])
        pos += 4
        par = [0] * (n + 1)
        seen = [False] * (n + 1)
        seen[s] = True
        dq = deque([s])
        while dq:
            u = dq.popleft()
            for v in adj[u]:
                if not seen[v]:
                    seen[v] = True
                    par[v] = u
                    dq.append(v)
        path = []
        cur = t
        while cur != s:
            path.append(cur)
            cur = par[cur]
        path.append(s)
        cnt = Counter(x[v] for v in path)
        out.append(str(sum(1 for y, c in cnt.items() if a <= c <= b)))
    print("\n".join(out))


main()
