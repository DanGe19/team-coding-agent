import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    B = [int(x) for x in data[2 + n:2 + 2 * n]]
    # P[i] = distance along path 1 -> 2 -> ... -> i (vertices 1..n), 1-indexed
    P = [0] * (n + 1)
    for i in range(2, n + 1):
        P[i] = P[i - 1] + A[i - 2]
    L = P[n] + A[n - 1]  # full cycle length
    INF = float('inf')

    # X_i = min_j (B_j + cw(j,i)) where cw(j,i) = clockwise distance from j to i
    # cw(j,i) = P_i - P_j (j<=i) ; P_i + L - P_j (j>i)
    pref1 = [INF] * (n + 2)  # prefix min over j<=i of B_j - P_j
    cur = INF
    for j in range(1, n + 1):
        v = B[j - 1] - P[j]
        if v < cur:
            cur = v
        pref1[j] = cur
    suf1 = [INF] * (n + 2)  # suffix min over j>=i of B_j - P_j
    cur = INF
    for j in range(n, 0, -1):
        v = B[j - 1] - P[j]
        if v < cur:
            cur = v
        suf1[j] = cur

    # Y_i = min_j (B_j + cw(i,j)); cw(i,j)= P_j - P_i (j>=i); P_j + L - P_i (j<i)
    pref2 = [INF] * (n + 2)  # prefix min over j<=i of B_j + P_j
    cur = INF
    for j in range(1, n + 1):
        v = B[j - 1] + P[j]
        if v < cur:
            cur = v
        pref2[j] = cur
    suf2 = [INF] * (n + 2)  # suffix min over j>=i of B_j + P_j
    cur = INF
    for j in range(n, 0, -1):
        v = B[j - 1] + P[j]
        if v < cur:
            cur = v
        suf2[j] = cur

    D = [0] * (n + 2)
    for i in range(1, n + 1):
        # X_i
        left = pref1[i]
        right = suf1[i + 1] + L if i + 1 <= n else INF
        X = P[i] + min(left, right)
        # Y_i : j>=i uses suf2[i]; j<i uses pref2[i-1] + L
        left2 = suf2[i] - P[i]
        right2 = (pref2[i - 1] + L - P[i]) if i >= 2 else INF
        Y = min(left2, right2)
        D[i] = min(X, Y)

    out = []
    idx = 2 + 2 * n
    for _ in range(q):
        s = int(data[idx]); t = int(data[idx + 1]); idx += 2
        if t == n + 1:
            out.append(D[s])
        else:
            cw = P[t] - P[s]
            ans = min(cw, L - cw, D[s] + D[t])
            out.append(ans)
    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
