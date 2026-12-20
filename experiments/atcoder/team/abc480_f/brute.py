import sys

# Reduction used (standard for this problem):
# Let T = S/M. Cutting cakes so that the pieces fit into M bins of size T is
# the same as choosing a partition of the cakes into groups whose sums are
# positive multiples of T (a group with sum k*T gets k bins). With c groups
# the answer is M - c, since a group with n_g cakes and k_g bins needs at
# least n_g + k_g - 1 pieces-assignments and each cut adds one piece.
# The maximum c is found by subset DP over all 2^N masks.


def main():
    d = sys.stdin.read().split()
    n, m = int(d[0]), int(d[1])
    A = list(map(int, d[2:2 + n]))
    S = sum(A)
    T = S // m
    full = (1 << n) - 1
    sums = [0] * (1 << n)
    for mask in range(1, 1 << n):
        low = mask & -mask
        i = low.bit_length() - 1
        sums[mask] = sums[mask ^ low] + A[i]
    NEG = -10 ** 9
    best = [NEG] * (1 << n)
    best[0] = 0
    for mask in range(1, 1 << n):
        low = mask & -mask
        rest = mask ^ low
        sub = rest
        bv = NEG
        while True:
            s = sub | low
            if sums[s] % T == 0 and best[mask ^ s] > NEG:
                v = best[mask ^ s] + 1
                if v > bv:
                    bv = v
            if sub == 0:
                break
            sub = (sub - 1) & rest
        best[mask] = bv
    c = best[full]
    print(m - c)


main()
