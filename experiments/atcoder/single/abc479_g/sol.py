import sys
from math import gcd


def best_for_family(X, Y):
    """Minimise sum_i |Y_i - s * X_i| over s in [-1, 1] (exact).

    Returns (num, den) with value = num / den.
    """
    n = len(X)
    items = []  # (ratio as float, weight, P, Q) for X_i != 0, ratio = Y_i / X_i
    W = 0
    for i in range(n):
        x = X[i]
        if x != 0:
            y = Y[i]
            w = abs(x)
            if x < 0:
                p, q = -y, -x
            else:
                p, q = y, x
            items.append((p / q, w, p, q))
            W += w
    # slope candidate: weighted median of ratios (unconstrained minimiser)
    P, Q = 0, 1
    if items:
        items.sort(key=lambda t: t[0])
        cum = 0
        for _, w, p, q in items:
            cum += w
            if 2 * cum >= W:
                P, Q = p, q
                break
        # clamp to [-1, 1]
        if P > Q:
            P, Q = 1, 1
        elif P < -Q:
            P, Q = -1, 1
    num = 0
    for i in range(n):
        num += abs(Y[i] * Q - P * X[i])
    return num, Q


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [int(x) for x in data[1:1 + n]]
    B = [int(x) for x in data[1 + n:1 + 2 * n]]

    # Reduction: a line through the origin with slope s; each point's best L1 cost
    # is |B - sA| * min(1, 1/|s|). Hence the answer is the minimum of
    #   sum |B_i - s A_i| over |s| <= 1, and sum |A_i - t B_i| over |t| <= 1.
    n1, d1 = best_for_family(A, B)
    n2, d2 = best_for_family(B, A)
    if n1 * d2 <= n2 * d1:
        num, den = n1, d1
    else:
        num, den = n2, d2
    g = gcd(num, den)
    num //= g
    den //= g
    print(num, den)


main()
