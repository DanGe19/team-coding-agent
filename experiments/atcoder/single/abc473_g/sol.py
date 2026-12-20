import sys
import numpy as np

MOD = 998244353
HALF = MOD // 2
B = 64


def split(x):
    # x: int64 array in [0, MOD); center then split into two signed digits
    x = np.where(x > HALF, x - MOD, x)
    x0 = ((x + (1 << 14)) & ((1 << 15) - 1)) - (1 << 14)
    x1 = (x - x0) >> 15
    return x0.astype(np.float64), x1.astype(np.float64)


def bmul(A, Bm, deg):
    # batched product of polynomials given as rows of length deg+1 (mod MOD)
    # returns rows of length 2*deg+1
    n = 2 * deg
    a0, a1 = split(A)
    b0, b1 = split(Bm)
    fa0 = np.fft.rfft(a0, n, axis=1)
    fa1 = np.fft.rfft(a1, n, axis=1)
    fb0 = np.fft.rfft(b0, n, axis=1)
    fb1 = np.fft.rfft(b1, n, axis=1)
    c00 = np.rint(np.fft.irfft(fa0 * fb0, n, axis=1)).astype(np.int64) % MOD
    c01 = np.rint(np.fft.irfft(fa0 * fb1 + fa1 * fb0, n, axis=1)).astype(np.int64) % MOD
    c11 = np.rint(np.fft.irfft(fa1 * fb1, n, axis=1)).astype(np.int64) % MOD
    R = (c11 * ((1 << 30) % MOD) % MOD + c01 * (1 << 15) % MOD + c00) % MOD
    top = (A[:, deg] * Bm[:, deg]) % MOD
    R[:, 0] = (R[:, 0] - top) % MOD
    return np.concatenate([R, top[:, None]], axis=1)


def rising_coeffs(n):
    # coefficients of x(x+1)...(x+n-1), index = power of x
    nb = max(1, -(-n // B))
    idx = np.arange(nb * B, dtype=np.int64).reshape(nb, B)
    real = idx < n
    cvals = np.where(real, idx, 1) % MOD
    svals = real.astype(np.int64)
    poly = np.zeros((nb, B + 1), dtype=np.int64)
    poly[:, 0] = 1
    for j in range(B):
        c = cvals[:, j][:, None]
        s = svals[:, j][:, None]
        shifted = np.zeros_like(poly)
        shifted[:, 1:] = poly[:, :-1]
        poly = (poly * c + shifted * s) % MOD
    deg = B
    while poly.shape[0] > 1:
        m = poly.shape[0]
        if m % 2 == 1:
            ident = np.zeros((1, deg + 1), dtype=np.int64)
            ident[0, 0] = 1
            poly = np.concatenate([poly, ident], axis=0)
        A = poly[0::2]
        Bm = poly[1::2]
        poly = bmul(A, Bm, deg)
        deg *= 2
    return poly[0]


def main():
    data = sys.stdin.read().split()
    N = int(data[0]); K = int(data[1])
    h = 2 * N - K
    if h < 1 or h > N:
        print(0)
        return
    coef = rising_coeffs(N)
    c = int(coef[h]) % MOD
    fact = 1
    for i in range(2, N + 1):
        fact = fact * i % MOD
    print(c * pow(fact, MOD - 2, MOD) % MOD)


main()
