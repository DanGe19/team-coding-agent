import sys

MOD = 998244353


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = data[1:1 + n]
    vals = [int(x) for x in q]
    ans = 1
    stack = []  # positions (1-indexed) whose values are decreasing from bottom to top
    for j in range(1, n + 1):
        vj = vals[j - 1]
        while stack and vals[stack[-1] - 1] < vj:
            stack.pop()
        g = stack[-1] if stack else 1
        if j >= 2:
            ans = ans * (j - g) % MOD
        stack.append(j)
    print(ans)


main()
