import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
H = random.randint(1, min(maxn, 4))
W = random.randint(1, min(maxn, 4))
print(H, W)
for _ in range(H):
    print(''.join(random.choice('+-#') for _ in range(W)))
