import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(2, max(2, maxn))
perm = list(range(1, n + 1))
r.shuffle(perm)
edges = []
for i in range(2, n + 1):
    p = r.randint(1, i - 1)
    edges.append((perm[i - 1], perm[p - 1]))
out = [str(n)]
for u, v in edges:
    if r.random() < 0.5:
        u, v = v, u
    out.append(f"{u} {v}")
k = r.randint(1, 3)
cols = [r.randint(1, k) for _ in range(n)]
out.append(" ".join(map(str, cols)))
print("\n".join(out))
