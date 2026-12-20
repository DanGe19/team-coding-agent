import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(2, maxn)
R = rng.choice([5, 100, 1000000000])
A = [rng.randint(1, R) for _ in range(n)]
print(n)
print(*A)
