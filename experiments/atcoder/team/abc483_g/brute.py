import sys
from itertools import permutations

MOD = 998244353


def main():
    data = sys.stdin.read().split()
    T = int(data[0])
    p = 1
    out = []
    for _ in range(T):
        N = int(data[p]); K = int(data[p + 1]); p += 2
        perms = list(permutations(range(1, N + 1)))
        # P[i] = rank of person i in contest A (1-based), Q[i] = rank in contest B
        total = 0
        for P in perms:
            for Q in perms:
                # Method 1: K best in A, then K best in B among the rest
                S1 = set(i for i in range(N) if P[i] <= K)
                rest1 = [i for i in range(N) if i not in S1]
                rest1.sort(key=lambda i: Q[i])
                C1 = S1 | set(rest1[:K])
                # Method 2: K best in B, then K best in A among the rest
                S2 = set(i for i in range(N) if Q[i] <= K)
                rest2 = [i for i in range(N) if i not in S2]
                rest2.sort(key=lambda i: P[i])
                C2 = S2 | set(rest2[:K])
                total += len(C1 - C2)
        out.append(str(total % MOD))
    print("\n".join(out))


main()
