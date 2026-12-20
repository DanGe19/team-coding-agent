import sys
import numpy as np


def main():
    data = sys.stdin.buffer.read().split()
    pos = 0
    N = int(data[pos]); M = int(data[pos + 1]); K = int(data[pos + 2]); pos += 3
    T = data[pos]; pos += 1
    S = data[pos:pos + N]; pos += N
    Q = int(data[pos]); pos += 1
    S_arr = np.frombuffer(b"".join(S), dtype=np.uint8).reshape(N, K)
    T_arr = np.frombuffer(T, dtype=np.uint8)
    correct = (S_arr == T_arr[None, :])            # (N, K) bool
    # Cor[k]: bit i set iff participant i answered question k correctly
    Cor = []
    for k in range(K):
        packed = np.packbits(correct[:, k], bitorder='little').tobytes()
        Cor.append(int.from_bytes(packed, 'little'))

    full = (1 << N) - 1
    Upre = [0] * (K + 1)
    Qpre = [0] * (K + 1)
    qc = [0] * (K + 1)
    Upre[0] = full
    Qpre[0] = 0
    qc[0] = 0

    def recompute(start):
        # recompute states from step `start` (states at indices <= start are valid)
        U = Upre[start]
        Qs = Qpre[start]
        q = qc[start]
        k = start
        while k < K:
            C = U & Cor[k]
            c = C.bit_count()
            if q + c <= M:
                Qs |= C
                q += c
                U ^= C
            else:
                U = C
            k += 1
            Upre[k] = U
            Qpre[k] = Qs
            qc[k] = q
            if U == 0:
                return k
        return K

    dead = recompute(0)

    out = []
    for _ in range(Q):
        i = int(data[pos]) - 1
        j = int(data[pos + 1]) - 1
        pos += 2
        Cor[j] ^= (1 << i)
        if j < dead:
            dead = recompute(j)
        # state at index `dead` is final (if U became empty there, or K)
        if (Qpre[dead] >> i) & 1:
            out.append("Yes")
        else:
            out.append("No")
    sys.stdout.write("\n".join(out) + "\n")


main()
