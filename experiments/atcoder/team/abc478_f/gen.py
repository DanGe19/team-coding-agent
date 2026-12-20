import random
import sys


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


seed = int(sys.argv[1])
maxn = max(1, int(sys.argv[2]))
random.seed(seed)
n = random.randint(1, min(maxn, 6))
if n >= 2 and random.random() < 0.7:
    # a permutation produced by a random tree, so the answer is at least 1
    seq = [random.randint(1, n) for _ in range(n - 2)]
    q = f_of(tree_from_prufer(seq, n), n)
else:
    q = [1] + random.sample(range(2, n + 1), n - 1)
print(n)
print(*q)
