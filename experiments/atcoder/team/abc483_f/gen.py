import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(1, max(1, maxn))
print(n)
for _ in range(n):
    b = r.randint(1, 12)
    a = r.randint(0, b - 1)
    print(a, b)
q = r.randint(1, 6)
print(q)
for _ in range(q):
    print(r.randint(0, 500000))
