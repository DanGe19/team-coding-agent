import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(2, maxn)
R = rng.choice([3, 10, 1000000])
A = [rng.randint(-R, R) for _ in range(n)]
B = [rng.randint(-R, R) for _ in range(n)]
print(n)
print(*A)
print(*B)
