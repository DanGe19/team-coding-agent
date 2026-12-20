import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    k = int(data[1])
    MOD = 998244353
    A = [int(x) % MOD for x in data[2:2 + n]]
    s1 = sum(A) % MOD
    s2 = 0
    for x in A:
        s2 += x * x
    s2 %= MOD
    fact = [1] * (n + 1)
    for i in range(1, n + 1):
        fact[i] = fact[i - 1] * i % MOD
    inv = [1] * (n + 1)
    inv[n] = pow(fact[n], MOD - 2, MOD)
    for i in range(n, 0, -1):
        inv[i - 1] = inv[i] * i % MOD

    def comb(a, b):
        if b < 0 or a < 0 or b > a:
            return 0
        return fact[a] * inv[b] % MOD * inv[a - b] % MOD

    # answer = S2 * C(N-1,K-1) + (S1^2 - S2) * C(N-2,K-2)
    ans = (s2 * comb(n - 1, k - 1) + (s1 * s1 - s2) * comb(n - 2, k - 2)) % MOD
    print(ans)


main()
