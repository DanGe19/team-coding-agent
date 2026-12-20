import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(1, min(maxn, 4))
L = random.randint(1, 3)
if random.random() < 0.5:
    A = sorted(random.sample(range(1, 11), N))
else:
    A = sorted(random.sample(range(1, 100001), N))
print(N, L)
print(*A)
