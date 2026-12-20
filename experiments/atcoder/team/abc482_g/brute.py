import sys


def main():
    data = sys.stdin.read().split()
    p = 0
    T = int(data[p]); p += 1
    out = []
    for _ in range(T):
        n = int(data[p]); m = int(data[p + 1]); p += 2
        A = [0] + [int(data[p + i]) for i in range(n)]
        p += n
        E = []
        for _ in range(m):
            E.append((int(data[p]), int(data[p + 1])))
            p += 2
        # enumerate every subset of edges (exponential, fine for small M)
        best = 0
        for mask in range(1 << m):
            cnt = bin(mask).count("1")
            if cnt <= best:
                continue
            deg = [0] * (n + 1)
            ok = True
            for j in range(m):
                if (mask >> j) & 1:
                    u, v = E[j]
                    deg[u] += 1
                    deg[v] += 1
                    if deg[u] > A[u] or deg[v] > A[v]:
                        ok = False
                        break
            if ok:
                best = cnt
        out.append(str(best))
    print("\n".join(out))


main()
