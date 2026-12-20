import sys


def main():
    data = sys.stdin.read().split()
    n, k = int(data[0]), int(data[1])
    a = [int(x) for x in data[2:2 + n]]
    # dp[i] = best score when a[:i] is split into contiguous pieces
    # (exhaustive over the start index j of the last piece).
    dp = [-1] * (n + 1)
    dp[0] = 0
    for i in range(1, n + 1):
        for j in range(i):
            if dp[j] < 0:
                continue
            s = sum(a[j:i])
            v = dp[j] + (1 if s % k == 0 else 0)
            if v > dp[i]:
                dp[i] = v
    print(dp[n])


main()
