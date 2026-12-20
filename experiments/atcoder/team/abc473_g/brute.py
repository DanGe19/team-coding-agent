import sys
import itertools


def main():
    n, k = map(int, sys.stdin.read().split())
    # Under the optimal policy the only choice is "turn over an unseen card";
    # all unseen cards are symmetric, so simulate the forced process for every
    # permutation (uniform over N!) and count how often the total is K.
    cnt = {}
    for perm in itertools.permutations(range(1, n + 1)):
        x = 1          # next value to eat
        F = set()      # face-down cards whose value is known
        p = 0          # next unseen card (positions are symmetric)
        ops = 0
        while x <= n:
            if x in F:
                F.remove(x)
                ops += 1
                x += 1
            else:
                v = perm[p]
                p += 1
                ops += 1
                if v == x:
                    x += 1
                else:
                    F.add(v)
        cnt[ops] = cnt.get(ops, 0) + 1
    MOD = 998244353
    fact = 1
    for i in range(2, n + 1):
        fact *= i
    c = cnt.get(k, 0)
    print(c % MOD * pow(fact % MOD, MOD - 2, MOD) % MOD)


main()
