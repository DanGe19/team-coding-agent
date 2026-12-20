import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def hull(pts):
    # strict convex hull (collinear points removed), CCW order
    pts = sorted(set(pts))
    lo = []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


while True:
    R = random.choice([5, 50, 1000])
    pts = [(random.randint(-R, R), random.randint(-R, R)) for _ in range(random.randint(6, 40))]
    H = hull(pts)
    if 4 <= len(H) <= maxn:
        break
N = len(H)
Q = random.randint(1, 6)
qs = []
while len(qs) < Q:
    u = random.randrange(N)
    v = random.randrange(N)
    if u == v or (u + 1) % N == v or (v + 1) % N == u:
        continue
    qs.append((u + 1, v + 1))
print(N, Q)
for x, y in H:
    print(x, y)
for u, v in qs:
    print(u, v)
