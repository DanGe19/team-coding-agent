import sys
from fractions import Fraction

# Condition <=> all points P_i = (A_i+c_i, B_i+d_i) lie on one line through the
# origin (zero vector allowed). Cost of point i = L1 distance from (A_i,B_i)
# to that line. Lines are parametrised by direction d with ||d||_inf = 1:
#   d = (1, s) or d = (s, 1) with |s| <= 1.
# The sum is convex piecewise linear in s, so the minimum is at s = +-1 or at a
# breakpoint inside [-1, 1]. Distances are computed directly by minimising the
# L1 distance over the line parameter t (breakpoints t = a/p and t = b/q).


def dist_to_line(a, b, p, q):
    # min over real t of |a - t p| + |b - t q| for direction (p,q) != (0,0)
    best = None
    cands = []
    if p != 0:
        cands.append(Fraction(a, 1) / p)
    if q != 0:
        cands.append(Fraction(b, 1) / q)
    for t in cands:
        v = abs(a - t * p) + abs(b - t * q)
        if best is None or v < best:
            best = v
    return best


def total(A, B, p, q):
    return sum(dist_to_line(a, b, p, q) for a, b in zip(A, B))


def main():
    d = sys.stdin.read().split()
    n = int(d[0])
    A = list(map(int, d[1:1 + n]))
    B = list(map(int, d[1 + n:1 + 2 * n]))
    cands = {Fraction(1), Fraction(-1)}
    for a, b in zip(A, B):
        if a != 0:
            s = Fraction(b, a)
            if -1 <= s <= 1:
                cands.add(s)
        if b != 0:
            s = Fraction(a, b)
            if -1 <= s <= 1:
                cands.add(s)
    best = None
    for s in cands:
        for (p, q) in ((Fraction(1), s), (s, Fraction(1))):
            v = total(A, B, p, q)
            if best is None or v < best:
                best = v
    print(best.numerator, best.denominator)


main()
