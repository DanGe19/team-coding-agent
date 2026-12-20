import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(1, min(maxn, 30))
K = random.randint(1, 6)
sd = random.getrandbits(60)
M = random.randint(1, N)
b = [random.randint(0, K - 1) for _ in range(M)]
V = [random.randint(0, 1) for _ in range(K)]
print(N, K, sd, M)
print(*b)
print(*V)
