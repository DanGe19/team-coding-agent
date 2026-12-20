import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    B = [int(x) for x in data[2 + n:2 + 2 * n]]
    # d[v] for v = 0..n-1 (vertex v+1): shortest distance to hub n+1 (cycle + hub edges)
    d = B[:]
    for t in range(2 * n):
        i = t % n
        j = i + 1 if i + 1 < n else 0
        c = d[i] + A[i]
        if c < d[j]:
            d[j] = c
    for t in range(2 * n):
        j = (2 * n - 1 - t) % n
        i = j - 1 if j > 0 else n - 1
        c = d[j] + A[i]
        if c < d[i]:
            d[i] = c
    P = [0] * (n + 1)
    for k in range(1, n + 1):
        P[k] = P[k - 1] + A[k - 1]
    C = P[n]
    out = []
    pos = 2 + 2 * n
    for _ in range(q):
        s = int(data[pos])
        t = int(data[pos + 1])
        pos += 2
        if t == n + 1:
            out.append(d[s - 1])
        else:
            cw = P[t - 1] - P[s - 1]
            ans = cw if cw < C - cw else C - cw
            hub = d[s - 1] + d[t - 1]
            if hub < ans:
                ans = hub
            out.append(ans)
    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
