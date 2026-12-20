import sys
from collections import deque

def main():
    data = sys.stdin.buffer.read().split()
    pos = 0
    t = int(data[pos]); pos += 1
    out = []
    for _ in range(t):
        n = int(data[pos]); m = int(data[pos + 1]); pos += 2
        adj = [[] for _ in range(n + 1)]
        edges = []
        for _ in range(m):
            a = int(data[pos]); b = int(data[pos + 1]); pos += 2
            adj[a].append(b); adj[b].append(a)
            edges.append((a, b))
        depth = [-1] * (n + 1)
        par = [0] * (n + 1)
        depth[1] = 0
        dq = deque([1])
        while dq:
            u = dq.popleft()
            for w in adj[u]:
                if depth[w] < 0:
                    depth[w] = depth[u] + 1
                    par[w] = u
                    dq.append(w)
        bad = None
        for a, b in edges:
            if (depth[a] - depth[b]) % 2 == 0:
                bad = (a, b)
                break
        if bad is None:
            out.append("-1")
            continue
        u, v = bad
        pu = []  # path from u up
        pv = []
        x, y = u, v
        while depth[x] > depth[y]:
            pu.append(x); x = par[x]
        while depth[y] > depth[x]:
            pv.append(y); y = par[y]
        while x != y:
            pu.append(x); x = par[x]
            pv.append(y); y = par[y]
        cyc = pu + [x] + pv[::-1]
        out.append(str(len(cyc)))
        out.append(" ".join(map(str, cyc)))
    sys.stdout.write("\n".join(out) + "\n")

main()
