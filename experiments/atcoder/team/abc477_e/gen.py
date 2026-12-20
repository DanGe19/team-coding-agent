import random
import sys

seed = int(sys.argv[1])
maxn = max(3, int(sys.argv[2]))
random.seed(seed)
n = random.randint(3, min(maxn, 8))
q = random.randint(1, 8)
a = [random.randint(1, 10 ** 9) for _ in range(n)]
b = [random.randint(1, 10 ** 9) for _ in range(n)]
print(n, q)
print(*a)
print(*b)
for _ in range(q):
    s = random.randint(1, n)
    t = random.randint(s + 1, n + 1)
    print(s, t)
