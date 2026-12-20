import sys

data = sys.stdin.read().split()
p = 0
n = int(data[p]); q = int(data[p + 1]); p += 2
A = [int(x) for x in data[p:p + n]]
p += n
out = []
for _ in range(q):
    t = int(data[p]); a = int(data[p + 1]); b = int(data[p + 2]); p += 3
    if t == 1:
        A[a - 1] = b
    else:
        # fixed (non -1) values in the range must all be equal to one positive value
        vals = set(v for v in A[a - 1:b] if v != -1)
        if len(vals) == 0:
            out.append("Yes")
        elif len(vals) == 1 and next(iter(vals)) > 0:
            out.append("Yes")
        else:
            out.append("No")
print("\n".join(out))
