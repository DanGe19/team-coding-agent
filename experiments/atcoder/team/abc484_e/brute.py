import sys

data = sys.stdin.read().split()
n = int(data[0])
L = int(data[1])
R = int(data[2])
A = [int(x) for x in data[3:3 + n]]
cnt = 0
for l in range(n):
    s = 0
    for r in range(l, n):
        s += A[r]
        if L <= s <= R:
            cnt += 1
print(cnt)
