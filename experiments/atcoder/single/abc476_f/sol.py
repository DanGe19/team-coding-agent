import sys
import numpy as np


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    m = int(data[1])
    A = np.array([int(x) for x in data[2:2 + n]], dtype=np.int64)
    B = np.array([int(x) for x in data[2 + n:2 + 2 * n]], dtype=np.int64)
    # weight of cell (r,c), 0-indexed
    W = (A[:, None] * B[None, :]) % m  # n x n int64

    # Chebyshev distance = (|du| + |dv|) / 2 with u = r + c, v = r - c.
    # So f(i,j) = (F[i+j] + G[i-j]) / 2 with
    # F[u] = sum_s w_s |u - U_s|,  G[v] = sum_s w_s |v - V_s|.
    rr = np.arange(n, dtype=np.int64)[:, None] + np.zeros((1, n), dtype=np.int64)
    cc = np.arange(n, dtype=np.int64)[None, :] + np.zeros((n, 1), dtype=np.int64)
    U = (rr + cc).ravel()          # 0..2n-2
    V = (rr - cc + (n - 1)).ravel()  # shifted to 0..2n-2
    Wf = W.ravel()
    wU = np.zeros(2 * n, dtype=np.int64)
    wV = np.zeros(2 * n, dtype=np.int64)
    np.add.at(wU, U, Wf)
    np.add.at(wV, V, Wf)

    def dist_sum(weights):
        # returns S[x] = sum_k weights[k] * |x - k| for x in 0..len-1
        L = len(weights)
        idx = np.arange(L, dtype=np.int64)
        cnt = np.cumsum(weights)               # sum of weights with k <= x
        sm = np.cumsum(weights * idx)          # sum of k*weights with k<=x
        total_cnt = cnt[-1]
        total_sm = sm[-1]
        cnt_le = cnt
        sm_le = sm
        cnt_gt = total_cnt - cnt_le
        sm_gt = total_sm - sm_le
        return idx * cnt_le - sm_le + sm_gt - idx * cnt_gt

    F = dist_sum(wU)  # indexed by u = i + j (0-indexed i,j) in 0..2n-2
    G = dist_sum(wV)  # indexed by v = (i - j) + (n-1)

    I = np.arange(n, dtype=np.int64)
    ii = I[:, None] + np.zeros((1, n), dtype=np.int64)
    jj = I[None, :] + np.zeros((n, 1), dtype=np.int64)
    f = (F[ii + jj] + G[ii - jj + (n - 1)]) // 2
    tot = f + ii * n + jj
    ans = int(np.bitwise_xor.reduce(tot.ravel()))
    print(ans)


main()
