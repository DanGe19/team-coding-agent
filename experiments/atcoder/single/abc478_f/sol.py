import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    Q = [int(x) for x in data[1:1 + n]]
    MOD = 998244353
    # Q[0] == 1. For position p (0-indexed, p>=1) the vertex v = Q[p] must have a
    # parent at some position q < p such that all values strictly between q and p
    # are smaller than v. Valid q: from the previous greater element g (index) up
    # to p-1 (inclusive). Count = p - g where g is the previous greater index,
    # or p (1-indexed: p-1 choices) if none, with q >= 1 (root is position 0).
    ans = 1
    stack = []  # indices with decreasing values
    for p in range(n):
        v = Q[p]
        while stack and Q[stack[-1]] < v:
            stack.pop()
        if p >= 1:
            if stack:
                g = stack[-1]
                cnt = p - g
            else:
                cnt = p  # parents at positions 0..p-1
            ans = ans * cnt % MOD
        stack.append(p)
    print(ans)


main()
