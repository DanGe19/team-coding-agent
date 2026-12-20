import sys
from math import gcd


def chain_hull(pts):
    # pts: sorted, deduplicated list of (x, y); returns CCW hull without collinear points
    if len(pts) <= 2:
        return pts[:]
    lower = []
    for p in pts:
        px, py = p
        while len(lower) >= 2:
            ox, oy = lower[-2]
            ax, ay = lower[-1]
            if (ax - ox) * (py - oy) - (ay - oy) * (px - ox) <= 0:
                lower.pop()
            else:
                break
        lower.append(p)
    upper = []
    for p in reversed(pts):
        px, py = p
        while len(upper) >= 2:
            ox, oy = upper[-2]
            ax, ay = upper[-1]
            if (ax - ox) * (py - oy) - (ay - oy) * (px - ox) <= 0:
                upper.pop()
            else:
                break
        upper.append(p)
    return lower[:-1] + upper[:-1]


def rotate_start(H):
    # index of bottom-most (then left-most) vertex
    best = 0
    for i in range(1, len(H)):
        if H[i][1] < H[best][1] or (H[i][1] == H[best][1] and H[i][0] < H[best][0]):
            best = i
    return H[best:] + H[:best]


def minkowski(P, Q, out):
    # P, Q: CCW convex polygons (lists) with no collinear points; appends vertices of P+Q to out
    if len(P) == 1 and len(Q) == 1:
        out.append((P[0][0] + Q[0][0], P[0][1] + Q[0][1]))
        return
    P = rotate_start(P)
    Q = rotate_start(Q)
    P = P + [P[0], P[1 % len(P)]]
    Q = Q + [Q[0], Q[1 % len(Q)]]
    n = len(P) - 2
    m = len(Q) - 2
    i = 0
    j = 0
    while i < n or j < m:
        out.append((P[i][0] + Q[j][0], P[i][1] + Q[j][1]))
        ex = P[i + 1][0] - P[i][0]
        ey = P[i + 1][1] - P[i][1]
        fx = Q[j + 1][0] - Q[j][0]
        fy = Q[j + 1][1] - Q[j][1]
        cr = ex * fy - ey * fx
        if cr >= 0 and i < n:
            i += 1
        if cr <= 0 and j < m:
            j += 1


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    p = int(data[1])
    q = int(data[2])
    P = []
    for k in range(n):
        P.append((int(data[3 + 2 * k]), int(data[4 + 2 * k])))
    s = p + q
    cand = []
    # returns hull of P[lo..hi] (as list); records Minkowski candidates at internal nodes
    sys.setrecursionlimit(10000)

    def solve(lo, hi):
        if lo == hi:
            return [P[lo]]
        mid = (lo + hi) // 2
        HL = solve(lo, mid)
        HR = solve(mid + 1, hi)
        # cross pairs i in [lo,mid], j in [mid+1,hi]: hull = q*hull(L) + p*hull(R)
        A = [(q * x, q * y) for (x, y) in HL]
        B = [(p * x, p * y) for (x, y) in HR]
        minkowski(A, B, cand)
        return chain_hull(sorted(set(HL + HR)))

    solve(0, n - 1)
    # hull of candidates in scaled coordinates (R = s * Q)
    H = chain_hull(sorted(set(cand)))
    a2 = 0
    m = len(H)
    for k in range(m):
        x1, y1 = H[k]
        x2, y2 = H[(k + 1) % m]
        a2 += x1 * y2 - x2 * y1
    if a2 < 0:
        a2 = -a2
    den = 2 * s * s
    g = gcd(a2, den)
    print(a2 // g, den // g)


main()
