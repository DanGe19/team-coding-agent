import sys
import numpy as np

NEG = -(1 << 60)
H = 61  # levels 0..60


def build():
    # T[k][h] is an HxH max-plus matrix: T[c][e] = best gain for a block (k low bits free,
    # high-part popcount h), incoming bound c, outgoing bound e.
    T = np.full((H, H, H, H), NEG, dtype=np.int64)
    for h in range(H):
        for c in range(H):
            T[0, h, c, c] = 0
            if h <= c:
                T[0, h, c, h] = max(T[0, h, c, h], 1)
    for k in range(1, H):
        for h in range(0, H - k):
            A = T[k - 1, h]
            B = T[k - 1, h + 1]
            C = (A[:, :, None] + B[None, :, :]).max(axis=1)
            T[k, h] = np.maximum(C, NEG)
    return T


def decompose(L, R):
    out = []
    while L <= R:
        k = 0
        while True:
            nk = k + 1
            if L % (1 << nk) == 0 and L + (1 << nk) - 1 <= R:
                k = nk
            else:
                break
        out.append((k, bin(L >> k).count("1")))
        L += 1 << k
    return out


def main():
    data = sys.stdin.buffer.read().split()
    t = int(data[0])
    T = build()
    out = []
    pos = 1
    for _ in range(t):
        L = int(data[pos])
        R = int(data[pos + 1])
        pos += 2
        v = np.full(H, NEG, dtype=np.int64)
        v[H - 1] = 0
        for k, h in decompose(L, R):
            M = T[k, h]
            v = np.maximum((v[:, None] + M).max(axis=0), NEG)
        out.append(int(v.max()))
    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
