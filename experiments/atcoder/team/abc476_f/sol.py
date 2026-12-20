import sys
import numpy as np


def weighted_abs_dev(H):
    # F[x] = sum_y H[y] * |y - x| for every x in 0..L-1
    L = H.shape[0]
    ys = np.arange(L, dtype=np.int64)
    cnt = np.cumsum(H)
    mom = np.cumsum(H * ys)
    total_cnt = cnt[-1]
    total_mom = mom[-1]
    return ys * cnt - mom + (total_mom - mom) - ys * (total_cnt - cnt)


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    a = np.array(data[2:2 + n], dtype=np.int64)
    b = np.array(data[2 + n:2 + 2 * n], dtype=np.int64)
    W = (a[:, None] * b[None, :]) % m  # W[r][c], 0-indexed
    rr = np.arange(n, dtype=np.int64)[:, None]
    cc = np.arange(n, dtype=np.int64)[None, :]
    L = 2 * n - 1
    u_idx = (rr + cc + np.zeros((n, n), dtype=np.int64)).ravel()
    v_idx = (rr - cc + (n - 1) + np.zeros((n, n), dtype=np.int64)).ravel()
    wf = W.ravel()
    Hu = np.zeros(L, dtype=np.int64)
    np.add.at(Hu, u_idx, wf)
    Hv = np.zeros(L, dtype=np.int64)
    np.add.at(Hv, v_idx, wf)
    Fu = weighted_abs_dev(Hu)
    Fv = weighted_abs_dev(Hv)
    I = np.arange(n, dtype=np.int64)[:, None]
    J = np.arange(n, dtype=np.int64)[None, :]
    f = (Fu[I + J] + Fv[I - J + (n - 1)]) // 2
    val = f + I * n + J
    ans = int(np.bitwise_xor.reduce(val.ravel()))
    print(ans)


main()
