import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(1, min(maxn, 30))
A = []
for _ in range(N):
    if random.random() < 0.3:
        A.append(random.randint(0, N))
    else:
        A.append(random.randint(0, min(N, 3)))
print(N)
print(*A)
