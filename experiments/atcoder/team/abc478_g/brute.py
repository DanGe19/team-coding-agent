import sys
from fractions import Fraction


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts
    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def main():
    data = sys.stdin.read().split()
    n, p, q = int(data[0]), int(data[1]), int(data[2])
    pts_in = []
    pos = 3
    for _ in range(n):
        pts_in.append((int(data[pos]), int(data[pos + 1])))
        pos += 2
    # internal division point of P_i P_j in ratio p:q
    divs = []
    for i in range(n):
        for j in range(i + 1, n):
            xi, yi = pts_in[i]
            xj, yj = pts_in[j]
            divs.append((Fraction(q * xi + p * xj, p + q), Fraction(q * yi + p * yj, p + q)))
    h = hull(divs)
    area = Fraction(0)
    m = len(h)
    if m >= 3:
        s = Fraction(0)
        for k in range(m):
            x1, y1 = h[k]
            x2, y2 = h[(k + 1) % m]
            s += x1 * y2 - x2 * y1
        area = abs(s) / 2
    print(area.numerator, area.denominator)


main()
