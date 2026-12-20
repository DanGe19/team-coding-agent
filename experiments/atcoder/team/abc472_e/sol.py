import sys
from collections import deque


def main():
    data = sys.stdin.buffer.read().split()
    p = 0
    T = int(data[p])
    p += 1
    out = []
    for _ in range(T):
        n = int(data[p])
        m = int(data[p + 1])
        p += 2
        ea = [0] * m
        eb = [0] * m
        adj = [[] for _ in range(n + 1)]
        for i in range(m):
            a = int(data[p])
            b = int(data[p + 1])
            p += 2
            ea[i] = a
            eb[i] = b
            adj[a].append(b)
            adj[b].append(a)
        parent = [0] * (n + 1)
        depth = [-1] * (n + 1)
        depth[1] = 0
        dq = deque([1])
        while dq:
            u = dq.popleft()
            du = depth[u] + 1
            for w in adj[u]:
                if depth[w] < 0:
                    depth[w] = du
                    parent[w] = u
                    dq.append(w)
        found = -1
        for i in range(m):
            if (depth[ea[i]] - depth[eb[i]]) % 2 == 0:
                found = i
                break
        if found < 0:
            out.append("-1")
            continue
        a = ea[found]
        b = eb[found]
        P = []
        Q = []
        while a != b:
            if depth[a] >= depth[b]:
                P.append(a)
                a = parent[a]
            else:
                Q.append(b)
                b = parent[b]
        cyc = P + [a] + Q[::-1]
        out.append(str(len(cyc)))
        out.append(" ".join(map(str, cyc)))
    sys.stdout.write("\n".join(out) + "\n")


main()
