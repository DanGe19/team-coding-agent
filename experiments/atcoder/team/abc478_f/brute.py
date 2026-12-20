import itertools
import sys

MOD = 998244353


def tree_from_prufer(seq, n):
    deg = [1] * (n + 1)
    for x in seq:
        deg[x] += 1
    adj = [[] for _ in range(n + 1)]

    def add(u, v):
        adj[u].append(v)
        adj[v].append(u)

    for x in seq:
        for leaf in range(1, n + 1):
            if deg[leaf] == 1:
                add(leaf, x)
                deg[leaf] -= 1
                deg[x] -= 1
                break
    rest = [i for i in range(1, n + 1) if deg[i] == 1]
    add(rest[0], rest[1])
    return adj


def f_of(adj, n):
    in_p = [False] * (n + 1)
    s = {1}
    p = []
    for _ in range(n):
        x = min(s)
        s.discard(x)
        p.append(x)
        in_p[x] = True
        for v in adj[x]:
            if not in_p[v]:
                s.add(v)
    return p


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    q = [int(x) for x in data[1:1 + n]]
    if n == 1:
        print(1 if q == [1] else 0)
        return
    cnt = 0
    # every labelled tree on n vertices corresponds to one Pruefer sequence
    for seq in itertools.product(range(1, n + 1), repeat=n - 2):
        adj = tree_from_prufer(seq, n)
        if f_of(adj, n) == q:
            cnt += 1
    print(cnt % MOD)


main()
