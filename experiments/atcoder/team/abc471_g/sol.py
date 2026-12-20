import sys
import numpy as np


def main():
    data = sys.stdin.buffer.read().split()
    N = int(data[0])
    K = int(data[1])
    seed = int(data[2])
    M = int(data[3])
    b = np.array([int(x) for x in data[4:4 + M]], dtype=np.int64)
    V = np.array([int(x) for x in data[4 + M:4 + M + K]], dtype=np.float64)

    A = np.empty(N, dtype=np.int64)
    A[:M] = b
    G = N - M
    if G > 0:
        MASK32 = np.uint64(0xFFFFFFFF)
        mul = np.uint64(6364136223846793005)
        add = np.uint64(2026081520260815)
        # P[j] = mul^j, Gs[j] = sum_{t<=j} mul^t, so state_j = seed*P[j] + add*(Gs[j]-P[j]+... ) via G_j = sum_{t<j} mul^t
        P = np.empty(G, dtype=np.uint64)
        P[0] = 1
        P[1:] = mul
        P = np.cumprod(P, dtype=np.uint64)
        Gs = np.cumsum(P, dtype=np.uint64)
        Gj = np.empty(G, dtype=np.uint64)
        Gj[0] = 0
        Gj[1:] = Gs[:-1]
        del Gs
        state = np.uint64(seed) * P + add * Gj
        del P, Gj
        x = (state >> np.uint64(18)) ^ state
        x >>= np.uint64(27)
        x &= MASK32
        r = state >> np.uint64(59)
        del state
        y = (x >> r) + (x << (np.uint64(32) - r))
        del x, r
        y &= MASK32
        y %= np.uint64(K)
        A[M:] = y.astype(np.int64)
        del y

    idx = np.arange(K)
    # Term 1: T1(k) = sum_x h[x] * V[(x+k) mod K]
    h = np.bincount(A, minlength=K).astype(np.float64)
    T1 = np.fft.irfft(np.conj(np.fft.rfft(h)) * np.fft.rfft(V), n=K)

    # Term 2: Q(k) = sum_{i>=2} V[A_i+k] V[A_{i-1}+k]
    cnt = np.bincount(A[1:] * K + A[:-1], minlength=K * K).reshape(K, K).astype(np.float64)
    Ymat = (idx[None, :] - idx[:, None]) % K          # [d, x] -> (x - d) mod K
    Amat = cnt[idx[None, :], Ymat]                    # [d, x] = cnt[x][(x-d) mod K]
    Bmat = V[None, :] * V[Ymat]                       # [d, u] = V[u] * V[(u-d) mod K]
    Fa = np.fft.rfft(Amat, axis=1)
    Fb = np.fft.rfft(Bmat, axis=1)
    S = np.sum(np.conj(Fa) * Fb, axis=0)
    Q = np.fft.irfft(S, n=K)

    ans = np.rint(T1 - Q).astype(np.int64)
    sys.stdout.write("\n".join(map(str, ans.tolist())) + "\n")


main()
