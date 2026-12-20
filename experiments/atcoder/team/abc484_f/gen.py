import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(1, max(1, maxn))
q = r.randint(1, max(1, maxn))
vals = [-1, -1, 1, 2, -2, 3, -3, 5]
A = [r.choice(vals) for _ in range(n)]
print(n, q)
print(*A)
for _ in range(q):
    if r.random() < 0.4:
        i = r.randint(1, n)
        x = r.choice([-1, 1, 2, -2, 3, -3, 5])
        print(1, i, x)
    else:
        l = r.randint(1, n)
        rr = r.randint(l, n)
        print(2, l, rr)
