import sys


def main():
    d = sys.stdin.read().split()
    h, w = int(d[0]), int(d[1])
    g = [list(d[2 + i]) for i in range(h)]

    def key(gr):
        return tuple("".join(row) for row in gr)

    # Every possible result: no operation, or paint any one rectangle black.
    states = {key(g)}
    for h1 in range(h):
        for h2 in range(h1, h):
            for w1 in range(w):
                for w2 in range(w1, w):
                    ng = [row[:] for row in g]
                    for r in range(h1, h2 + 1):
                        for c in range(w1, w2 + 1):
                            ng[r][c] = '#'
                    states.add(key(ng))
    print(len(states))


main()
