import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [0] + [int(x) for x in data[1:1 + n]]
    # x_j = c[j]*T + d[j], where x_j = T - A_j - sum_{k multiple of j, k>j} x_k
    c = [0] * (n + 1)
    d = [0] * (n + 1)
    for j in range(n, 0, -1):
        cj = 1
        dj = -A[j]
        for k in range(2 * j, n + 1, j):
            cj -= c[k]
            dj -= d[k]
        c[j] = cj
        d[j] = dj
    L = 0          # T >= 0
    R = None       # None = unbounded
    for j in range(1, n + 1):
        cj = c[j]
        dj = d[j]
        if cj == 0:
            if dj < 0:
                print(-1)
                return
        elif cj > 0:
            # cT + d >= 0  ->  T >= ceil(-d/c) = -(d // c)
            lb = -(dj // cj)
            if lb > L:
                L = lb
        else:
            # cT + d >= 0 with c<0  ->  T <= d // (-c)
            ub = dj // (-cj)
            if R is None or ub < R:
                R = ub
    if R is not None and L > R:
        print(-1)
        return
    C = sum(c[1:])
    D = sum(d[1:])
    if C < 0:
        if R is None:
            print(-1)
            return
        T = R
    else:
        T = L
    print(C * T + D)

main()
