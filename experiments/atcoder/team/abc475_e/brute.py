import sys


def passes(n, m, k, T, S, i):
    # status: 0 undetermined, 1 qualifier, 2 non-qualifier
    status = [0] * n
    q = 0
    for j in range(k):
        und = [p for p in range(n) if status[p] == 0]
        corr = [p for p in und if S[p][j] == T[j]]
        if q + len(corr) <= m:
            for p in corr:
                status[p] = 1
            q += len(corr)
        else:
            for p in und:
                if S[p][j] != T[j]:
                    status[p] = 2
    for p in range(n):
        if status[p] == 0:
            status[p] = 2
    return status[i] == 1


def main():
    d = sys.stdin.read().split()
    n, m, k = int(d[0]), int(d[1]), int(d[2])
    p = 3
    T = d[p]; p += 1
    S = [list(d[p + i]) for i in range(n)]
    p += n
    q = int(d[p]); p += 1
    out = []
    for _ in range(q):
        i = int(d[p]); j = int(d[p + 1]); p += 2
        S[i - 1][j - 1] = 'x' if S[i - 1][j - 1] == 'o' else 'o'
        out.append("Yes" if passes(n, m, k, T, S, i - 1) else "No")
    print("\n".join(out))


main()
