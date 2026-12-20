import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
n = random.randint(1, maxn)
a = [random.randint(1, 8) for _ in range(n)]
print(n)
print(*a)
