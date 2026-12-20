import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(2, max(2, min(maxn, 6)))
T = r.randint(1, 2)
print(T)
for _ in range(T):
    k = r.randint(1, n // 2)
    print(n, k)
