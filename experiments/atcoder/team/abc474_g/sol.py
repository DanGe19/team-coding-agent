import sys


def build(n, k):
    """Return the move string for odd n and even k with n-1 <= k <= (n*n-1)//2."""
    M = (n - 1) // 2
    L = k - (n - 1)  # number of L moves, even
    a = min(M - 1, L // (2 * M))  # number of full row-pairs taken as row snake
    j = L - 2 * a * M  # extra leftward moves from the restricted U-turn, even, 0..2M
    kk = j + 1  # odd width of restricted block, 1..n
    out = []
    # 1. rows 1..2a: row snake (odd rows R, even rows L), then D
    for i in range(1, 2 * a + 1):
        out.append('R' * (n - 1) if i % 2 == 1 else 'L' * (n - 1))
        out.append('D')
    r0 = 2 * a + 1  # first row of the remaining block (1-based)
    # 2. restricted U-turn on rows r0, r0+1, columns 1..kk
    out.append('R' * (kk - 1))
    out.append('D')
    out.append('L' * (kk - 1))
    out.append('D')
    # 3. columns 1..kk on rows r0+2..n: column snake (odd columns down, even up)
    gp = n - (r0 + 1)  # number of rows in this block (odd, >= 1)
    for c in range(1, kk + 1):
        if gp > 1:
            out.append(('D' if c % 2 == 1 else 'U') * (gp - 1))
        if c < kk:
            out.append('R')
    # 4. columns kk+1..n on rows r0..n: column snake, first column going up
    if kk < n:
        out.append('R')
        h = n - r0  # vertical moves per column in this block
        for t, c in enumerate(range(kk + 1, n + 1)):
            if t > 0:
                out.append('R')
            out.append(('U' if t % 2 == 0 else 'D') * h)
    return ''.join(out)


def solve_case(n, k):
    if n % 2 == 0:
        return None
    if k % 2 == 1:
        return None
    if k < n - 1 or k > (n * n - 1) // 2:
        return None
    return build(n, k)


def main():
    data = sys.stdin.read().split()
    t = int(data[0])
    p = 1
    out = []
    for _ in range(t):
        n = int(data[p])
        k = int(data[p + 1])
        p += 2
        s = solve_case(n, k)
        if s is None:
            out.append("No")
        else:
            out.append("Yes")
            out.append(s)
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
