import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
n = random.randint(1, maxn)
s = ''.join(random.choice('AB') for _ in range(n))
q = random.randint(1, 8)
lines = [str(n), s, str(q)]
for _ in range(q):
    if random.random() < 0.4:
        lines.append(f"1 {random.randint(1, n)} {random.choice('AB')}")
    else:
        l = random.randint(1, n)
        r = random.randint(l, n)
        lines.append(f"2 {l} {r}")
print("\n".join(lines))
