import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    adj = [[] for _ in range(n + 1)]
    idx = 1
    for i in range(1, n):
        a = int(data[idx])
        b = int(data[idx + 1])
        idx += 2
        adj[a].append((b, i))
        adj[b].append((a, i))

    # iterative DFS preorder: every subtree is a contiguous block of `order`
    parent = [0] * (n + 1)
    pedge = [0] * (n + 1)
    visited = [False] * (n + 1)
    order = []
    stack = [1]
    visited[1] = True
    while stack:
        u = stack.pop()
        order.append(u)
        for v, e in adj[u]:
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                pedge[v] = e
                stack.append(v)

    tin = [0] * (n + 1)
    for pos, u in enumerate(order):
        tin[u] = pos
    sz = [1] * (n + 1)
    for u in reversed(order):
        if u != 1:
            sz[parent[u]] += sz[u]

    base = 0
    diff = [0] * (n + 1)
    for v in range(2, n + 1):
        s = sz[v]
        e = pedge[v]
        l = tin[v]
        r = l + s  # exclusive
        if 2 * s > n:
            # larger component is subtree of v
            diff[l] += e
            diff[r] -= e
        else:
            # larger component is everything outside subtree of v
            base += e
            diff[l] -= e
            diff[r] += e

    pref = [0] * n
    run = 0
    for p in range(n):
        run += diff[p]
        pref[p] = run

    out = [base + pref[tin[v]] for v in range(1, n + 1)]
    sys.stdout.write(" ".join(map(str, out)) + "\n")


main()
