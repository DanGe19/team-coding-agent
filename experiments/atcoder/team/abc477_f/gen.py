import random
import sys

seed = int(sys.argv[1])
maxn = max(1, int(sys.argv[2]))
random.seed(seed)
n = random.randint(1, min(maxn, 6))
m = random.randint(1, min(maxn, 6))
q = random.randint(1, 6)
print(n, m, q)
for _ in range(n):
    l = random.randint(1, m)
    r = random.randint(l, m)
    print(l, r)
for _ in range(q):
    a = random.randint(1, n)
    b = random.randint(a, n)
    c = random.randint(1, m)
    d = random.randint(c, m)
    print(a, b, c, d)
