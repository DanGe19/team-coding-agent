import sys
from collections import deque


def max_matching(n, adj):
    """Edmonds' blossom algorithm (general graph), greedy start, returns match array."""
    match = [-1] * n
    # greedy initialisation
    for v in range(n):
        if match[v] == -1:
            for to in adj[v]:
                if match[to] == -1:
                    match[v] = to
                    match[to] = v
                    break

    def lca(a, b, base, match, par):
        used = [False] * n
        while True:
            a = base[a]
            used[a] = True
            if match[a] == -1:
                break
            a = par[match[a]]
        while True:
            b = base[b]
            if used[b]:
                return b
            b = par[match[b]]

    def mark_path(v, b, children, base, par, blossom):
        while base[v] != b:
            blossom[base[v]] = blossom[base[match[v]]] = True
            par[v] = children
            children = match[v]
            v = par[match[v]]

    def find_path(root):
        used = [False] * n
        par = [-1] * n
        base = list(range(n))
        used[root] = True
        q = deque([root])
        while q:
            v = q.popleft()
            for to in adj[v]:
                if base[v] == base[to] or match[v] == to:
                    continue
                if to == root or (match[to] != -1 and par[match[to]] != -1):
                    cb = lca(v, to, base, match, par)
                    blossom = [False] * n
                    mark_path(v, cb, to, base, par, blossom)
                    mark_path(to, cb, v, base, par, blossom)
                    for i in range(n):
                        if blossom[base[i]]:
                            base[i] = cb
                            if not used[i]:
                                used[i] = True
                                q.append(i)
                elif par[to] == -1:
                    par[to] = v
                    if match[to] == -1:
                        return to, par
                    used[match[to]] = True
                    q.append(match[to])
        return -1, par

    for v in range(n):
        if match[v] == -1 and adj[v]:
            end, par = find_path(v)
            while end != -1:
                pv = par[end]
                ppv = match[pv]
                match[end] = pv
                match[pv] = end
                end = ppv
    return match


def solve_case(n, m, A, edges):
    # Tutte-style gadget: copies of each vertex, two nodes per edge.
    copy_start = [0] * (n + 1)
    tot = 0
    for v in range(1, n + 1):
        copy_start[v] = tot
        tot += A[v]
    N = tot + 2 * m
    adj = [[] for _ in range(N)]

    def link(a, b):
        adj[a].append(b)
        adj[b].append(a)

    for j, (u, v) in enumerate(edges):
        a = tot + 2 * j
        b = a + 1
        link(a, b)
        for t in range(A[u]):
            link(a, copy_start[u] + t)
        for t in range(A[v]):
            link(b, copy_start[v] + t)
    match = max_matching(N, adj)
    cnt = sum(1 for x in range(N) if match[x] != -1) // 2
    return cnt - m


def main():
    data = sys.stdin.read().split()
    p = 0
    T = int(data[p]); p += 1
    out = []
    for _ in range(T):
        n = int(data[p]); m = int(data[p + 1]); p += 2
        A = [0] + [int(x) for x in data[p:p + n]]
        p += n
        edges = []
        for _ in range(m):
            edges.append((int(data[p]), int(data[p + 1])))
            p += 2
        out.append(str(solve_case(n, m, A, edges)))
    print("\n".join(out))


main()
