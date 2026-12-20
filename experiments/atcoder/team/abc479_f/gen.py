import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(1, maxn)
vals = rng.sample(range(0, 2 * n + 3), 2 * n)
S = vals[:n]
T = vals[n:]
print(n)
print(*S)
print(*T)
