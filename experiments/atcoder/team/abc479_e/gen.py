import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randrange(3, maxn + 1)
if n % 2 == 0:
    n -= 1
perm = list(range(1, n + 1))
rng.shuffle(perm)
edges = []
for i in range(1, n):
    p = rng.randrange(0, i)
    a, b = perm[i], perm[p]
    if a > b:
        a, b = b, a
    edges.append((a, b))
rng.shuffle(edges)
print(n)
for a, b in edges:
    print(a, b)
