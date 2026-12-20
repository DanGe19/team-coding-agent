import random
import sys

seed = int(sys.argv[1])
maxn = max(2, int(sys.argv[2]))
random.seed(seed)
n = random.randint(2, maxn)
m = random.randint(1, maxn)
p = list(range(1, n + 1))
random.shuffle(p)
print(n, m)
print(*p)
for _ in range(m):
    l = random.randint(1, n - 1)
    r = random.randint(l + 1, n)
    print(l, r)
