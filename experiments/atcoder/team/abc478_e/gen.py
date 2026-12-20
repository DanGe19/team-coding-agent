import random
import sys

seed = int(sys.argv[1])
maxn = max(1, int(sys.argv[2]))
random.seed(seed)
n = random.randint(1, min(maxn, 5))
q = random.randint(1, 8)
print(n, q)
for _ in range(q):
    t = random.randint(0, 1)
    u = random.randint(1, n)
    v = random.randint(1, n)
    print(t, u, v)
