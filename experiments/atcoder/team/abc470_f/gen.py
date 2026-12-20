import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
N = random.randint(2, max(2, min(maxn, 6)))
pairs = [(a, b) for a in range(1, N + 1) for b in range(a + 1, N + 1)]
M = random.randint(1, min(len(pairs), 8))
ps = random.sample(pairs, M)
S = ''.join(random.choice('abc') for _ in range(N))
print(N, M)
print(S)
for a, b in ps:
    print(a, b)
