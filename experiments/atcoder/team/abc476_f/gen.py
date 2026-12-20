import random
import sys

seed = int(sys.argv[1])
maxn = max(1, int(sys.argv[2]))
random.seed(seed)
n = random.randint(1, min(maxn, 6))
m = random.randint(2, 60)
a = [random.randint(1, m - 1) for _ in range(n)]
b = [random.randint(1, m - 1) for _ in range(n)]
print(n, m)
print(*a)
print(*b)
