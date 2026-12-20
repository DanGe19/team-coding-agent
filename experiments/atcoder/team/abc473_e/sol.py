import sys


def main():
    data = sys.stdin.buffer.read().split()
    n, k = int(data[0]), int(data[1])
    best = {0: 0}
    dp = 0  # dp[r-1], dp is non-decreasing
    cur = 0  # prefix residue
    for i in range(2, 2 + n):
        cur = (cur + int(data[i])) % k
        b = best.get(cur)
        cand = dp if b is None else max(dp, b + 1)
        dp = cand
        best[cur] = dp
    print(dp)


main()
