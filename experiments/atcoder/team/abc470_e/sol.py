import sys
import numpy as np


def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    L = int(data[1])
    S = sum(int(x) for x in data[2:2 + N])
    # F[p, s, l]: expected number of matched pairs with p fully hidden values,
    # s values with one card revealed (partner hidden), life l.
    F = np.zeros((N + 1, N + 3, L + 1))
    ind = (np.arange(L + 1) >= 2).astype(np.float64)

    def shift(a):
        sh = np.zeros_like(a)
        sh[1:] = a[:-1]
        return sh

    for p in range(N + 1):
        for s in range(N + 1 - p):
            if p == 0 and s == 0:
                continue
            U = 2 * p + s
            res = np.zeros(L + 1)
            if s > 0:
                res += (s / U) * (1.0 + F[p, s - 1, :])
            if p > 0:
                inner = np.zeros(L + 1)
                if U >= 3:
                    part = np.zeros(L + 1)
                    if s > 0:
                        part += (s / (U - 2)) * (ind + shift(F[p - 1, s, :]))
                    if p >= 2:
                        part += ((2 * p - 2) / (U - 2)) * shift(F[p - 2, s + 2, :])
                    inner = ((U - 2) / (U - 1)) * part
                res += (2 * p / U) * ((1.0 / (U - 1)) * (1.0 + F[p - 1, s, :]) + inner)
            res[0] = 0.0
            F[p, s, :] = res
    ans = S * F[N, 0, L] / N
    print("%.10f" % ans)


main()
