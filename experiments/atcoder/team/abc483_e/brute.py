import sys

data = sys.stdin.read().split()
n = int(data[0])
m = int(data[1])
S = data[2:2 + n]
cnt = 0
for i in range(n):
    a = S[i]
    for j in range(i + 1, n):
        b = S[j]
        d = 0
        for x, y in zip(a, b):
            if x != y:
                d += 1
        if d <= 2:
            cnt += 1
print(cnt)
