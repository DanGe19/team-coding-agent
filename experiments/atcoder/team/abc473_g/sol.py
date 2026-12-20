import sys
import numpy as np

MOD = 998244353
P30 = pow(2, 30, MOD)


def split_bal(X):
    # X = hi * 2^15 + lo with lo in [-2^14, 2^14)
    lo = ((X + 16384) & 32767) - 16384
    hi = (X - lo) >> 15
    return lo.astype(np.float64), hi.astype(np.float64)


def conv_batch(A, B):
    # Row-wise product mod MOD of int64 arrays (c, L), values in [0, MOD), L a power of two.
    # Balanced 15-bit digits keep float FFT rounding error well below 0.5 (checked up to L = 2^17).
    L = A.shape[1]
    nf = 2 * L
    rf = np.fft.rfft
    irf = np.fft.irfft
    a0, a1 = split_bal(A)
    b0, b1 = split_bal(B)
    fa0 = rf(a0, nf, axis=1)
    fa1 = rf(a1, nf, axis=1)
    fb0 = rf(b0, nf, axis=1)
    fb1 = rf(b1, nf, axis=1)
    x0 = np.rint(irf(fa0 * fb0, nf, axis=1)).astype(np.int64) % MOD
    x1 = np.rint(irf(fa0 * fb1 + fa1 * fb0, nf, axis=1)).astype(np.int64) % MOD
    x2 = np.rint(irf(fa1 * fb1, nf, axis=1)).astype(np.int64) % MOD
    res = (x0 + (x1 << 15)) % MOD
    res += (x2 * P30) % MOD
    res %= MOD
    return res


def conv_school(A, B):
    c, L = A.shape
    R = np.zeros((c, 2 * L), dtype=np.int64)
    for i in range(L):
        R[:, i:i + L] += A[:, i:i + 1] * B % MOD
        R[:, i:i + L] %= MOD
    return R


def rising_coef(n, d):
    # coefficient of x^d in x(x+1)...(x+n-1) = unsigned Stirling number c(n, d)
    M = n - 1
    t = d - 1
    if t < 0 or t > M:
        return 0
    if M == 0:
        return 1
    cnt = 2
    while cnt < M:
        cnt <<= 1
    arr = np.zeros((cnt, 2), dtype=np.int64)
    arr[:, 0] = 1
    arr[:M, 0] = np.arange(1, M + 1, dtype=np.int64)
    arr[:M, 1] = 1
    arr[M:, 1] = 0
    while arr.shape[0] > 2:
        A = arr[0::2]
        B = arr[1::2]
        if A.shape[1] <= 8:
            arr = conv_school(A, B)
        else:
            arr = conv_batch(A, B)
    A = arr[0]
    B = arr[1]
    L = A.shape[0]
    lo = max(0, t - (L - 1))
    hi = min(t, L - 1)
    if lo > hi:
        return 0
    uu = np.arange(lo, hi + 1)
    v = (A[uu] * B[t - uu]) % MOD
    return int(v.sum()) % MOD


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    k = int(data[1])
    D = 2 * n - k
    if D < 1 or D > n:
        print(0)
        return
    c = rising_coef(n, D)
    f = 1
    for i in range(2, n + 1):
        f = f * i % MOD
    print(c * pow(f, MOD - 2, MOD) % MOD)


if __name__ == "__main__":
    main()
