import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
t = random.randint(1, 3)
lines = [str(t)]
for _ in range(t):
    n = random.randint(1, maxn)
    lines.append(str(n))
    for _ in range(n):
        a = random.randint(2, 10)
        b = random.randint(1, a - 1)
        lines.append(f"{a} {b}")
print("\n".join(lines))
