import sys
import random
from math import gcd

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
T = rng.randint(1, 3)
R = rng.choice([3, 10, 1000000000])
cases = []
for _ in range(T):
    n = rng.randint(1, maxn)
    seen = set()
    pts = []
    tries = 0
    while len(pts) < n and tries < 100000:
        tries += 1
        x = rng.randint(-R, R)
        y = rng.randint(-R, R)
        if x == 0 and y == 0:
            continue
        g = gcd(abs(x), abs(y))
        kx, ky = x // g, y // g
        if kx < 0 or (kx == 0 and ky < 0):
            kx, ky = -kx, -ky
        if (kx, ky) in seen:
            continue
        seen.add((kx, ky))
        pts.append((x, y))
    cases.append(pts)
print(len(cases))
for pts in cases:
    print(len(pts))
    for x, y in pts:
        print(x, y)
