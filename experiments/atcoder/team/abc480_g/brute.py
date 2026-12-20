import sys

# dp[i] = minimum total score of a split of the prefix A[0:i] into pieces of
# length >= 2. Transition: dp[i] = min over start j of dp[j] + (max - min) of
# A[j:i], with i - j >= 2. O(N^2).


def main():
    d = sys.stdin.read().split()
    n = int(d[0])
    A = list(map(int, d[1:1 + n]))
    INF = float('inf')
    dp = [INF] * (n + 1)
    dp[0] = 0
    for i in range(2, n + 1):
        mx = -1
        mn = 10 ** 19
        for j in range(i - 1, -1, -1):
            mx = max(mx, A[j])
            mn = min(mn, A[j])
            if i - j >= 2 and dp[j] < INF:
                v = dp[j] + mx - mn
                if v < dp[i]:
                    dp[i] = v
    print(dp[n])


main()
