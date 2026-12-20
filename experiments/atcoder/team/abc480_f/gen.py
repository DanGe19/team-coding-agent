import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(1, maxn)
m = rng.randint(1, 6)
A = [rng.randint(1, 20) for _ in range(n)]
S = sum(A)
A[-1] += (m - S % m) % m
print(n, m)
print(*A)
