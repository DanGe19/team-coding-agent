import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(1, max(1, maxn))
L = r.randint(-20, 20)
R = r.randint(L, 20)
print(n, L, R)
print(*[r.randint(-10, 10) for _ in range(n)])
