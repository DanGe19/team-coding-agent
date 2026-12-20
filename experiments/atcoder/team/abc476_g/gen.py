import random
import sys

seed = int(sys.argv[1])
maxn = max(1, int(sys.argv[2]))
random.seed(seed)
LIM = 10 ** 18
T = random.randint(1, 5)
print(T)
for _ in range(T):
    mode = random.randint(0, 2)
    span = random.randint(0, min(maxn, 14))
    if mode == 0:
        L = random.randint(1, 200)
    elif mode == 1:
        k = random.randint(2, 59)
        L = max(1, (1 << k) - random.randint(0, 8))
    else:
        L = LIM - random.randint(0, 40) - span
    R = min(L + span, LIM)
    print(L, R)
