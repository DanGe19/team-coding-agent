import sys
from fractions import Fraction


def main():
    d = sys.stdin.read().split()
    N = int(d[0])
    Q = int(d[1])
    p = 2
    P = []
    for _ in range(N):
        P.append((int(d[p]), int(d[p + 1])))
        p += 2
    out = []
    for _ in range(Q):
        u = int(d[p]) - 1
        v = int(d[p + 1]) - 1
        p += 2
        # the part to the right of u->v is the chain u, u+1, ..., v (CCW order)
        idx = [u]
        k = u
        while k != v:
            k = (k + 1) % N
            idx.append(k)
        pts = [P[i] for i in idx]
        m = len(pts)
        A2 = 0
        Cx = 0
        Cy = 0
        for i in range(m):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % m]
            cr = x0 * y1 - x1 * y0
            A2 += cr
            Cx += (x0 + x1) * cr
            Cy += (y0 + y1) * cr
        cx = Fraction(Cx, 3 * A2)
        cy = Fraction(Cy, 3 * A2)
        out.append("%.15f %.15f" % (float(cx), float(cy)))
    print("\n".join(out))


main()
