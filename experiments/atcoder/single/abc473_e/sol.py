import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    k = int(data[1])
    # dp[r] = max number of zero-sum pieces for prefix of length r with a cut at r
    # dp[r] = max(dp[r-1], last[P_r] + 1), last[res] = dp of latest index with prefix residue res
    last = {0: 0}
    p = 0
    dp = 0
    for i in range(n):
        a = int(data[2 + i])
        p = (p + a) % k
        cand = dp
        if p in last:
            v = last[p] + 1
            if v > cand:
                cand = v
        dp = cand
        last[p] = dp
    sys.stdout.write(str(dp) + "\n")

main()
