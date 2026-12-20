import sys

MOD = 998244353

# Each of the 2^N outcomes has probability 1/2^N, so 2^N * f(k) equals the sum
# over all outcomes of the k-th smallest value. Enumerate all outcomes.


def main():
    d = sys.stdin.read().split()
    n = int(d[0])
    A = [int(d[1 + 2 * i]) for i in range(n)]
    B = [int(d[2 + 2 * i]) for i in range(n)]
    tot = [0] * (n + 1)
    for mask in range(1 << n):
        vals = [B[i] if (mask >> i) & 1 else A[i] for i in range(n)]
        vals.sort()
        for k in range(n):
            tot[k + 1] += vals[k]
    print('\n'.join(str(tot[k] % MOD) for k in range(1, n + 1)))


main()
