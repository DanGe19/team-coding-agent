import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
n = random.randint(1, maxn)
k = random.choice([1, 2, 3, 4, 5, 6, 7, 10, random.randint(1, 10 ** 9)])
a = [random.randrange(k) for _ in range(n)]
print(n, k)
print(*a)
