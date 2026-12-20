import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(1, min(maxn, 6))
K = random.randint(1, N)
print(N, K)
for _ in range(N):
    length = random.randint(1, 4)
    s = ''.join('0' if random.random() < 0.3 else random.choice('0123456789') for _ in range(length))
    print(s)
