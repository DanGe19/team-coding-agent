import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(2, max(2, maxn))
m = r.randint(2, 6)
k = r.randint(1, 3)
alpha = "abc"[:k]
print(n, m)
for _ in range(n):
    print("".join(r.choice(alpha) for _ in range(m)))
