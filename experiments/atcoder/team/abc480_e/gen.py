import sys
import random

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
rng = random.Random(seed)
print(rng.randint(1, maxn))
