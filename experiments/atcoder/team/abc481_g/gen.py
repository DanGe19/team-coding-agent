import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(1, maxn)
R = rng.choice([10, 1000, 998244352])
pairs = []
for _ in range(n):
    x, y = rng.sample(range(1, R + 1), 2)
    pairs.append((min(x, y), max(x, y)))
print(n)
for a, b in pairs:
    print(a, b)
