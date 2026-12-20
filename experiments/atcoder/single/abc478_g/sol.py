import sys
from fractions import Fraction


# Brute force: build all points Q_{ij} = (q*P_i + p*P_j) / (p+q) for i<j, take the
# convex hull with exact integer arithmetic (coordinates scaled by p+q), then the
# shoelace formula. This is O(N^2 log N) and only suitable for small N.


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def convex_hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts
    lower = []
    for p_ in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p_) <= 0:
            lower.pop()
        lower.append(p_)
    upper = []
    for p_ in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p_) <= 0:
            upper.pop()
        upper.append(p_)
    return lower[:-1] + upper[:-1]


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); p = int(data[1]); q = int(data[2])
    X = []
    Y = []
    idx = 3
    for _ in range(n):
        X.append(int(data[idx])); Y.append(int(data[idx + 1])); idx += 2
    pts = []
    for i in range(n):
        for j in range(i + 1, n):
            pts.append((q * X[i] + p * X[j], q * Y[i] + p * Y[j]))
    if n == 1:
        pts = [(X[0] * (p + q), Y[0] * (p + q))]
    hull = convex_hull(pts)
    m = len(hull)
    s2 = 0
    for k in range(m):
        x1, y1 = hull[k]
        x2, y2 = hull[(k + 1) % m]
        s2 += x1 * y2 - x2 * y1
    s2 = abs(s2)
    area = Fraction(s2, 2 * (p + q) ** 2)
    sys.stdout.write(f"{area.numerator} {area.denominator}\n")


main()
