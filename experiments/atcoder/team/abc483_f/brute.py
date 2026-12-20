import sys

data = sys.stdin.read().split()
p = 0
n = int(data[p]); p += 1
A = []
B = []
for _ in range(n):
    A.append(int(data[p]))
    B.append(int(data[p + 1]))
    p += 2
q = int(data[p]); p += 1
out = []
for _ in range(q):
    x = int(data[p]); p += 1
    out.append(str(sum((x + A[i]) % B[i] for i in range(n))))
print("\n".join(out))
