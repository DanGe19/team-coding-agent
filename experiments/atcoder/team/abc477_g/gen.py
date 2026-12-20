import random
import sys

seed = int(sys.argv[1])
maxn = max(2, int(sys.argv[2]))
random.seed(seed)
n = random.randint(2, min(maxn, 8))
x = [random.randint(1, n) for _ in range(n)]
perm = list(range(1, n + 1))
random.shuffle(perm)
edges = []
for i in range(2, n + 1):
    p = random.randint(1, i - 1)
    u, v = perm[i - 1], perm[p - 1]
    edges.append((min(u, v), max(u, v)))
random.shuffle(edges)
q = random.randint(1, 6)
print(n, q)
print(*x)
for u, v in edges:
    print(u, v)
for _ in range(q):
    s = random.randint(1, n - 1)
    t = random.randint(s + 1, n)
    a = random.randint(1, 3)
    b = random.randint(a, n)
    print(s, t, a, b)
