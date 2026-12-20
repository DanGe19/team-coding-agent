import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
N = r.randint(1, max(1, maxn))
M = r.randint(1, 40)
print(N, M)
