import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(2, maxn)
m = n - 1 + rng.randint(0, 3)
# relabel vertices 2..n randomly, vertex 1 stays the source
labels = list(range(2, n + 1))
rng.shuffle(labels)
lab = [0, 1] + labels  # lab[i] = label of tree node i (i from 1)
edges = []
for v in range(2, n + 1):
    par = rng.randrange(1, v)
    edges.append((lab[par], lab[v], rng.randint(1, 9)))
while len(edges) < m:
    a = rng.randint(1, n)
    b = rng.randint(1, n)
    edges.append((a, b, rng.randint(1, 9)))
rng.shuffle(edges)
print(n, m)
for a, b, c in edges:
    print(a, b, c)
