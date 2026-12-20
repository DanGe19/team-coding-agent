import sys
import numpy as np

MASK64 = (1 << 64) - 1
LCG_A = 6364136223846793005
LCG_C = 2026081520260815

def affine_pow(m):
    # returns (A, C) such that g^m(x) = A*x + C mod 2^64, g(x)=LCG_A*x+LCG_C
    resA, resC = 1, 0  # identity
    baseA, baseC = LCG_A, LCG_C
    while m:
        if m & 1:
            # res = base o res  (apply res then base)
            resA, resC = (baseA * resA) & MASK64, (baseA * resC + baseC) & MASK64
        # base = base o base
        baseA, baseC = (baseA * baseA) & MASK64, (baseA * baseC + baseC) & MASK64
        m >>= 1
    return resA, resC

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); k = int(data[1]); seed = int(data[2]); m = int(data[3])
    b = np.array([int(x) for x in data[4:4 + m]], dtype=np.int64)
    V = np.array([int(x) for x in data[4 + m:4 + m + k]], dtype=np.int64)
    L = n - m
    gen = np.zeros(0, dtype=np.int64)
    if L > 0:
        arr = np.array([seed & MASK64], dtype=np.uint64)  # states s_0, s_1, ...
        while len(arr) < L:
            mm = len(arr)
            am, cm = affine_pow(mm)
            arr = np.concatenate((arr, arr * np.uint64(am) + np.uint64(cm)))
        s = arr[:L]
        x = (((s >> np.uint64(18)) ^ s) >> np.uint64(27)) & np.uint64(0xFFFFFFFF)
        r = s >> np.uint64(59)
        y = ((x >> r) + (x << (np.uint64(32) - r))) & np.uint64(0xFFFFFFFF)
        gen = (y % np.uint64(k)).astype(np.int64)
    A = np.concatenate((b, gen))
    # first-position term: A_1 preceded by a non-vowel
    ks = np.arange(k, dtype=np.int64)
    ans = V[(A[0] + ks) % k].astype(np.float64)
    if n >= 2:
        x = A[:-1]
        y = A[1:]
        d = (y - x) % k
        cnt = np.bincount(x * k + d, minlength=k * k).reshape(k, k).astype(np.float64)  # cnt[x, d]
        # H[d, t] = [V[t]==0] * [V[(t+d)%k]==1]
        t = np.arange(k)
        Vnot = (V == 0).astype(np.float64)
        H = np.empty((k, k), dtype=np.float64)
        for dd in range(k):
            H[dd, :] = Vnot * V[(t + dd) % k]
        FA = np.fft.fft(cnt, axis=0)          # [freq, d]
        FB = np.fft.fft(H, axis=1).T           # [freq, d]
        P = np.sum(np.conj(FA) * FB, axis=1)
        corr = np.fft.ifft(P).real
        ans += corr
    res = np.rint(ans).astype(np.int64)
    sys.stdout.write("\n".join(map(str, res.tolist())) + "\n")

main()
