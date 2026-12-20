import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [int(x) for x in data[1:1 + n]]
    INF = 1 << 60
    size = 1
    while size < n:
        size <<= 1
    # t[p]: minimum over the subtree of p, including tags of p and below (not above).
    # d[p]: pending range-add tag of internal node p (already reflected in t[p]).
    # Positions j not yet inserted hold INF, so t[1] is the min over inserted positions.
    t = [INF] * (2 * size)
    d = [0] * (2 * size)
    mn_stack = []  # [value, l, r]: positions with the same suffix minimum
    mx_stack = []  # [value, l, r]: positions with the same suffix maximum
    dp_prev = 0    # dp[i-1]
    for i in range(1, n + 1):
        a = A[i - 1]
        j = i - 1
        # ---- min-stack: positions in popped ranges gain (old_min - a)
        L = j
        while mn_stack and mn_stack[-1][0] > a:
            v, l, r = mn_stack.pop()
            dv = v - a
            lo = l + size
            hi = r + size + 1
            lo0 = lo
            hi0 = hi - 1
            while lo < hi:
                if lo & 1:
                    t[lo] += dv
                    d[lo] += dv
                    lo += 1
                if hi & 1:
                    hi -= 1
                    t[hi] += dv
                    d[hi] += dv
                lo >>= 1
                hi >>= 1
            p1 = lo0 >> 1
            p2 = hi0 >> 1
            while p1 != p2:
                x = t[2 * p1]
                y = t[2 * p1 + 1]
                t[p1] = (x if x < y else y) + d[p1]
                x = t[2 * p2]
                y = t[2 * p2 + 1]
                t[p2] = (x if x < y else y) + d[p2]
                p1 >>= 1
                p2 >>= 1
            while p1:
                x = t[2 * p1]
                y = t[2 * p1 + 1]
                t[p1] = (x if x < y else y) + d[p1]
                p1 >>= 1
            L = l
        mn_stack.append([a, L, j])
        # ---- max-stack: positions in popped ranges gain (a - old_max)
        L = j
        while mx_stack and mx_stack[-1][0] < a:
            v, l, r = mx_stack.pop()
            dv = a - v
            lo = l + size
            hi = r + size + 1
            lo0 = lo
            hi0 = hi - 1
            while lo < hi:
                if lo & 1:
                    t[lo] += dv
                    d[lo] += dv
                    lo += 1
                if hi & 1:
                    hi -= 1
                    t[hi] += dv
                    d[hi] += dv
                lo >>= 1
                hi >>= 1
            p1 = lo0 >> 1
            p2 = hi0 >> 1
            while p1 != p2:
                x = t[2 * p1]
                y = t[2 * p1 + 1]
                t[p1] = (x if x < y else y) + d[p1]
                x = t[2 * p2]
                y = t[2 * p2 + 1]
                t[p2] = (x if x < y else y) + d[p2]
                p1 >>= 1
                p2 >>= 1
            while p1:
                x = t[2 * p1]
                y = t[2 * p1 + 1]
                t[p1] = (x if x < y else y) + d[p1]
                p1 >>= 1
            L = l
        mx_stack.append([a, L, j])
        # ---- dp[i] = min over j' in [0, i-2] of V_{j'} (position j is not inserted yet)
        dp_i = t[1]
        if dp_i >= INF // 2:
            dp_i = INF
        if i == n:
            sys.stdout.write(str(dp_i) + '\n')
            return
        # ---- insert position j with V_j = dp[j] (its block to i is still empty)
        pos = j + size
        t[pos] = dp_prev
        p = pos >> 1
        while p:
            x = t[2 * p]
            y = t[2 * p + 1]
            t[p] = (x if x < y else y) + d[p]
            p >>= 1
        dp_prev = dp_i


main()
