import sys


def main():
    data = sys.stdin.read().split()
    n, m = int(data[0]), int(data[1])
    p = [int(x) for x in data[2:2 + n]]
    idx = 2 + n
    for _ in range(m):
        l = int(data[idx]) - 1
        r = int(data[idx + 1]) - 1
        idx += 2
        mn = mx = l
        for k in range(l, r + 1):
            if p[k] < p[mn]:
                mn = k
            if p[k] > p[mx]:
                mx = k
        p[mn], p[mx] = p[mx], p[mn]
    print(" ".join(map(str, p)))


main()
