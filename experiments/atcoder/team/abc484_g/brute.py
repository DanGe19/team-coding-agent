import sys
from itertools import product

MOD = 998244353

S, X, Y = sys.stdin.read().split()
n = len(S)

# All patterns T of length n obtainable from some valid t (no "y y" adjacent).
pats = set()


def rec(cur, length, last_y):
    if length == n:
        pats.add(cur)
        return
    if length + len(X) <= n:
        rec(cur + X, length + len(X), False)
    if (not last_y) and length + len(Y) <= n:
        rec(cur + Y, length + len(Y), True)


rec("", 0, False)


def match(P, G):
    # P may contain '?', G is a binary string of the same length
    for a, b in zip(P, G):
        if a != "?" and a != b:
            return False
    return True


cnt = 0
# enumerate every binary string G that is a replacement of S
for bits in product("01", repeat=n):
    G = "".join(bits)
    if not match(S, G):
        continue
    if any(match(P, G) for P in pats):
        cnt += 1
print(cnt % MOD)
