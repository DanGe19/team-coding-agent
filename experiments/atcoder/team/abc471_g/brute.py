import sys


def gen_A(N, K, seed, M, b):
    MASK64 = (1 << 64) - 1
    MASK32 = (1 << 32) - 1
    state = seed
    A = []
    for i in range(1, N + 1):
        if i <= M:
            A.append(b[i - 1])
        else:
            x = (((state >> 18) ^ state) >> 27) & MASK32
            r = state >> 59
            y = ((x >> r) + (x << (32 - r))) & MASK32
            A.append(y % K)
            state = (state * 6364136223846793005 + 2026081520260815) & MASK64
    return A


def main():
    d = sys.stdin.read().split()
    N = int(d[0])
    K = int(d[1])
    seed = int(d[2])
    M = int(d[3])
    b = [int(x) for x in d[4:4 + M]]
    V = [int(x) for x in d[4 + M:4 + M + K]]
    A = gen_A(N, K, seed, M, b)
    out = []
    for k in range(K):
        Ap = [(a + k) % K for a in A]
        cnt = 0
        for i in range(N):
            if V[Ap[i]] == 1 and (i == 0 or V[Ap[i - 1]] == 0):
                cnt += 1
        out.append(str(cnt))
    print("\n".join(out))


main()
