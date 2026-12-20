import sys


def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    A = [int(x) for x in data[1:1 + N]]
    total = 0
    for l in range(N):
        seen = set()
        for r in range(l, N):
            seen.add(A[r])
            m = 0
            while m in seen:
                m += 1
            total += m
    print(total)


main()
