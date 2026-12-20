import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = n - 1
    A = [0] * m
    B = [0] * m
    deg = [0] * (n + 1)
    for i in range(m):
        a = int(data[1 + 2 * i])
        b = int(data[2 + 2 * i])
        A[i] = a
        B[i] = b
        deg[a] += 1
        deg[b] += 1
    # CSR adjacency
    start = [0] * (n + 2)
    for v in range(1, n + 1):
        start[v + 1] = start[v] + deg[v]
    pos = start[:]
    adj = [0] * (2 * m)
    for i in range(m):
        a = A[i]
        b = B[i]
        adj[pos[a]] = b
        pos[a] += 1
        adj[pos[b]] = a
        pos[b] += 1
    parent = [0] * (n + 1)
    parent[1] = -1
    order = []
    stack = [1]
    visited = [False] * (n + 1)
    visited[1] = True
    tin = [0] * (n + 1)
    # stack-based preorder: subtree of each vertex is contiguous
    t = 0
    while stack:
        u = stack.pop()
        tin[u] = t
        t += 1
        order.append(u)
        for k in range(start[u], start[u + 1]):
            w = adj[k]
            if not visited[w]:
                visited[w] = True
                parent[w] = u
                stack.append(w)
    sz = [1] * (n + 1)
    for u in reversed(order):
        p = parent[u]
        if p > 0:
            sz[p] += sz[u]
    G = 0
    diff = [0] * (n + 2)
    half2 = n  # compare 2*sz > n
    for i in range(m):
        a = A[i]
        b = B[i]
        c = a if parent[a] == b else b
        s = sz[c]
        val = i + 1
        l = tin[c]
        r = l + s
        if 2 * s > n:
            delta = val
        else:
            G += val
            delta = -val
        diff[l] += delta
        diff[r] -= delta
    # prefix over tin order
    pref = [0] * n
    run = 0
    for p in range(n):
        run += diff[p]
        pref[p] = run
    out = [str(G + pref[tin[v]]) for v in range(1, n + 1)]
    sys.stdout.write(' '.join(out) + '\n')


main()
