import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [int(x) for x in data[1:1 + n]]  # 0-indexed: A[k] is the (k+1)-th element

    # dp[i] = min cost of partitioning the first i elements (i >= 2), dp[0] = 0.
    # dp[i] = min_{0 <= j <= i-2} dp[j] + max(A[j..i-1]) - min(A[j..i-1]) (0-indexed A).
    # Maintain V_j = dp[j] + Max_j - Min_j over active j in a segment tree with
    # range add (lazy stored at nodes, no push) and prefix-min queries.
    INF = 1 << 60
    size = 1
    while size < n + 1:
        size <<= 1
    t = [INF] * (2 * size)  # t[x] = min over subtree of (leaves + lazies below x, incl. d[x])
    d = [0] * (2 * size)

    def range_add(l, r, v):  # inclusive l..r over leaf indices
        l += size
        r += size + 1
        l0 = l
        r0 = r - 1
        while l < r:
            if l & 1:
                t[l] += v
                d[l] += v
                l += 1
            if r & 1:
                r -= 1
                t[r] += v
                d[r] += v
            l >>= 1
            r >>= 1
        x = l0 >> 1
        while x >= 1:
            a = t[2 * x]
            b = t[2 * x + 1]
            t[x] = (a if a < b else b) + d[x]
            x >>= 1
        x = r0 >> 1
        while x >= 1:
            a = t[2 * x]
            b = t[2 * x + 1]
            t[x] = (a if a < b else b) + d[x]
            x >>= 1

    def activate(j, value):
        # ancestors of a not-yet-active leaf have zero lazy (argued in the notes), so set directly
        x = j + size
        acc = 0
        y = x >> 1
        while y >= 1:
            acc += d[y]
            y >>= 1
        t[x] = value - acc
        x >>= 1
        while x >= 1:
            a = t[2 * x]
            b = t[2 * x + 1]
            t[x] = (a if a < b else b) + d[x]
            x >>= 1

    def query_prefix(R):  # min over leaves 0..R
        node = 1
        lo = 0
        hi = size - 1
        acc = 0
        res = INF
        while True:
            if hi <= R:
                v = t[node] + acc
                return v if v < res else res
            acc_here = acc + d[node]
            mid = (lo + hi) >> 1
            if R <= mid:
                node = 2 * node
                hi = mid
                acc = acc_here
            else:
                v = t[2 * node] + acc_here
                if v < res:
                    res = v
                node = 2 * node + 1
                lo = mid + 1
                acc = acc_here

    dp = [INF] * (n + 1)
    dp[0] = 0
    # monotone stacks of blocks (l, r, value) over the j-index
    smax = []
    smin = []
    for i in range(1, n + 1):
        # new element is A[i-1]; newly available j = i-1 (segment starts at index i-1)
        x = A[i - 1]
        jn = i - 1
        if dp[jn] < INF:
            activate(jn, dp[jn])
        # max stack
        cl = jn
        while smax and smax[-1][2] <= x:
            l, r, v = smax.pop()
            if x != v:
                range_add(l, r, x - v)
            cl = l
        smax.append((cl, jn, x))
        # min stack
        cl = jn
        while smin and smin[-1][2] >= x:
            l, r, v = smin.pop()
            if v != x:
                range_add(l, r, v - x)
            cl = l
        smin.append((cl, jn, x))
        if i >= 2:
            best = query_prefix(i - 2)
            if best < INF // 2:
                dp[i] = best

    print(dp[n])


main()
