import sys
from collections import deque


def main():
    inp = open(sys.argv[1]).read().split()
    out = open(sys.argv[2]).read().split()

    def fail(msg):
        print("WRONG", msg)
        sys.exit(0)

    p = 0
    T = int(inp[p])
    p += 1
    oi = 0
    for _ in range(T):
        N = int(inp[p])
        M = int(inp[p + 1])
        p += 2
        edges = []
        for _ in range(M):
            edges.append((int(inp[p]), int(inp[p + 1])))
            p += 2
        adj = [[] for _ in range(N + 1)]
        for a, b in edges:
            adj[a].append(b)
            adj[b].append(a)
        # an odd cycle exists iff some component is not bipartite
        color = [-1] * (N + 1)
        bip = True
        for s in range(1, N + 1):
            if color[s] != -1:
                continue
            color[s] = 0
            dq = deque([s])
            while dq:
                u = dq.popleft()
                for w in adj[u]:
                    if color[w] == -1:
                        color[w] = color[u] ^ 1
                        dq.append(w)
                    elif color[w] == color[u]:
                        bip = False
        if oi >= len(out):
            fail("missing output")
        t = int(out[oi])
        oi += 1
        if bip:
            if t != -1:
                fail("expected -1, graph is bipartite")
        else:
            if t == -1:
                fail("reported no odd cycle but graph is not bipartite")
            K = t
            if K < 3 or K % 2 == 0:
                fail("K must be odd and >= 3")
            vs = [int(x) for x in out[oi:oi + K]]
            oi += K
            if len(vs) < K:
                fail("cycle too short")
            if len(set(vs)) != K:
                fail("vertices not distinct")
            es = set()
            for a, b in edges:
                es.add((a, b))
                es.add((b, a))
            for i in range(K):
                if (vs[i], vs[(i + 1) % K]) not in es:
                    fail("missing edge in cycle")
    if oi != len(out):
        fail("extra output tokens")
    print("OK")


main()
