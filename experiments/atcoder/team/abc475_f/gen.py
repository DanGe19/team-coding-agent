import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
h = random.randint(1, maxn)
w = random.randint(1, maxn)
lines = [f"{h} {w}"]
for _ in range(h):
    lines.append(''.join(random.choice('.#') for _ in range(w)))
print("\n".join(lines))
