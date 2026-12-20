import random
import sys

seed = int(sys.argv[1])
maxn = max(2, int(sys.argv[2]))
random.seed(seed)
n = random.randint(2, min(maxn, 30))
q = random.randint(2, 10)
p = random.randint(1, q - 1)
mode = random.randint(0, 1)
print(n, p, q)
for _ in range(n):
    if mode == 0:
        x = random.randint(-10 ** 7, 10 ** 7)
        y = random.randint(-10 ** 7, 10 ** 7)
    else:
        x = random.randint(-3, 3)
        y = random.randint(-3, 3)
    print(x, y)
