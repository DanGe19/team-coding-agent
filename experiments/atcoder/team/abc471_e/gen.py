import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(1, min(maxn, 10))
K = random.randint(1, N)
if random.random() < 0.5:
    A = [random.choice([1, 2, 3, 10**9]) for _ in range(N)]
else:
    A = [random.randint(1, 10**9) for _ in range(N)]
print(N, K)
print(*A)
