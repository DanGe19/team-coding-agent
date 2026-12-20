import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
n = random.randint(1, maxn)
m = random.randint(1, n)
k = random.randint(1, 4)
t = ''.join(random.choice('ox') for _ in range(k))
s = [''.join(random.choice('ox') for _ in range(k)) for _ in range(n)]
q = random.randint(1, 5)
lines = [f"{n} {m} {k}", t] + s + [str(q)]
for _ in range(q):
    lines.append(f"{random.randint(1, n)} {random.randint(1, k)}")
print("\n".join(lines))
