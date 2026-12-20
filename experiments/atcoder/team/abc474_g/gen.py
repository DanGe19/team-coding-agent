import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
t = random.randint(1, 3)
lines = [str(t)]
for _ in range(t):
    n = random.randint(2, maxn)
    k = random.randint(0, n * n - 1)
    lines.append(f"{n} {k}")
print("\n".join(lines))
