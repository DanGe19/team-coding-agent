import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
T = r.randint(1, 3)
print(T)
for _ in range(T):
    n = r.randint(2, max(2, min(maxn, 8)))
    pairs = [(u, v) for u in range(1, n + 1) for v in range(u + 1, n + 1)]
    r.shuffle(pairs)
    m = r.randint(1, min(len(pairs), 12))
    E = sorted(pairs[:m])
    A = [r.randint(1, n - 1) for _ in range(n)]
    print(n, m)
    print(*A)
    for u, v in E:
        print(u, v)
