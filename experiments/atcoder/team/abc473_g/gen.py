import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
n = random.randint(1, maxn)
k = random.randint(n, 2 * n + 1)
print(n, k)
