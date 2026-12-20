import random
import sys

seed = int(sys.argv[1])
maxn = int(sys.argv[2])
random.seed(seed)
T = random.randint(1, 3)
out = [str(T)]
for _ in range(T):
    N = random.randint(2, max(2, min(maxn, 8)))
    edges = set()
    # random spanning tree keeps the graph connected
    for v in range(2, N + 1):
        p = random.randint(1, v - 1)
        edges.add((p, v))
    allpairs = [(a, b) for a in range(1, N + 1) for b in range(a + 1, N + 1) if (a, b) not in edges]
    for pr in random.sample(allpairs, min(len(allpairs), random.randint(0, N))):
        edges.add(pr)
    perm = list(range(1, N + 1))
    random.shuffle(perm)
    el = []
    for a, b in edges:
        a, b = perm[a - 1], perm[b - 1]
        if random.random() < 0.5:
            a, b = b, a
        el.append((a, b))
    random.shuffle(el)
    out.append(f"{N} {len(el)}")
    for a, b in el:
        out.append(f"{a} {b}")
print("\n".join(out))
