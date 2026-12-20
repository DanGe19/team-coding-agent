import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
r = random.Random(seed)
n = r.randint(1, max(1, min(maxn, 8)))
S = "".join(r.choice("01?") for _ in range(n))
lx = r.randint(1, 3)
ly = r.randint(1, 3)
X = "".join(r.choice("01?") for _ in range(lx))
Y = "".join(r.choice("01?") for _ in range(ly))
print(S)
print(X)
print(Y)
